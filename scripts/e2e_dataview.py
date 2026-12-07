# -*- coding: utf-8 -*-
"""E2E：字段条件 + 时间条件 → 生成查询笔记（默认时间戳名）→ 回读验证。"""
import json
import sys

import httpx

if sys.stdout and sys.stdout.encoding and sys.stdout.encoding.lower() != "utf-8":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

BASE = "http://127.0.0.1:53075/pkw/api/v1/dataview"
BRIDGE = "http://127.0.0.1:8795/exec"

tree = {"op": "AND", "children": [
    {"type": "field", "name": "source", "op": "contains", "value": "wikipedia"},
    {"type": "time", "field": "mtime", "range": "d90"},
]}

payload = {
    "name": "",
    "description": "最近90天内 source 包含 wikipedia 的笔记",
    "tree": tree,
    "sort_field": "mtime",
    "sort_dir": "DESC",
    "condition_summary": "source 包含 wikipedia 且修改时间 最近90天",
}
r = httpx.post(f"{BASE}/note", json=payload, timeout=120)
print("create:", r.status_code)
data = r.json()
if not data.get("ok"):
    print("FAIL:", json.dumps(data.get("error"), ensure_ascii=False)[:300])
    raise SystemExit(1)
print("name:", data["data"]["name"])
print("path:", data["data"]["note_path"])
print("dql:", data["data"]["dql"].replace("\n", " | "))

rr = httpx.post(BRIDGE, json={"args": ["read", "path=" + data["data"]["note_path"]]}, timeout=30).json()
body = rr.get("stdout", "")
print("read len:", len(body))
assert "```dataview" in body and "contains(row" in body or "row[" in body or "source" in body
print("E2E PASS: 查询笔记已写入并回读验证")
