# -*- coding: utf-8 -*-
"""一次性导入：旧「链接收藏夹」config.json → 新项目 SQLite app_settings。

- 只读旧项目（绝不修改）；敏感值（API Key/Cookie/UA）经 DPAPI 加密落库。
- 同时复制 xhs/douyin storage_state 与 button_block.txt 到后端 data 目录。
- 输出只含键名与 set/跳过状态，绝不打印任何凭证值。

用法（python-backend 目录）：
    .venv\\Scripts\\python.exe ..\\scripts\\import_legacy_config.py
"""
from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1] / "python-backend"
sys.path.insert(0, str(BACKEND))

OLD_ROOT = Path(r"C:\Users\Andy\Documents\link_to_obsidian")

# 旧键名 → 新设置键名
MAP = {
    "api_key": "ai.api_key",
    "model": "ai.model",
    "sessdata": "links.sessdata",
    "douyin_cookie": "links.douyin_cookie",
    "douyin_ua": "links.douyin_ua",
    "xiaohongshu_cookie": "links.xhs_cookie",
    "xiaohongshu_ua": "links.xhs_ua",
    "youtube_proxy": "links.youtube_proxy",
    "vault_name": "obsidian.vault_name",
    "vault_path": "obsidian.vault_path",
    "raw_quotes": "obsidian.raw_quotes",
    "whisper_model": "links.whisper_model",
    "ocr_enable": "links.ocr_enable",
    "max_images": "links.max_images",
}

BOOL_KEYS = {"raw_quotes", "ocr_enable"}

# 顺带复制的运行时文件（旧项目 → 后端 data 目录）
COPY_FILES = [
    "xhs_storage_state.json",
    "douyin_storage_state.json",
    "button_block.txt",
]


def main() -> int:
    from app.core.config import get_settings
    from app.database.db import Database
    from app.database.migrations import run_migrations
    from app.services import settings_store

    old_cfg_path = OLD_ROOT / "config.json"
    if not old_cfg_path.exists():
        print(f"[import] 旧配置不存在：{old_cfg_path}")
        return 1
    cfg = json.loads(old_cfg_path.read_text(encoding="utf-8"))

    values: dict = {}
    for old_key, new_key in MAP.items():
        raw = cfg.get(old_key)
        if old_key in BOOL_KEYS:
            if isinstance(raw, bool):
                values[new_key] = raw
            continue
        if raw is None:
            continue
        text = str(raw).strip()
        if text:
            values[new_key] = text

    settings = get_settings()
    settings.data_dir.mkdir(parents=True, exist_ok=True)
    db = Database(settings.db_path)
    try:
        run_migrations(db)
        saved, errors = settings_store.save_many(db, values)
        print(f"[import] 已导入 {len(saved)} 项：")
        for key in sorted(saved):
            mark = "（敏感，已加密）" if "api_key" in key or "cookie" in key or "_ua" in key else ""
            print(f"  - {key}{mark}")
        for err in errors:
            print(f"  ! 跳过：{err}")

        for name in COPY_FILES:
            src = OLD_ROOT / name
            dst = settings.data_dir / name
            if src.exists():
                shutil.copyfile(src, dst)
                print(f"[import] 已复制 {name} → data/")
            else:
                print(f"[import] （旧项目无 {name}，跳过）")
        print("[import] 完成。")
        return 0
    finally:
        db.close()


if __name__ == "__main__":
    raise SystemExit(main())
