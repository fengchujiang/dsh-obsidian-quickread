"""知识归纳 API（改版）：笔记选择 / 快捷范围 / 知识专题后台任务。

保留旧的三端点（text/organize/write）以兼容历史调用，但前端改版后只使用 /jobs 系列。
"""
from __future__ import annotations

import datetime
import json
import os
import re

from fastapi import APIRouter, File, Request, UploadFile
from pydantic import BaseModel, Field

from ...core.errors import PKWError, envelope_ok
from ...services.knowledge import summarizer
from ...services.knowledge.parser import ParseError, extract_url_content, parse_bytes

router = APIRouter(prefix="/api/v1/knowledge", tags=["knowledge"])


def _now() -> str:
    return datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def _new_id() -> str:
    import uuid

    return "K" + datetime.datetime.now().strftime("%y%m%d%H%M%S") + uuid.uuid4().hex[:6]


def _jobs(request: Request):
    q = getattr(request.app.state, "kjobs", None)
    if q is None:
        raise PKWError("PKW-1006", "知识任务队列未初始化", http_status=503)
    return q


def _vault(request: Request) -> str:
    from ...services.obsidian import obsidian_cli as obs

    try:
        path = (obs.load_config().get("vault_path") or "").strip()
    except Exception:
        path = ""
    if not path or not os.path.isdir(path):
        raise PKWError("PKW-1006", "Obsidian Vault 路径未配置或不存在（设置 → Obsidian）",
                       http_status=503)
    return path


def _index(request: Request, vault: str):
    """复用 Dataview 的 Vault 索引（已含 frontmatter/标签/时间），不重复实现扫描。"""
    from ...services.dataview.indexer import VaultIndex

    index = getattr(request.app.state, "kj_index", None)
    if index is None or index.vault_path != vault:
        index = VaultIndex(vault)
        request.app.state.kj_index = index
    index.ensure_fresh(max_age_sec=20)
    return index


def _note_row(n: dict) -> dict:
    from ...services.knowledge.source_resolver import has_source, parse_source_field

    fm = n.get("fm") or {}
    refs = parse_source_field(fm.get("source"))
    created = str(fm.get("created") or fm.get("collected") or "")[:10]
    return {
        "path": n.get("path") or "",
        "title": n.get("title") or "",
        "folder": n.get("folder") or "",
        "tags": [str(t).lstrip("#") for t in (n.get("tags") or [])],
        "ctime": n.get("ctime") or "",
        "mtime": n.get("mtime") or "",
        "created_field": created,
        "has_source": has_source(fm),
        "source_count": len(refs),
        "source_kinds": sorted({r.kind for r in refs}),
        "words": n.get("words") or 0,
    }


# ---------- 笔记选择与快捷范围 ----------

@router.get("/notes")
def list_notes(request: Request, q: str = "", folder: str = "", tag: str = "",
               has_source: str = "", sort: str = "mtime", limit: int = 2000):
    """Vault 笔记列表（供「选择 Obsidian 笔记」弹窗；索引缓存，不全量重扫）。"""
    vault = _vault(request)
    index = _index(request, vault)
    rows = [_note_row(n) for n in index.all_notes()]

    if q:
        needle = q.lower()
        rows = [r for r in rows if needle in r["title"].lower() or needle in r["path"].lower()]
    if folder:
        rows = [r for r in rows if r["folder"] == folder or r["folder"].startswith(folder + "/")]
    if tag:
        t = tag.lstrip("#")
        rows = [r for r in rows if any(x == t or x.startswith(t + "/") for x in r["tags"])]
    if has_source in ("1", "true", "yes"):
        rows = [r for r in rows if r["has_source"]]
    elif has_source in ("0", "false", "no"):
        rows = [r for r in rows if not r["has_source"]]

    if sort == "ctime":
        rows.sort(key=lambda r: r["ctime"], reverse=True)
    elif sort == "title":
        rows.sort(key=lambda r: r["title"])
    else:
        rows.sort(key=lambda r: r["mtime"], reverse=True)

    folders = sorted({r["folder"] for r in rows if r["folder"]})
    tags: dict[str, int] = {}
    for r in rows:
        for t in r["tags"]:
            tags[t] = tags.get(t, 0) + 1
    return envelope_ok({
        "notes": rows[: max(1, min(limit, 5000))],
        "total": len(rows),
        "folders": folders,
        "tags": [k for k, _ in sorted(tags.items(), key=lambda kv: -kv[1])][:80],
        "with_source": sum(1 for r in rows if r["has_source"]),
    })


def _quick_filter(rows: list[dict], days: int) -> list[dict]:
    """按「今天 / 近 N 天」筛选：优先 created/collected 字段，回退 ctime。"""
    today = datetime.date.today()
    start = today - datetime.timedelta(days=days - 1) if days > 1 else today
    out = []
    for r in rows:
        date_str = r.get("created_field") or ""
        src = r.get("ctime") or ""
        try:
            d = datetime.date.fromisoformat(date_str) if date_str else \
                datetime.date.fromisoformat(str(src)[:10])
        except ValueError:
            continue
        if d > today:          # 未来日期不计入
            continue
        if start <= d <= today:
            out.append({**r, "matched_date": d.isoformat()})
    return out


@router.get("/quick-range")
def quick_range(request: Request, range: str = "today"):
    """快捷整理预览：返回该范围内的笔记（前端先确认，再创建任务）。"""
    days = {"today": 1, "7d": 7, "30d": 30}.get(range)
    if days is None:
        raise PKWError("PKW-1004", "range 必须是 today / 7d / 30d")
    vault = _vault(request)
    index = _index(request, vault)
    rows = [_note_row(n) for n in index.all_notes()]
    matched = _quick_filter(rows, days)
    matched.sort(key=lambda r: r["matched_date"], reverse=True)
    return envelope_ok({
        "range": range,
        "days": days,
        "notes": matched,
        "total": len(matched),
        "with_source": sum(1 for r in matched if r["has_source"]),
        "without_source": sum(1 for r in matched if not r["has_source"]),
        "source_count": sum(r["source_count"] for r in matched),
    })


# ---------- 任务 ----------

class JobBody(BaseModel):
    mode: str = Field(default="manual")
    raw_text: str = ""
    note_paths: list[str] = Field(default_factory=list)
    force: bool = False


@router.post("/jobs")
def create_job(body: JobBody, request: Request):
    raw = (body.raw_text or "").strip()
    paths = [p for p in (body.note_paths or []) if p]
    if not raw and not paths:
        raise PKWError("PKW-1004", "请粘贴原文或至少选择一篇笔记")
    if body.mode not in ("manual", "today", "7d", "30d"):
        raise PKWError("PKW-1004", "mode 必须是 manual / today / 7d / 30d")
    if len(raw) > 200000:
        raise PKWError("PKW-1004", "原文过长（上限 20 万字符）")
    res = _jobs(request).create(body.mode, raw, paths, force=body.force)
    return envelope_ok(res)


@router.get("/jobs")
def list_jobs(request: Request, limit: int = 10):
    return envelope_ok({"jobs": _jobs(request).list(limit)})


@router.get("/jobs/{job_id}")
def get_job(job_id: str, request: Request):
    job = _jobs(request).get(job_id)
    if job is None:
        raise PKWError("PKW-1003", f"任务不存在：{job_id}", http_status=404)
    return envelope_ok(job)


@router.post("/jobs/{job_id}/cancel")
def cancel_job(job_id: str, request: Request):
    ok, msg = _jobs(request).cancel(job_id)
    if not ok:
        raise PKWError("PKW-1005", msg, http_status=409)
    return envelope_ok({"cancelled": job_id})


@router.post("/jobs/{job_id}/retry")
def retry_job(job_id: str, request: Request):
    res = _jobs(request).retry(job_id)
    if not res.get("ok"):
        raise PKWError("PKW-1005", res.get("message") or "重试失败", http_status=409)
    return envelope_ok(res)


# ================= 旧端点（保留兼容；新版前端不再调用） =================

def _get_task(request: Request, task_id: str) -> dict:
    row = request.app.state.db.query_one(
        "SELECT * FROM knowledge_tasks WHERE id=?", (task_id,))
    if row is None:
        raise PKWError("PKW-1003", f"知识任务不存在：{task_id}", http_status=404)
    return dict(row)


def _insert_task(db, task_id: str, source_type: str, source_ref: str,
                 raw_content: str) -> None:
    db.execute(
        "INSERT INTO knowledge_tasks(id, source_type, source_ref, raw_content, "
        "status, created_at, updated_at) VALUES(?,?,?,?,?,?,?)",
        (task_id, source_type, source_ref, raw_content[:200000],
         "draft", _now(), _now()))


class TextBody(BaseModel):
    content: str = ""
    title: str = ""


class UrlBody(BaseModel):
    url: str = ""


class WriteBody(BaseModel):
    folder: str = ""
    title: str = ""


@router.post("/tasks/text")
def create_from_text(body: TextBody, request: Request):
    content = (body.content or "").strip()
    if len(content) < 10:
        raise PKWError("PKW-1004", "内容太短（至少 10 个字符）")
    task_id = _new_id()
    _insert_task(request.app.state.db, task_id, "text", body.title or "手动输入", content)
    return envelope_ok(_get_task(request, task_id))


@router.post("/tasks/url")
def create_from_url(body: UrlBody, request: Request):
    url = (body.url or "").strip()
    if not url.startswith(("http://", "https://")):
        raise PKWError("PKW-1004", "请提供 http(s) 链接")
    try:
        extracted = extract_url_content(url)
    except ParseError as e:
        raise PKWError("PKW-1006", str(e), http_status=502)
    task_id = _new_id()
    _insert_task(request.app.state.db, task_id, "url", extracted["url"], extracted["text"])
    return envelope_ok(_get_task(request, task_id))


@router.post("/tasks/file")
async def create_from_file(request: Request, file: UploadFile = File(...)):
    filename = file.filename or ""
    data = await file.read()
    if not data:
        raise PKWError("PKW-1004", "空文件")
    try:
        text = parse_bytes(filename, data)
    except ParseError as e:
        raise PKWError("PKW-1004", str(e))
    if len(text.strip()) < 10:
        raise PKWError("PKW-1004", "文件中未提取到有效文本")
    task_id = _new_id()
    _insert_task(request.app.state.db, task_id, "file", filename, text)
    return envelope_ok(_get_task(request, task_id))


@router.get("/tasks/{task_id}")
def get_task(task_id: str, request: Request):
    return envelope_ok(_get_task(request, task_id))


@router.post("/tasks/{task_id}/organize")
def organize(task_id: str, request: Request):
    task = _get_task(request, task_id)
    raw = task.get("raw_content") or ""
    source_url = task["source_ref"] if task["source_type"] == "url" else ""
    from ...services.obsidian import obsidian_cli as obs

    titles, tag_counts = [], {}
    try:
        titles = [t for _, t in obs.link_candidates()]
        tag_counts = obs.list_tags()
    except Exception:
        pass
    try:
        note = summarizer.summarize(raw, source_url=source_url,
                                    link_titles=titles, tag_counts=tag_counts)
    except Exception as e:
        raise PKWError("PKW-1006", f"AI 整理失败：{str(e)[:250]}", http_status=502)
    result_md = summarizer.build_knowledge_note(note, source_url=source_url)
    request.app.state.db.execute(
        "UPDATE knowledge_tasks SET status='preview', title=?, tags=?, result_md=?, "
        "updated_at=? WHERE id=?",
        (note["title"], json.dumps(note["tags"], ensure_ascii=False),
         result_md, _now(), task_id))
    return envelope_ok(_get_task(request, task_id))


@router.post("/tasks/{task_id}/write")
def write_note(task_id: str, body: WriteBody, request: Request):
    task = _get_task(request, task_id)
    if task.get("status") != "preview" or not task.get("result_md"):
        raise PKWError("PKW-1005", "请先完成 AI 整理（预览）再写入", http_status=409)
    from ...services.link_collection.pipeline import sanitize_filename
    from ...services.obsidian import obsidian_cli as obs

    cfg = obs.load_config()
    obs.RAW_QUOTES["on"] = bool(cfg.get("raw_quotes"))
    folder = (body.folder or "").strip() or (cfg.get("knowledge_dir") or "00_Inbox")
    title = sanitize_filename(body.title or task.get("title") or "未命名笔记")
    path = f"{folder}/📥 {title}.md"
    try:
        obs.create_note(path, task["result_md"])
    except Exception as e:
        raise PKWError("PKW-1006", f"写入 Obsidian 失败：{str(e)[:250]}", http_status=502)
    request.app.state.db.execute(
        "UPDATE knowledge_tasks SET status='written', folder=?, updated_at=? WHERE id=?",
        (folder, _now(), task_id))
    return envelope_ok({"note_path": path, "folder": folder, "title": title})
