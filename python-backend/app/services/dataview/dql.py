# -*- coding: utf-8 -*-
"""DQL 生成器：条件树 → Dataview 查询语言（TABLE 视图）。

语法对齐 Dataview 0.5.x：
- FROM "文件夹"（多文件夹 OR 合并；include/exclude 文件夹分别落 WHERE 与排除）
- 标签：contains(file.tags, "#AI")（file.tags 含 frontmatter+内联、# 前缀；
  contains 为子串匹配 → 天然支持层级标签 #领域 匹配 #领域/AI）
- 关键词：contains(file.title/content, "…")；文件名 econtains(file.name, "…")
- 状态：econtains(status, "未读")
- NOT：!(...)；OR 组：(...) OR (...)
- 排序：SORT file.ctime/mtime DESC/ASC；LIMIT 可选
字符串转义：DQL 字符串内 双引号→\\"、反斜杠→\\\\。
"""
from __future__ import annotations

import datetime as dt
import re

_TIME_RANGES = ("today", "week", "d30", "d90", "custom", "any")
_IDENT = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")

_TIME_RANGES = ("today", "week", "month", "quarter", "year")


def _norm_tag(t: str) -> str:
    t = str(t).strip()
    return "#" + t.lstrip("#") if t else ""


def _q(s: str) -> str:
    """DQL 字符串字面量转义。"""
    return '"' + str(s).replace("\\", "\\\\").replace('"', '\\"') + '"'


def _dql_date(offset_days: int) -> str:
    d = dt.date.today() - dt.timedelta(days=offset_days)
    return f"date({d.isoformat()})"


def _leaf_dql(leaf: dict) -> str | None:
    ltype = leaf.get("type")
    mode = leaf.get("mode") or "include"
    exclude = mode == "exclude"

    if ltype == "tag":
        conds = [f'contains(file.tags, {_q(_norm_tag(v))})' for v in (leaf.get("values") or []) if str(v).strip()]
        if not conds:
            return None
        expr = " OR ".join(conds) if len(conds) > 1 else conds[0]
        return ("!(" + expr + ")") if exclude else expr

    if ltype == "keyword":
        value = str(leaf.get("value") or "").strip()
        if not value:
            return None
        field = leaf.get("field") or "any"
        lit = _q(value)
        conds = []
        if field in ("title", "any"):
            conds.append(f"contains(file.title, {lit})")
        if field in ("content", "any"):
            conds.append(f"contains(file.content, {lit})")
        if not conds:
            return None
        expr = " OR ".join(conds) if len(conds) > 1 else conds[0]
        return ("!(" + expr + ")") if exclude else expr

    if ltype == "filename":
        value = str(leaf.get("value") or "").strip()
        if not value:
            return None
        op = leaf.get("op") or "contains"
        lit = _q(value)
        expr = {"contains": f"contains(file.name, {lit})",
                "notcontains": f"!(contains(file.name, {lit}))",
                "equals": f'file.name = {lit}'}.get(op)
        return expr

    if ltype == "field":
        name = str(leaf.get("name") or "").strip()
        if not name:
            return None
        ref = name if _IDENT.fullmatch(name) else f'row[{_q(name)}]'
        op = leaf.get("op") or "contains"
        value = str(leaf.get("value") or "").strip()
        if op == "exists":
            return f"{ref} != null"
        lit = _q(value)
        expr = {"contains": f"contains({ref}, {lit})",
                "equals": f"{ref} = {lit}"}.get(op)
        return expr

    if ltype == "folder":
        values = [str(v).strip("/") for v in (leaf.get("values") or []) if str(v).strip()]
        if not values:
            return None
        conds = [f'startswith(file.folder, {_q(v)})' for v in values]
        expr = " OR ".join(conds) if len(conds) > 1 else conds[0]
        return ("!(" + expr + ")") if exclude else expr

    if ltype == "status":
        value = str(leaf.get("value") or "").strip()
        if not value:
            return None
        expr = f'econtains(status, {_q(value)})'
        return ("!(" + expr + ")") if exclude else expr

    if ltype == "time":
        field = leaf.get("field") or "mtime"
        rng = leaf.get("range") or "any"
        if rng == "any":
            return None
        dfield = "file.ctime" if field == "ctime" else "file.mtime"
        if rng == "custom":
            conds = []
            if leaf.get("start"):
                conds.append(f"{dfield} >= date({str(leaf['start'])})")
            if leaf.get("end"):
                conds.append(f"{dfield} <= date({str(leaf['end'])}+1d)")
            return " AND ".join(conds) if conds else None
        offsets = {"today": 0, "week": 6, "d30": 29, "d90": 89}
        return f"{dfield} >= {_dql_date(offsets.get(rng, 0))}"

    return None


def _node_dql(node: dict | None) -> str | None:
    if not node:
        return None
    op = str(node.get("op") or "").upper()
    if op in ("AND", "OR", "NOT"):
        parts = [c for c in (_node_dql(ch) for ch in (node.get("children") or [])) if c]
        if not parts:
            return None
        if len(parts) == 1:
            joined = parts[0]
        else:
            joiner = f" {op} " if op != "NOT" else " AND "
            joined = ("(" + joiner.join(parts) + ")") if len(parts) > 1 else parts[0]
        if op == "NOT":
            return ("!(" + joined + ")") if not joined.startswith("(") else ("!" + joined)
        return joined
    return _leaf_dql(node)


def generate_dql(tree: dict | None, view: str = "TABLE",
                 sort_field: str = "mtime", sort_dir: str = "DESC",
                 limit: int | None = None) -> str:
    """条件树 → 完整 DQL 查询块（不含 ```dataview 包裹）。"""
    where = _node_dql(tree)
    lines = []
    if view.upper() == "TABLE":
        lines.append('TABLE WITHOUT ID file.link AS "笔记", '
                     'file.mtime AS "修改时间", status AS "状态", tags AS "标签"')
    else:
        lines.append("LIST")
    if where:
        lines.append(f"WHERE {where}")
    sf = "file.ctime" if sort_field == "ctime" else "file.mtime"
    sd = "ASC" if str(sort_dir).upper() == "ASC" else "DESC"
    lines.append(f"SORT {sf} {sd}")
    if limit:
        lines.append(f"LIMIT {int(limit)}")
    return "\n".join(lines)


def build_query_note(name: str, description: str, condition_summary: str,
                     dql: str) -> str:
    """组装 Dataview 查询笔记 Markdown（标题/说明/条件摘要/代码块/结果区）。"""
    import datetime

    def q(v):
        return "'" + str(v).replace("'", "''") + "'"

    frontmatter = "\n".join([
        "---",
        f"title: {q(name)}",
        f"created: {q(datetime.date.today().isoformat())}",
        "type: 'query'",
        "status: 'organized'",
        "---", "",
    ])
    body = [
        f"# {name}",
        "",
        f"> [!info] 查询说明",
        f"> {description or 'Dataview 可视化查询'}",
        "",
        "## 查询条件",
        "",
        condition_summary or "（未记录）",
        "",
        "## 查询结果",
        "",
        "```dataview",
        dql,
        "```",
        "",
    ]
    return frontmatter + "\n".join(body) + "\n"
