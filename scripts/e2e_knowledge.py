# -*- coding: utf-8 -*-
"""Phase 5 真机 E2E：txt / url / docx / pdf 四类输入 → AI 整理 → 写入 Obsidian。

经 GUI 代理（127.0.0.1:57074/pkw）——宿主自动附 Token，无需凭证。
输出：每例的 title / note_path / 标签 / 摘要首行；最后经 CLI 桥回读 1 条验证。
"""
import json
import sys
import time

import httpx

if sys.stdout and sys.stdout.encoding and sys.stdout.encoding.lower() != "utf-8":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

BASE = "http://127.0.0.1:57074/pkw/api/v1/knowledge"
BRIDGE = "http://127.0.0.1:8795/exec"
DOCX = r"C:\Users\Andy\Documents\deepseek-harness\default-workspace\personal-knowledge-workspace\python-backend\data\tmp\pkw_e2e_test.docx"
PDF = r"C:\Users\Andy\Documents\deepseek-harness\default-workspace\personal-knowledge-workspace\python-backend\data\tmp\pkw_e2e_test.pdf"

results = []


def run_case(name, create_fn):
    print(f"\n=== [{name}] ===")
    t0 = time.time()
    task = create_fn()
    print(f"  task {task['id']} created ({time.time()-t0:.1f}s)")
    t1 = time.time()
    r = httpx.post(f"{BASE}/tasks/{task['id']}/organize", timeout=300)
    assert r.status_code == 200, f"organize {r.status_code}: {r.text[:200]}"
    task = r.json()["data"]
    assert task["status"] == "preview", task["status"]
    tags = json.loads(task["tags"])
    print(f"  organized in {time.time()-t1:.1f}s | title: {task['title']}")
    print(f"  tags: {tags}")
    r = httpx.post(f"{BASE}/tasks/{task['id']}/write",
                   json={"folder": "", "title": ""}, timeout=120)
    assert r.status_code == 200, f"write {r.status_code}: {r.text[:200]}"
    data = r.json()["data"]
    print(f"  written: {data['note_path']}")
    results.append((name, data["note_path"], task["title"], tags))
    return task


# 1) txt
txt_content = (
    "时间块管理法深度解析。时间块（Time Blocking）是把日历拆成一块块专属时段，每块只安排一类工作。"
    "与待办清单相比，时间块把优先级决策前置：先决定何时做，再执行，避免清单式拖延。"
    "实践要点：给深度工作预留上午的完整两小时块；每块之间留 15 分钟缓冲；"
    "每周日花 30 分钟做下周的时间块规划；保护时间块如同保护会议，不接受临时插入。"
    "常见坑：把一天塞满不留缓冲、时间块粒度太细（低于 30 分钟）、忽略精力曲线把深度工作放在低能量时段。"
)
run_case("txt", lambda: httpx.post(f"{BASE}/tasks/text",
                                   json={"content": txt_content}, timeout=60).json()["data"])

# 2) url
run_case("url", lambda: httpx.post(f"{BASE}/tasks/url",
                                    json={"url": "https://en.wikipedia.org/wiki/Pomodoro_Technique"},
                                    timeout=120).json()["data"])

# 3) docx
def upload_docx():
    with open(DOCX, "rb") as f:
        r = httpx.post(f"{BASE}/tasks/file",
                       files={"file": ("pkw_e2e_test.docx", f,
                                       "application/vnd.openxmlformats-officedocument.wordprocessingml.document")},
                       timeout=120)
    assert r.status_code == 200, r.text[:200]
    return r.json()["data"]

run_case("docx", upload_docx)

# 4) pdf
def upload_pdf():
    with open(PDF, "rb") as f:
        r = httpx.post(f"{BASE}/tasks/file",
                       files={"file": ("pkw_e2e_test.pdf", f, "application/pdf")},
                       timeout=120)
    assert r.status_code == 200, r.text[:200]
    return r.json()["data"]

run_case("pdf", upload_pdf)

print("\n=== 回读验证（CLI 桥 read 第一条 txt 笔记前 300 字）===")
path = results[0][1]
r = httpx.post(BRIDGE, json={"args": ["read", f"path={path}"]}, timeout=60).json()
body = r.get("stdout", "")
print(body[:300])
assert "type: 'knowledge'" in body and "status: 'organized'" in body, "frontmatter 校验失败"
assert "时间块" in body or "时间" in body, "正文内容校验失败"

print("\n=== E2E SUMMARY ===")
for name, note_path, title, tags in results:
    print(f"  [{name}] {title} -> {note_path}")
print("ALL 4 CASES PASS")
