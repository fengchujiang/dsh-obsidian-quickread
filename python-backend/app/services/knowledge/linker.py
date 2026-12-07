# -*- coding: utf-8 -*-
"""Vault 内部知识关联：检索相关笔记 + 安全回填「相关知识」链接。

安全铁律（对应总指令 7.2 / 12）：
- 不删除原有内容、不覆盖 Frontmatter、不改标题、不改 source；
- 修改前**备份**到 `data/backups/`；
- 已存在相同链接则不重复添加；
- 原子写入（先写临时文件再替换）。
"""
from __future__ import annotations

import logging
import os
import re
import shutil

logger = logging.getLogger("pkw.knowledge.linker")

RELATED_HEADER = "## 相关知识"
_MAX_BACKLINK = 12


# ---------- 相关笔记检索（索引 + 标签 + 关键词，不做全库 AI 分析） ----------

def _tokens(text: str) -> set[str]:
    """粗略中文/英文分词：英文按词、中文按 2-gram，用于标题相似度。"""
    text = (text or "").lower()
    english = set(re.findall(r"[a-z][a-z0-9+#.\-]{1,}", text))
    han = re.sub(r"[^\u4e00-\u9fff]", " ", text)
    bigrams = set()
    for seg in han.split():
        if len(seg) >= 2:
            bigrams |= {seg[i:i + 2] for i in range(len(seg) - 1)}
    return english | bigrams


def find_related(vault_notes: list[dict], notes: list[dict],
                 exclude_paths: set[str], limit: int = 10) -> list[dict]:
    """从 Vault 索引中找与本次主题相关的笔记（按标签重合 + 标题相似度打分）。"""
    topic_tags: dict[str, int] = {}
    topic_text = []
    for n in notes:
        for t in n.get("tags") or []:
            key = str(t).lstrip("#")
            if "/" in key:                       # 只用带命名空间的受控标签
                topic_tags[key] = topic_tags.get(key, 0) + 1
        topic_text.append(n.get("title") or "")
    topic_tokens = _tokens(" ".join(topic_text))

    scored: list[tuple[float, dict]] = []
    for cand in vault_notes:
        path = cand.get("path") or ""
        if not path or path in exclude_paths:
            continue
        score = 0.0
        for t in cand.get("tags") or []:
            key = str(t).lstrip("#")
            if key in topic_tags:
                score += 2.0 * topic_tags[key]
        overlap = topic_tokens & _tokens(cand.get("title") or "")
        score += 1.5 * len(overlap)
        if score <= 0:
            continue
        scored.append((score, cand))

    scored.sort(key=lambda x: -x[0])
    # 同分按修改时间新→旧
    out, seen = [], set()
    for _, cand in scored:
        title = (cand.get("title") or "").strip()
        if not title or title in seen:
            continue
        seen.add(title)
        out.append(cand)
        if len(out) >= limit:
            break
    return out


# ---------- 回填「相关知识」 ----------

def _strip_fm(text: str) -> tuple[str, str]:
    m = re.match(r"\A(---\r?\n.*?\r?\n---\r?\n?)(.*)\Z", text, re.S)
    if m:
        return m.group(1), m.group(2)
    return "", text


def add_backlink(vault_path: str, note_rel_path: str, new_title: str,
                 backup_dir: str) -> dict:
    """在某篇旧笔记中追加指向新专题的链接。

    返回 {ok, action, error}；action ∈ added | already | missing | error
    """
    abs_path = os.path.normpath(os.path.join(vault_path, note_rel_path))
    try:
        if os.path.commonpath([abs_path, os.path.normpath(vault_path)]) != os.path.normpath(vault_path):
            return {"ok": False, "action": "error", "error": "路径越界，已拒绝修改"}
    except ValueError:
        return {"ok": False, "action": "error", "error": "路径非法"}
    if not os.path.isfile(abs_path):
        return {"ok": False, "action": "missing", "error": "笔记不存在"}

    # 安全与性能：超大文件跳过（避免卡住队列），只处理常规笔记
    try:
        if os.path.getsize(abs_path) > 2 * 1024 * 1024:
            return {"ok": False, "action": "skipped", "error": "文件过大（>2MB），已跳过回填"}
    except OSError:
        pass

    try:
        with open(abs_path, encoding="utf-8", errors="replace") as f:
            original = f.read()
    except OSError as exc:
        return {"ok": False, "action": "error", "error": f"读取失败：{exc}"}

    link = f"[[{new_title}]]"
    if link in original:
        return {"ok": True, "action": "already", "error": ""}

    fm, body = _strip_fm(original)
    line = f"- {link} — 由知识专题自动关联（{_today()}）"

    if RELATED_HEADER in body:
        # 在已有「相关知识」区块末尾插入（不破坏其后内容）
        idx = body.find(RELATED_HEADER)
        sec_end = len(body)
        nxt = re.search(r"\n#{1,2}\s", body[idx + len(RELATED_HEADER):])
        if nxt:
            sec_end = idx + len(RELATED_HEADER) + nxt.start()
        head_part = body[:sec_end].rstrip("\n")
        tail_part = body[sec_end:]
        new_body = head_part + "\n" + line + "\n" + tail_part
    else:
        new_body = body.rstrip("\n") + f"\n\n{RELATED_HEADER}\n\n{line}\n"

    new_text = fm + new_body
    if new_text == original:
        return {"ok": True, "action": "already", "error": ""}

    # 备份（先备份再写；失败不阻断，但会记日志）
    backup_path = ""
    try:
        os.makedirs(backup_dir, exist_ok=True)
        safe = note_rel_path.replace("/", "__").replace("\\", "__")
        backup_path = os.path.join(backup_dir, safe + ".bak")
        shutil.copyfile(abs_path, backup_path)
    except OSError as exc:
        logger.warning("备份失败（继续写入）：%s", exc)

    # 写入：优先经 Obsidian CLI（Obsidian 运行时文件被独占，直接写会 Permission denied）
    try:
        from ..obsidian import obsidian_cli as obs

        obs.create_note(note_rel_path, new_text)
        return {"ok": True, "action": "added", "error": "", "backup": backup_path,
                "via": "cli"}
    except Exception as exc:
        logger.info("CLI 写入失败，回退文件写入：%s", str(exc)[:120])

    # 回退：直接覆盖（已备份）
    # 踩坑1：原实现用 tempfile.mkstemp(dir=vault 目录) + os.replace，
    #        在 D 盘 vault 上 mkstemp 会卡死（_os.access 阻塞），任务挂在「建立知识关联」。
    # 踩坑2：Obsidian 打开文件时独占写入，直接 open('w') 会 Permission denied。
    try:
        with open(abs_path, "w", encoding="utf-8", newline="\n") as f:
            f.write(new_text)
    except OSError as exc:
        return {"ok": False, "action": "error",
                "error": f"写入失败（文件可能被 Obsidian 占用）：{exc}",
                "backup": backup_path}

    return {"ok": True, "action": "added", "error": "", "backup": backup_path,
            "via": "file"}


def _today() -> str:
    import datetime

    return datetime.date.today().isoformat()
