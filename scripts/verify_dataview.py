# -*- coding: utf-8 -*-
"""一次性：创建 DQL 测试笔记 + 等待渲染 + 读回验证（Dataview 渲染为异步）。"""
import sys
import time

sys.path.insert(0, r"C:\Users\Andy\Documents\deepseek-harness\default-workspace\personal-knowledge-workspace\python-backend")

from app.services.obsidian import obsidian_cli as obs  # noqa: E402

obs.RAW_QUOTES["on"] = True

NOTE = """## 测试查询

```dataview
TABLE file.mtime AS "修改时间"
FROM "00_Inbox"
SORT file.mtime DESC
LIMIT 5
```
"""

path = "05_Dashboards/Dataview测试.md"
try:
    obs.create_note(path, NOTE)
    print("created:", path)
except Exception as e:
    print("create:", str(e)[:120], "（已存在则继续）")

# Dataview 渲染是异步的：等几秒再 open + read
time.sleep(6)
obs.open_note(path, )
time.sleep(4)
out = obs.read_note(path)
print("--- read back (first 600 chars) ---")
print(out[:600])
