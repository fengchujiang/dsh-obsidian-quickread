"""SQLite 迁移器：PRAGMA user_version 递增，绝不重建/清空数据。

规则：
- 每个迁移是 (version, script) 有序列表；只执行 version > 当前 user_version 的；
- 迁移脚本用 IF NOT EXISTS 保证幂等；
- 迁移失败即抛出（启动失败），绝不带病运行。
"""
from __future__ import annotations

import logging

from .db import Database

logger = logging.getLogger("pkw.db")

MIGRATION_001_INITIAL = """
CREATE TABLE IF NOT EXISTS app_settings (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL,
    sensitive INTEGER NOT NULL DEFAULT 0,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS ai_providers (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL UNIQUE,
    base_url TEXT NOT NULL,
    api_key_enc TEXT,
    model TEXT NOT NULL,
    temperature REAL,
    max_tokens INTEGER,
    is_default INTEGER NOT NULL DEFAULT 0,
    module_overrides TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS link_tasks (
    id TEXT PRIMARY KEY,
    raw_input TEXT NOT NULL,
    url TEXT,
    url_norm TEXT UNIQUE,
    platform TEXT,
    state TEXT NOT NULL DEFAULT 'queued',
    stage TEXT,
    progress REAL NOT NULL DEFAULT 0,
    title TEXT,
    note_path TEXT,
    error TEXT,
    retry_count INTEGER NOT NULL DEFAULT 0,
    manual INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    finished_at TEXT
);
CREATE INDEX IF NOT EXISTS idx_link_tasks_state ON link_tasks(state);
CREATE INDEX IF NOT EXISTS idx_link_tasks_created ON link_tasks(created_at);

CREATE TABLE IF NOT EXISTS link_cache (
    url_norm TEXT PRIMARY KEY,
    payload TEXT NOT NULL,
    fetched_at TEXT NOT NULL,
    ttl INTEGER NOT NULL DEFAULT 86400
);

CREATE TABLE IF NOT EXISTS knowledge_tasks (
    id TEXT PRIMARY KEY,
    source_type TEXT NOT NULL,
    source_ref TEXT,
    raw_path TEXT,
    result_md TEXT,
    status TEXT NOT NULL DEFAULT 'draft',
    folder TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS query_templates (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL UNIQUE,
    condition_tree TEXT NOT NULL,
    dql TEXT NOT NULL,
    view TEXT NOT NULL DEFAULT 'TABLE',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS pomodoro_sessions (
    id TEXT PRIMARY KEY,
    mode TEXT NOT NULL,
    started_at TEXT NOT NULL,
    ended_at TEXT,
    planned_seconds INTEGER NOT NULL,
    actual_seconds INTEGER,
    interrupted INTEGER NOT NULL DEFAULT 0,
    linked_task TEXT
);
CREATE INDEX IF NOT EXISTS idx_pomodoro_started ON pomodoro_sessions(started_at);

CREATE TABLE IF NOT EXISTS task_logs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    task_type TEXT NOT NULL,
    task_id TEXT,
    level TEXT NOT NULL DEFAULT 'info',
    ts TEXT NOT NULL,
    message TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_task_logs_task ON task_logs(task_type, task_id);

CREATE TABLE IF NOT EXISTS weather_cache (
    location_key TEXT PRIMARY KEY,
    payload TEXT NOT NULL,
    fetched_at TEXT NOT NULL
);
"""

MIGRATION_002_LINK_TAGS = """
ALTER TABLE link_tasks ADD COLUMN tags TEXT;
"""

MIGRATION_003_KNOWLEDGE_FIELDS = """
ALTER TABLE knowledge_tasks ADD COLUMN raw_content TEXT;
ALTER TABLE knowledge_tasks ADD COLUMN title TEXT;
ALTER TABLE knowledge_tasks ADD COLUMN tags TEXT;
"""

MIGRATION_004_LINK_IMAGES_COUNT = """
ALTER TABLE link_tasks ADD COLUMN images_count INTEGER;
"""

# v5：知识归纳改版 —— 知识专题后台任务（持久化，跨重启恢复）
MIGRATION_005_KNOWLEDGE_JOBS = """
CREATE TABLE IF NOT EXISTS knowledge_jobs (
    id TEXT PRIMARY KEY,
    mode TEXT NOT NULL DEFAULT 'manual',
    raw_text TEXT,
    note_paths TEXT NOT NULL DEFAULT '[]',
    note_signature TEXT,
    status TEXT NOT NULL DEFAULT 'pending',
    stage TEXT,
    progress REAL NOT NULL DEFAULT 0,
    error TEXT,
    outputs TEXT,
    insight TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    started_at TEXT,
    finished_at TEXT,
    retry_of TEXT
);
CREATE INDEX IF NOT EXISTS idx_knowledge_jobs_status ON knowledge_jobs(status);
CREATE INDEX IF NOT EXISTS idx_knowledge_jobs_created ON knowledge_jobs(created_at);
CREATE INDEX IF NOT EXISTS idx_knowledge_jobs_sig ON knowledge_jobs(note_signature);
"""

EXPECTED_TABLES = sorted([
    "ai_providers",
    "app_settings",
    "knowledge_tasks",
    "knowledge_jobs",
    "link_cache",
    "link_tasks",
    "pomodoro_sessions",
    "query_templates",
    "task_logs",
    "weather_cache",
])

MIGRATIONS: list[tuple[int, str]] = [
    (1, MIGRATION_001_INITIAL),
    (2, MIGRATION_002_LINK_TAGS),
    (3, MIGRATION_003_KNOWLEDGE_FIELDS),
    (4, MIGRATION_004_LINK_IMAGES_COUNT),
    (5, MIGRATION_005_KNOWLEDGE_JOBS),
]


def run_migrations(db: Database) -> int:
    """执行待迁移并返回最终 user_version。"""
    current = db.user_version()
    for version, script in MIGRATIONS:
        if version <= current:
            continue
        logger.info("执行迁移 %s", version)
        db.executescript(script)
        db.set_user_version(version)
        current = version
    return current
