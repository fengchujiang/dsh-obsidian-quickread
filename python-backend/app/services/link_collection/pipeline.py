# -*- coding: utf-8 -*-
"""链接处理管线（server.py _process 的服务化迁移）。

流程：解析抽取 → 去重双保险（DB 唯一约束 + CLI 全库搜索）→ 配图下载/OCR
→ LLM 精华笔记（降级链接卡片兜底）→ 官方 CLI 写入 00_Inbox → 附件移入 vault。
任务状态持久化在 link_tasks，过程日志写入 task_logs。
"""
from __future__ import annotations

import datetime
import json
import logging
import os
import re
import sqlite3
from urllib.parse import urlparse

from ...core.config import get_settings

logger = logging.getLogger("pkw.links.pipeline")


def _now() -> str:
    return datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def norm_url(url: str) -> str:
    """规范化 URL：小写 host、去 fragment、去尾斜杠（数据库去重键）。"""
    try:
        p = urlparse(str(url).strip())
        if not p.scheme:
            return str(url).strip().rstrip("/")
        path = re.sub(r"/+$", "", p.path or "")
        return f"{p.scheme.lower()}://{p.netloc.lower()}{path}" + (
            f"?{p.query}" if p.query else ""
        )
    except Exception:
        return str(url)


def sanitize_filename(name):
    name = re.sub(r'[\\/:*?"<>|\r\n\t]', "", str(name))
    name = re.sub(r"\s+", " ", name).strip()
    return name.strip(" .")[:60] or "未命名"


def yaml_q(v):
    return "'" + str(v).replace("'", "''") + "'"


def build_frontmatter(url, author, ntype, tags):
    return "\n".join([
        "---",
        f"source: {yaml_q(url)}",
        "status: '未读'",
        f"type: {yaml_q(ntype)}",
        f"author: {yaml_q(author or '')}",
        f"collected: {yaml_q(datetime.date.today().isoformat())}",
        "tags: [" + ", ".join(yaml_q(t) for t in tags) + "]",
        "---", "",
    ])


def _button_block() -> str:
    try:
        path = get_settings().data_dir / "button_block.txt"
        return "\n\n" + path.read_text(encoding="utf-8").strip() + "\n"
    except Exception:
        return ""


def _update(db, task_id: str, **fields) -> None:
    if not fields:
        return
    fields["updated_at"] = _now()
    cols = ", ".join(f"{k}=?" for k in fields)
    db.execute(f"UPDATE link_tasks SET {cols} WHERE id=?", (*fields.values(), task_id))


def _log(db, task_id: str, level: str, message: str) -> None:
    db.execute(
        "INSERT INTO task_logs(task_type, task_id, level, ts, message) VALUES(?,?,?,?,?)",
        ("link", task_id, level, _now(), str(message)[:2000]),
    )


def _fallback_card(url, reason, data=None):
    """抓取/总结失败时的降级链接卡片（不静默丢失）。"""
    title = (data or {}).get("title") or urlparse(url).netloc or "链接卡片"
    body = ("## 原文\n[%s](%s)\n\n> 这是一张链接卡片：自动处理未完成。\n> 说明：%s\n\n"
            "请打开原文阅读，或稍后重试。" % (title, url, reason))
    return {"title": title, "body": body, "tags": ["待整理"]}


def _should_download_images(data):
    """按文章类型决定是否下载正文图片（用户规格）。

    | 类型 | 是否下载 | 依据 |
    |---|---|---|
    | 微信**图片推文**（图片消息/小绿书） | ✅ 下载全部 | 抽取器 `appmsg_type=10002` / `item_show_type=8` |
    | 微信**普通推文** | ❌ 不下载 | 有 `js_content` 正文容器，以内容总结为主 |
    | 小红书 | ✅ 下载全部 | 笔记以图为主，图片即内容 |
    | 其他平台 | ✅ 有图就下载 | 维持原有行为 |

    判别依据由 `extractors/weixin.py::_detect_image_article()` 产出（服务端字段优先，
    **不使用「文字少+图多」启发式** —— 那正是早期误判的根因）。
    """
    utype = data.get("url_type") or ""
    if utype == "weixin":
        return bool(data.get("image_article"))
    if utype == "xiaohongshu":
        return True
    return True


def _process_images(tmp_dir, data, cfg):
    """下载配图到 tmp_dir + OCR。返回 [{url,file,ocr}]。

    可靠性要求（用户规格「确保全部图片下载成功」）：
    - 逐张下载失败会重试（download_image 内部含 1 次重试），仍失败则记录到 failed；
    - 下载后校验文件确实落盘且非空，避免「笔记里有链接、磁盘上没文件」；
    - 返回结构与失败明细都写进日志，便于定位。
    """
    from .extractors.common import download_image

    imgs = data.get("images") or []
    if not imgs:
        return []
    max_imgs = int(cfg.get("max_images") or 30)
    utype = data.get("url_type") or ""
    referer = {"weixin": "https://mp.weixin.qq.com/",
               "xiaohongshu": "https://www.xiaohongshu.com/"}.get(utype, "")
    ocr_on = bool(cfg.get("ocr_enable", True))
    if ocr_on:
        from .ocr import ocr_image
    out = []
    failed = []
    for i, u in enumerate(imgs[:max_imgs], 1):
        r = None
        for attempt in range(2):  # 二次尝试（换 UA 头重试）
            r = download_image(u, tmp_dir, index=i, referer=referer)
            if r:
                break
        if not r:
            failed.append(u)
            continue
        name, nbytes = r
        full = os.path.join(tmp_dir, name)
        # 落盘校验：必须存在且大小一致，否则视为失败
        try:
            if not os.path.exists(full) or os.path.getsize(full) != len(nbytes) or len(nbytes) < 1024:
                failed.append(u)
                continue
        except OSError:
            failed.append(u)
            continue
        ocr_text = ocr_image(full) if ocr_on else ""
        out.append({"url": u, "file": name, "ocr": ocr_text})
    data["_images_failed"] = failed
    data["_images_total"] = min(len(imgs), max_imgs)
    return out


def _bridge_write_file(src, dst, cfg):
    """通过 CLI 桥（`/write-file`）把文件写入 vault 附件目录。

    何时需要：杀软（如火绒）拦截 venv `python.exe` 直接写 vault 所在盘
    （`PermissionError: [Errno 13/WinError 5]`），且**进程链防护**连它派生
    的 powershell/系统 python 也一起拦；但 CLI 桥是系统 pythonw、由 DSH
    宿主派生，信任链独立，实测可写（0.21.0 实测定论）。

    返回 True=写入成功；False=失败（桥不可用/桥也被拦）。
    """
    import json as _json
    import urllib.request as _urlreq

    base = (cfg.get("cli_bridge_url") or "http://127.0.0.1:8795").rstrip("/")
    payload = _json.dumps({"src": src, "dst": dst}).encode("utf-8")
    req = _urlreq.Request(
        f"{base}/write-file", data=payload, method="POST",
        headers={"Content-Type": "application/json"})
    try:
        with _urlreq.urlopen(req, timeout=30) as r:
            d = _json.loads(r.read().decode("utf-8"))
        if d.get("ok"):
            return True
        logger.warning("bridge /write-file 失败: %s", d.get("error"))
        return False
    except Exception as exc:
        logger.warning("bridge /write-file 请求异常: %s", str(exc)[:120])
        return False


def _move_images_to_vault(tmp_dir, images, cfg):
    """把临时目录中的图片移入 vault/06_Attachments（hash 命名天然去重）。

    返回 (moved, missing)：missing 为移动失败的条目（供笔记里降级为普通链接，避免占位空图）。

    写入策略（0.21.0）：
    1. 先尝试直接 `shutil.move`；
    2. 若被杀软拦截（`PermissionError`/`OSError[WinError 5/13]`）→
       降级走 CLI 桥 `/write-file`（系统 pythonw，信任链独立）；
    3. 桥也失败 → 计入 missing（笔记中降级为原始链接，不造假占位）。
    """
    import shutil

    vault = cfg.get("vault_path") or ""
    att = os.path.join(vault, "06_Attachments")
    moved = 0
    missing = []
    av_blocked = False  # 首次直写失败后标记，避免逐图重复尝试浪费时间
    for i in images:
        src = os.path.join(tmp_dir, i["file"])
        dst = os.path.join(att, i["file"])
        try:
            if os.path.exists(dst):
                if os.path.exists(src):
                    os.remove(src)
            elif av_blocked or not os.path.exists(src):
                if not os.path.exists(src):
                    missing.append(i)
                    continue
                # av_blocked 且 dst 不存在 → 直接走桥
                if not _bridge_write_file(src, dst, cfg):
                    missing.append(i)
                    continue
            else:
                try:
                    shutil.move(src, dst)
                except PermissionError:
                    # 杀软拦截 venv python 直写 vault → 桥降级
                    av_blocked = True
                    if not _bridge_write_file(src, dst, cfg):
                        missing.append(i)
                        continue
                    # 桥成功后 src 已被桥删除，跳过下面的直写校验
                    if os.path.exists(dst) and os.path.getsize(dst) >= 1024:
                        moved += 1
                        continue
                    missing.append(i)
                    continue
            # 移动后再校验一次，确保 vault 里真的有这个文件
            if not os.path.exists(dst) or os.path.getsize(dst) < 1024:
                missing.append(i)
                continue
            moved += 1
        except PermissionError:
            # os.makedirs(att) 等也可能被拦 → 尝试桥（桥内部会 makedirs）
            if not _bridge_write_file(src, dst, cfg):
                missing.append(i)
                continue
            if os.path.exists(dst) and os.path.getsize(dst) >= 1024:
                moved += 1
            else:
                missing.append(i)
        except Exception:
            missing.append(i)
    if av_blocked and missing:
        logger.warning(
            "直接写 vault 被拦截（杀软防护），已走 CLI 桥；%d 张仍失败。"
            "建议：把项目 python-backend\\.venv\\Scripts\\python.exe 加入杀软信任列表",
            len(missing))
    try:
        os.rmdir(tmp_dir)
    except OSError:
        pass
    return moved, missing


def process_task(db, task_id: str) -> None:
    """处理一个任务（队列 worker 调用）。永不抛出——一切失败落库为 error。"""
    from ..ai import llm
    from ..obsidian import obsidian_cli as obs
    from . import router

    row = db.query_one("SELECT * FROM link_tasks WHERE id=?", (task_id,))
    if row is None:
        return
    url = row["url"]
    tmp_root = get_settings().data_dir / "tmp"
    tmp_root.mkdir(parents=True, exist_ok=True)
    tmp_dir = os.path.join(str(tmp_root), task_id)
    try:
        cfg = obs.load_config()
        obs.RAW_QUOTES["on"] = bool(cfg.get("raw_quotes"))

        # 1. 解析抽取
        _update(db, task_id, state="running", stage="正在解析", progress=10, error=None)
        _log(db, task_id, "info", f"开始处理：{url}")
        try:
            data = router.fetch(url, sessdata=(cfg.get("sessdata") or ""))
        except Exception as e:
            data = {"url_type": "unknown", "url": url, "needs_manual": True,
                    "reason": f"抓取失败: {str(e)[:200]}", "title": ""}
            _log(db, task_id, "warn", f"抓取异常：{str(e)[:200]}")
        if data.get("error"):
            data["needs_manual"] = True
            data.setdefault("reason", f"抓取异常: {str(data['error'])[:200]}")
        url = data.get("url") or url
        platform = data.get("url_type") or router.classify(url)
        _update(db, task_id, url=url, platform=platform, progress=25)

        # 2. 去重：**以 vault 中 frontmatter 的 source 为权威标准**（用户规格）
        #    顺序很重要——先查 vault（事实来源），再查 DB（可能是残留记录）。
        _update(db, task_id, stage="正在提取内容", progress=30)
        try:
            db.execute("UPDATE link_tasks SET url_norm=?, updated_at=? WHERE id=?",
                       (norm_url(url), _now(), task_id))
        except sqlite3.IntegrityError:
            # DB 唯一约束冲突：需进一步确认 vault 里是否真的还有这篇笔记
            _log(db, task_id, "info", "数据库已存在同 URL 记录，检查 vault 实际状态")
        from ..obsidian import vault_source

        vault_path = (cfg.get("vault_path") or "").strip()
        existing = None
        if vault_path:
            try:
                existing = vault_source.find_in_vault(url, vault_path)
            except Exception as exc:
                _log(db, task_id, "warn", f"vault 查重失败：{str(exc)[:150]}")
        if existing:
            _update(db, task_id, state="duplicate", finished_at=_now(), progress=100,
                    stage="已完成", note_path=existing,
                    title=os.path.basename(existing)[:-3] if existing.endswith(".md") else existing)
            _log(db, task_id, "info", f"重复：vault 中已存在该来源的笔记 → {existing}")
            return

        # 3. 生成笔记：需人工 → 链接卡片；正常 → LLM 精华笔记
        reason = data.get("reason") or ""
        manual = False
        if data.get("needs_manual"):
            note = _fallback_card(url, reason or "自动处理未完成，需人工处理", data)
            manual = True
            _log(db, task_id, "warn", f"降级为链接卡片：{reason or '需人工处理'}")
        else:
            _update(db, task_id, stage="正在提取内容", progress=40)
            images = []
            # 用户规格：普通公众号文章不下载正文图片；仅「图片型公众号」与小红书下载全部图片
            kind = data.get("article_kind") or ""
            kreason = data.get("kind_reason") or ""
            if _should_download_images(data):
                try:
                    images = _process_images(tmp_dir, data, cfg)
                    if images:
                        data["images"] = images
                        _log(db, task_id, "info",
                             f"配图下载/OCR 完成 {len(images)} 张"
                             + (f"（类型：{kind}｜{kreason}）" if kind else ""))
                    failed = data.get("_images_failed") or []
                    if failed:
                        _log(db, task_id, "warn",
                             f"有 {len(failed)} 张图片下载失败（笔记中将降级为原始链接）")
                except Exception as e:
                    data.pop("images", None)
                    _log(db, task_id, "warn", f"配图处理失败（已跳过）：{str(e)[:150]}")
            else:
                data.pop("images", None)
                _log(db, task_id, "info",
                     "按策略不下载正文图片（普通图文，以内容总结为主）"
                     + (f"｜判别依据：{kreason}" if kreason else ""))
            _update(db, task_id, stage="正在AI整理", progress=60)
            titles = [t for _, t in obs.link_candidates()]
            tag_counts = {}
            try:
                tag_counts = obs.list_tags()
            except Exception:
                pass
            try:
                note = llm.build_note(data, titles, tag_counts)
            except llm.LLMError as e:
                note = _fallback_card(url, f"AI 总结失败：{e}", data)
                manual = True
                _log(db, task_id, "warn", f"AI 总结失败，降级卡片：{str(e)[:200]}")

        # 4. 写入 Obsidian
        archive_dir = cfg.get("default_dir") or "00_Inbox"
        title = sanitize_filename(note["title"])
        _update(db, task_id, stage="正在写入 Obsidian", progress=85, title=note["title"],
                manual=1 if manual else 0)
        final_title = title
        clash = db.query_one(
            "SELECT id FROM link_tasks WHERE note_path=? AND id<>?",
            (f"{archive_dir}/📥 {title}.md", task_id))
        if clash:
            final_title = f"{title}-{datetime.date.today().strftime('%m%d')}"
        path = f"{archive_dir}/📥 {final_title}.md"
        content = (build_frontmatter(url, data.get("author") or "",
                                     data.get("url_type") or "webpage", note["tags"])
                   + "\n" + note["body"].strip() + "\n" + _button_block())
        images = data.get("images") or []
        # 先落盘图片，再写笔记：确保 wikilink 指向的文件真实存在（否则 Obsidian 显示"找不到"）
        moved, missing = (0, [])
        if images:
            moved, missing = _move_images_to_vault(tmp_dir, images, cfg)
            _update(db, task_id, images_count=moved)
            if missing:
                _log(db, task_id, "warn",
                     f"{len(missing)} 张图片未能写入 06_Attachments，笔记中降级为原始链接")
        if images:
            ok_files = [i for i in images if i not in missing]
            parts = []
            for i in ok_files:
                # 用完整路径 wikilink，避免同名文件歧义 + 明确指向附件目录
                parts.append(f"![[06_Attachments/{i['file']}]]")
            for i in missing:
                # 下载/移动失败：降级为可点击的原始链接（绝不留下无效占位）
                parts.append(f"- [图片下载失败，点击查看原图]({i['url']})")
            sec = "\n".join(parts)
            head = f"## 图片（{moved} 张，已下载至 06_Attachments）"
            if missing:
                head += f"，{len(missing)} 张失败"
            img_block = f"\n\n{head}\n\n{sec}\n"
            if "## 原文" in content:
                content = content.replace("## 原文", img_block.strip() + "\n\n## 原文", 1)
            else:
                content += img_block
        obs.create_note(path, content)
        # 新笔记已落盘 → 让 vault source 索引失效，下次查重能立即命中这篇
        try:
            vault_source.index().invalidate()
        except Exception:
            pass
        _update(db, task_id, state="done", note_path=path, title=note["title"],
                tags=json.dumps(note.get("tags", []), ensure_ascii=False),
                finished_at=_now(), progress=100, stage="已完成")
        _log(db, task_id, "info", f"已写入笔记：{path}；标签：{'、'.join(note.get('tags', []))}")
    except obs.CliUnavailableError as e:
        _update(db, task_id, state="error", error=f"Obsidian CLI 不可用：{e}",
                finished_at=_now(), stage="失败")
        _log(db, task_id, "error", f"Obsidian CLI 不可用：{e}")
    except Exception as e:
        logger.exception("link task %s failed", task_id)
        _update(db, task_id, state="error", error=str(e)[:300], finished_at=_now(), stage="失败")
        _log(db, task_id, "error", str(e)[:300])
