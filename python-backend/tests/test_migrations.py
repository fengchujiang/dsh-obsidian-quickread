"""迁移器测试：表创建、user_version、幂等。"""
from __future__ import annotations

from pathlib import Path

from app.database.db import Database
from app.database.migrations import EXPECTED_TABLES, run_migrations

CURRENT_VERSION = 5


def test_migrations_create_expected_tables(tmp_path: Path):
    db = Database(tmp_path / "t.db")
    try:
        assert db.user_version() == 0
        version = run_migrations(db)
        assert version == CURRENT_VERSION
        assert db.table_names() == EXPECTED_TABLES
    finally:
        db.close()


def test_migrations_idempotent(tmp_path: Path):
    db = Database(tmp_path / "t.db")
    try:
        run_migrations(db)
        # 第二次运行不得重复执行、不得抛错
        assert run_migrations(db) == CURRENT_VERSION
        assert db.table_names() == EXPECTED_TABLES
    finally:
        db.close()


def test_migration_preserves_data(tmp_path: Path):
    """迁移不允许清空已有数据（重启不覆盖）。"""
    db = Database(tmp_path / "t.db")
    try:
        run_migrations(db)
        db.execute(
            "INSERT INTO app_settings(key, value, sensitive, updated_at) VALUES ('theme','light',0,'2026-01-01T00:00:00Z')"
        )
        run_migrations(db)
        row = db.query_one("SELECT value FROM app_settings WHERE key='theme'")
        assert row is not None and row["value"] == "light"
    finally:
        db.close()
