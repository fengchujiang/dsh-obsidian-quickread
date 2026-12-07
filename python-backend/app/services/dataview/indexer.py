# -*- coding: utf-8 -*-
"""Vault 只读索引器：遍历 .md 解析 frontmatter/标签/时间/文件夹，供 Dataview 预览。

与 Dataview 语义对齐的关键约定：
- file.tags = frontmatter tags + 正文内联 #标签，统一加 # 前缀（Dataview 同款）；
- file.ctime/mtime 用文件系统 stat（Dataview 同款）；
- 只读：绝不修改 vault 内任何文件；.obsidian/.trash 等隐藏目录跳过。
"""
from __future__ import annotations

import logging
import os
import re
import threading
from datetime import datetime

logger = logging.getLogger("pkw.dataview")

_SKIP_DIRS = {".obsidian", ".trash", ".git", "node_modules"}
_INLINE_TAG = re.compile(r"(?:^|[\s(（【>，,；;])#([\w/\u4e00-\u9fff\-]+)", re.M)
_FM_BLOCK = re.compile(r"\A---\r?\n(.*?)\r?\n---\r?\n?", re.S)
_SETTINGS_KEYS = {"tags", "tag", "status", "type", "title", "author"}


def parse_frontmatter(text: str) -> tuple[dict, str]:
    """极简 frontmatter 解析（key: value / key: [a, b] / key:\n- item），失败返回空。"""
    m = _FM_BLOCK.match(text)
    if not m:
        return {}, text
    raw = m.group(1)
    body = text[m.end():]
    fm: dict = {}
    current_key = None
    for line in raw.splitlines():
        if not line.strip() or line.strip().startswith("#"):
            continue
        if line.startswith((" ", "\t", "-")) and current_key:
            item = line.strip().lstrip("-").strip()
            if item:
                fm.setdefault(current_key, [])
                if isinstance(fm[current_key], list):
                    fm[current_key].append(item.strip("'\""))
            continue
        if ":" in line:
            key, _, val = line.partition(":")
            key = key.strip()
            val = val.strip()
            current_key = key
            if val == "":
                fm[key] = None  # 可能是列表头
            elif val.startswith("[") and val.endswith("]"):
                items = [v.strip().strip("'\"") for v in val[1:-1].split(",") if v.strip()]
                fm[key] = items
            else:
                fm[key] = val.strip("'\"")
    return fm, body


def extract_inline_tags(body: str) -> list[str]:
    return [t for t in _INLINE_TAG.findall(body or "")]


class VaultIndex:
    """内存索引 + mtime 增量刷新（线程安全）。"""

    def __init__(self, vault_path: str):
        self.vault_path = vault_path
        self._lock = threading.RLock()
        self._notes: list[dict] = []
        self._mtimes: dict[str, float] = {}
        self._last_refresh: float = 0.0

    def _stat_paths(self) -> dict[str, float]:
        import json as _json

        # vault 路径可能被设置页改过：优先读 app_settings 的 obsidian.vault_path
        try:
            from ...services.legacy_bridge import load_config as _lc  # noqa: F401
        except Exception:
            pass
        current: dict[str, float] = {}
        for root, dirs, files in os.walk(self.vault_path):
            dirs[:] = [d for d in dirs if d not in _SKIP_DIRS and not d.startswith(".")]
            for fn in files:
                if not fn.lower().endswith(".md"):
                    continue
                full = os.path.join(root, fn)
                try:
                    current[full] = os.stat(full).st_mtime
                except OSError:
                    continue
        return current

    def _parse_note(self, full: str) -> dict | None:
        try:
            with open(full, encoding="utf-8", errors="replace") as f:
                text = f.read()
            st = os.stat(full)
        except OSError:
            return None
        fm, body = parse_frontmatter(text)
        rel = os.path.relpath(full, self.vault_path).replace("\\", "/")
        folder = rel.rsplit("/", 1)[0] if "/" in rel else ""
        name = os.path.basename(full)[:-3]

        tags: set[str] = set()
        raw_tags = fm.get("tags") or fm.get("tag") or []
        if isinstance(raw_tags, str):
            raw_tags = [raw_tags]
        for t in raw_tags or []:
            t = str(t).strip().lstrip("#")
            if t:
                tags.add("#" + t)
        for t in extract_inline_tags(body):
            tags.add("#" + t)

        title = str(fm.get("title") or name)
        status = str(fm.get("status") or "")
        return {
            "path": rel,
            "title": title,
            "folder": folder,
            "tags": sorted(tags),
            "status": status,
            "type": str(fm.get("type") or ""),
            "author": str(fm.get("author") or ""),
            "fm": {k: v for k, v in fm.items() if v is not None},
            "ctime": datetime.fromtimestamp(st.st_ctime).isoformat(timespec="seconds"),
            "mtime": datetime.fromtimestamp(st.st_mtime).isoformat(timespec="seconds"),
            "size": st.st_size,
            "words": len(re.sub(r"\s+", "", body)),
            "content": body,
        }

    def refresh(self, force: bool = False) -> dict:
        """增量刷新：删除消失文件、重解析 mtime 变化文件、新增新文件。"""
        with self._lock:
            current = self._stat_paths()
            if not force and current == self._mtimes and self._notes:
                self._last_refresh = datetime.now().timestamp()
                return {"changed": 0, "total": len(self._notes)}
            changed = 0
            new_notes = []
            known = {n["path"]: n for n in self._notes}
            for full, mtime in current.items():
                rel = os.path.relpath(full, self.vault_path).replace("\\", "/")
                old = known.get(rel)
                if old and self._mtimes.get(full) == mtime:
                    new_notes.append(old)
                    continue
                note = self._parse_note(full)
                if note is not None:
                    new_notes.append(note)
                    changed += 1
            self._notes = new_notes
            self._mtimes = current
            self._last_refresh = datetime.now().timestamp()
            logger.info("vault index refreshed: total=%s changed=%s", len(new_notes), changed)
            return {"changed": changed, "total": len(new_notes)}

    def ensure_fresh(self, max_age_sec: float = 30.0) -> dict:
        with self._lock:
            if self._last_refresh and datetime.now().timestamp() - self._last_refresh < max_age_sec:
                return {"changed": 0, "total": len(self._notes)}
        return self.refresh()

    def all_notes(self) -> list[dict]:
        with self._lock:
            return list(self._notes)
