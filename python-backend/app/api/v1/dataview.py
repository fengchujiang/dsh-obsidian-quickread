"""Dataview API：meta / refresh / preview / dql / note 创建（默认时间戳名）/ 模板 CRUD。"""
from __future__ import annotations

import datetime
import json

from fastapi import APIRouter, Request
from pydantic import BaseModel, Field

from ...core.errors import PKWError, envelope_ok
from ...services.dataview import conditions, dql
from ...services.dataview.indexer import VaultIndex
from ...services.obsidian import obsidian_cli as obs

router = APIRouter(prefix="/api/v1/dataview", tags=["dataview"])


def _index(request: Request) -> VaultIndex:
    idx = getattr(request.app.state, "dv_index", None)
    if idx is None:
        raise PKWError("PKW-1006", "Vault 索引服务尚未初始化", http_status=503)
    return idx


def _ensure_index(request: Request) -> VaultIndex:
    idx = _index(request)
    # vault 路径实时从配置桥取（设置页可改），路径变化时重建索引
    from ...services.obsidian import obsidian_cli as obs

    cfg = obs.load_config()
    vault_path = (cfg.get("vault_path") or "").strip()
    if not vault_path:
        raise PKWError("PKW-1006", "Obsidian Vault 路径未配置（设置→Obsidian）", http_status=503)
    if idx.vault_path != vault_path:
        idx.vault_path = vault_path
        idx._notes = []
        idx._mtimes = {}
    return idx


class TreeBody(BaseModel):
    tree: dict | None = None
    sort_field: str = Field(default="mtime", pattern="^(ctime|mtime)$")
    sort_dir: str = Field(default="DESC", pattern="^(ASC|DESC)$")
    limit: int | None = Field(default=None, ge=1, le=500)


class NoteBody(BaseModel):
    name: str = ""
    description: str = ""
    tree: dict | None = None
    sort_field: str = "mtime"
    sort_dir: str = "DESC"
    limit: int | None = None
    folder: str = ""
    condition_summary: str = ""


class TemplateBody(BaseModel):
    name: str
    description: str = ""
    tree: dict | None = None
    sort_field: str = "mtime"
    sort_dir: str = "DESC"
    limit: int | None = None


@router.post("/refresh")
def refresh(request: Request):
    idx = _ensure_index(request)
    return envelope_ok(idx.refresh(force=True))


@router.get("/meta")
def meta(request: Request):
    idx = _ensure_index(request)
    info = idx.ensure_fresh()
    return envelope_ok({**conditions.collect_meta(idx.all_notes()), "refresh": info})


@router.post("/preview")
def preview(body: TreeBody, request: Request):
    idx = _ensure_index(request)
    idx.ensure_fresh()
    matched = [n for n in idx.all_notes() if conditions.evaluate(body.tree, n)]
    matched.sort(
        key=lambda n: (n.get("ctime" if body.sort_field == "ctime" else "mtime") or ""),
        reverse=body.sort_dir == "DESC")
    rows = [{
        "title": n["title"],
        "path": n["path"],
        "folder": n["folder"],
        "tags": n["tags"],
        "status": n["status"],
        "mtime": n["mtime"],
    } for n in matched[: max(1, min(body.limit or 50, 200))]]
    return envelope_ok({"count": len(matched), "rows": rows})


@router.post("/dql")
def gen_dql(body: TreeBody, request: Request):
    idx = _ensure_index(request)
    idx.ensure_fresh()
    return envelope_ok({
        "dql": dql.generate_dql(body.tree, sort_field=body.sort_field,
                                sort_dir=body.sort_dir, limit=body.limit),
        "matched": sum(1 for n in idx.all_notes() if conditions.evaluate(body.tree, n)),
    })


@router.post("/note")
def create_note(body: NoteBody, request: Request):
    idx = _ensure_index(request)
    idx.ensure_fresh()
    name = (body.name or "").strip()
    if not name:
        # 默认名：Dataview查询 + 时间戳（YYYYMMDD-HHMMSS）
        name = "Dataview查询" + datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
    gen = dql.generate_dql(body.tree, sort_field=body.sort_field,
                           sort_dir=body.sort_dir, limit=body.limit)
    md = dql.build_query_note(name, body.description, body.condition_summary, gen)
    from ...services.link_collection.pipeline import sanitize_filename

    cfg = obs.load_config()
    obs.RAW_QUOTES["on"] = bool(cfg.get("raw_quotes"))
    folder = (body.folder or "").strip() or (cfg.get("dataview_dir") or "05_Dashboards")
    path = f"{folder}/{sanitize_filename(name)}.md"
    try:
        obs.create_note(path, md)
    except Exception as e:
        raise PKWError("PKW-1006", f"写入查询笔记失败：{str(e)[:250]}", http_status=502)
    return envelope_ok({"note_path": path, "dql": gen, "name": name})


# ---------- 模板 CRUD ----------

@router.get("/templates")
def list_templates(request: Request):
    rows = request.app.state.db.query_all(
        "SELECT * FROM query_templates ORDER BY updated_at DESC")
    return envelope_ok({"templates": [dict(r) for r in rows]})


@router.post("/templates")
def save_template(body: TemplateBody, request: Request):
    if not (body.name or "").strip():
        raise PKWError("PKW-1004", "模板名称不能为空")
    if body.tree is None:
        raise PKWError("PKW-1004", "条件树不能为空")
    gen = dql.generate_dql(body.tree, sort_field=body.sort_field, sort_dir=body.sort_dir,
                           limit=body.limit)
    now = request.app.state.db.query_one("SELECT datetime('now') AS n")["n"]
    db = request.app.state.db
    existing = db.query_one("SELECT id FROM query_templates WHERE name=?", (body.name,))
    if existing:
        db.execute(
            "UPDATE query_templates SET condition_tree=?, dql=?, view='TABLE', updated_at=? "
            "WHERE id=?", (json.dumps(body.tree, ensure_ascii=False), gen, now, existing["id"]))
        tid = existing["id"]
    else:
        tid = "T" + now.replace("-", "").replace(":", "").replace(" ", "")[:14]
        db.execute(
            "INSERT INTO query_templates(id, name, condition_tree, dql, view, created_at, updated_at) "
            "VALUES(?,?,?,?,?,?,?)",
            (tid, body.name.strip(), json.dumps(body.tree, ensure_ascii=False), gen,
             "TABLE", now, now))
    return envelope_ok({"id": tid, "name": body.name, "dql": gen})


@router.delete("/templates/{tid}")
def delete_template(tid: str, request: Request):
    n = request.app.state.db.execute("DELETE FROM query_templates WHERE id=?", (tid,)).rowcount
    if not n:
        raise PKWError("PKW-1003", f"模板不存在：{tid}", http_status=404)
    return envelope_ok({"deleted": tid})
