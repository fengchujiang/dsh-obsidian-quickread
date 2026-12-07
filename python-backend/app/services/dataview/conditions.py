# -*- coding: utf-8 -*-
"""条件树求值引擎：对索引笔记执行 标签/关键词/文件夹/状态/时间 条件 + AND/OR/NOT 分组。

条件树 JSON 约定（前端构建器产出）：
    {"op":"AND"|"OR"|"NOT", "children":[节点...]}
    叶子节点：
      {"type":"tag","values":["AI"],"mode":"include"|"exclude"}     # 标签（含 # 前缀）
      {"type":"keyword","field":"title|content|any","value":"x","mode":"include"|"exclude"}
      {"type":"folder","values":["00_Inbox"],"mode":"include"|"exclude"}
      {"type":"status","value":"未读","mode":"include"|"exclude"}
      {"type":"time","field":"ctime|mtime","range":"today|week|month|quarter|year|custom",
       "start":"YYYY-MM-DD","end":"YYYY-MM-DD"}
"""
from __future__ import annotations

import datetime as dt
import re

_TIME_RANGES = ("today", "week", "month", "quarter", "year", "custom", "any")


def _norm_tag(t: str) -> str:
    t = str(t).strip()
    return "#" + t.lstrip("#") if t else ""


def _leaf_match(note: dict, leaf: dict) -> bool:
    ltype = leaf.get("type")
    mode = leaf.get("mode") or "include"
    exclude = mode == "exclude"

    if ltype == "tag":
        want = {_norm_tag(v) for v in (leaf.get("values") or []) if str(v).strip()}
        have = set(note.get("tags") or [])
        # 层级语义：查「#领域」匹配「#领域/AI」等子标签（对齐 Dataview FROM #tag 行为）
        hit = any(w == h or h.startswith(w + "/") for w in want for h in have)
        return (not hit) if exclude else hit

    if ltype == "keyword":
        value = str(leaf.get("value") or "").strip()
        if not value:
            return not exclude
        field = leaf.get("field") or "any"
        haystacks = []
        if field in ("title", "any"):
            haystacks.append(note.get("title") or "")
        if field in ("content", "any"):
            haystacks.append(note.get("content") or "")
        if field in ("filename", "any"):
            haystacks.append((note.get("path") or "").rsplit("/", 1)[-1])
        hay = "\n".join(haystacks)
        hit = bool(re.search(re.escape(value), hay, re.IGNORECASE))
        return (not hit) if exclude else hit

    if ltype == "filename":
        value = str(leaf.get("value") or "").strip()
        name = (note.get("path") or "").rsplit("/", 1)[-1]
        if not name:
            name = (note.get("title") or "")
        fname = name[:-3] if name.endswith(".md") else name
        op = leaf.get("op") or "contains"
        if op == "equals":
            hit = fname == value
        elif op == "notcontains":
            hit = value.lower() not in fname.lower()
        else:  # contains
            hit = value.lower() in fname.lower()
        return hit  # 语义已含否定，不再翻转

    if ltype == "field":
        """自定义 frontmatter 字段条件：{name, op: contains|equals|exists, value}。"""
        name = str(leaf.get("name") or "").strip()
        if not name:
            return not exclude
        fm = note.get("fm") or {}
        raw = fm.get(name)
        exists = raw is not None and raw != "" and raw != []
        op = leaf.get("op") or "contains"
        if op == "exists":
            hit = exists
        else:
            value = str(leaf.get("value") or "").strip()
            if isinstance(raw, list):
                hit = any(value.lower() == str(x).strip().lower() for x in raw) if op == "equals" \
                    else any(value.lower() in str(x).lower() for x in raw)
            else:
                text = str(raw or "")
                hit = text.strip().lower() == value.lower() if op == "equals" \
                    else value.lower() in text.lower()
        return (not hit) if exclude else hit

    if ltype == "folder":
        values = [str(v).strip("/") for v in (leaf.get("values") or []) if str(v).strip()]
        folder = note.get("folder") or ""
        hit = any(folder == v or folder.startswith(v + "/") for v in values)
        return (not hit) if exclude else hit

    if ltype == "status":
        value = str(leaf.get("value") or "").strip()
        status = (note.get("status") or "").strip()
        hit = status == value and bool(status)
        return (not hit) if exclude else hit

    if ltype == "time":
        field = leaf.get("field") or "mtime"
        rng = leaf.get("range") or "any"
        raw = note.get(field) or ""
        try:
            when = dt.datetime.fromisoformat(raw)
        except (ValueError, TypeError):
            return False if rng != "any" else not exclude
        today = dt.date.today()
        if rng == "any":
            hit = True
        elif rng == "today":
            hit = when.date() == today
        elif rng == "week":
            hit = (today - when.date()).days <= 6 and when.date() <= today
        elif rng == "d30":
            hit = (today - when.date()).days <= 29 and when.date() <= today
        elif rng == "d90":
            hit = (today - when.date()).days <= 89 and when.date() <= today
        elif rng == "custom":
            start = dt.date.fromisoformat(leaf["start"]) if leaf.get("start") else dt.date.min
            end = dt.date.fromisoformat(leaf["end"]) if leaf.get("end") else dt.date.max
            hit = start <= when.date() <= end
        else:
            hit = False
        return hit

    return False


def evaluate(node: dict | None, note: dict) -> bool:
    """递归求值条件树。空树 = 全部匹配。"""
    if not node:
        return True
    op = str(node.get("op") or "").upper()
    if op in ("AND", "OR", "NOT"):
        children = list(node.get("children") or [])
        if op == "AND":
            return all(evaluate(c, note) for c in children)
        if op == "OR":
            return any(evaluate(c, note) for c in children)
        if op == "NOT":
            return not any(evaluate(c, note) for c in children)
        return True
    return _leaf_match(note, node)


def collect_meta(notes: list[dict]) -> dict:
    """聚合元数据：标签词表 / 文件夹 / 状态值 / 类型值 / frontmatter 字段键（供构建器下拉）。"""
    tags: dict[str, int] = {}
    folders: dict[str, int] = {}
    statuses: dict[str, int] = {}
    types: dict[str, int] = {}
    fields: dict[str, int] = {}
    # reserved = 已有专用条件类型覆盖的键（标签/状态/类型/标题/作者不再作为"自定义字段"重复出现）
    reserved = {"tags", "tag", "status", "type", "title", "author"}
    for n in notes:
        for t in n.get("tags") or []:
            tags[t] = tags.get(t, 0) + 1
        f = n.get("folder") or "(根目录)"
        folders[f] = folders.get(f, 0) + 1
        s = (n.get("status") or "").strip()
        if s:
            statuses[s] = statuses.get(s, 0) + 1
        tp = (n.get("type") or "").strip()
        if tp:
            types[tp] = types.get(tp, 0) + 1
        for key in (n.get("fm") or {}):
            if key.lower() not in reserved and key not in ("title",):
                fields[key] = fields.get(key, 0) + 1
    return {
        "tags": sorted(tags.keys(), key=lambda t: -tags[t]),
        "tag_counts": tags,
        "folders": sorted(folders),
        "folder_counts": folders,
        "statuses": sorted(statuses.keys(), key=lambda s: -statuses[s]),
        "types": sorted(types.keys(), key=lambda t: -types[t]),
        "fields": sorted(fields.keys(), key=lambda k: -fields[k]),
        "total": len(notes),
    }
