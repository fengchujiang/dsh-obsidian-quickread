# -*- coding: utf-8 -*-
"""一次性验证脚本：敏感值加密格式 + 解密回读（不打印任何凭证值）。"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "python-backend"))

from app.core.config import get_settings  # noqa: E402
from app.database.db import Database  # noqa: E402
from app.services import settings_store  # noqa: E402

db = Database(get_settings().db_path)
try:
    row = db.query_one("SELECT value, sensitive FROM app_settings WHERE key='ai.api_key'")
    v = row["value"] if row else ""
    print("api_key encrypted prefix:", v.startswith("dpapi:"))
    print("sensitive flag:", row["sensitive"] if row else None)
    stored = settings_store.load_all(db)
    key = stored.get("ai.api_key") or ""
    print("decrypt roundtrip ok:", bool(key) and len(key) > 10 and not key.startswith("dpapi:"))
    print("sessdata decrypt ok:", bool(stored.get("links.sessdata")))
    print("douyin cookie decrypt ok:", bool(stored.get("links.douyin_cookie")))
    print("xhs cookie decrypt ok:", bool(stored.get("links.xhs_cookie")))
    print("vault_path:", stored.get("obsidian.vault_path"))
    print("vault_name:", stored.get("obsidian.vault_name"))
finally:
    db.close()
