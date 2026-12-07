# -*- coding: utf-8 -*-
"""Phase 6 最终验证：pytest / 后端路由 / 查询笔记内容 / 模板库。"""
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "python-backend"
lines = []

# 1) pytest
r = subprocess.run([str(BACKEND / ".venv" / "Scripts" / "python.exe"), "-m", "pytest", "-q"],
                   capture_output=True, cwd=str(BACKEND), timeout=180)
tail = r.stdout.decode("utf-8", "replace").strip().splitlines()[-1]
lines.append("[pytest] " + tail)

# 2) 查询笔记回读（经 CLI 桥）
import urllib.request

def post(url, payload):
    data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json"}, method="POST")
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.loads(resp.read().decode("utf-8"))

r = post("http://127.0.0.1:8795/exec", {"args": ["read", "path=05_Dashboards/AI领域收件箱查询.md"]})
body = r.get("stdout", "")
lines.append(f"[query note] len={len(body)} dql_block={'```dataview' in body} "
             f"tag_cond={'contains(file.tags' in body} status_cond={'econtains(status' in body}")

# 3) 模板库
import urllib.request as _u
with _u.urlopen("http://127.0.0.1:57074/pkw/api/v1/dataview/templates", timeout=10) as resp:
    d = json.loads(resp.read().decode("utf-8"))
lines.append(f"[templates] count={len(d['data']['templates'])} "
             f"names={[t['name'] for t in d['data']['templates']]}")

report = "\n".join(lines)
print(report)
