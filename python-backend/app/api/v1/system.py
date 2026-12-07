"""系统端点：/api/health（免鉴权）+ /api/v1/system/status（鉴权）。"""
from __future__ import annotations

import platform
import sys
import time

from fastapi import APIRouter, Request

from ...core.errors import envelope_ok

started_monotonic = time.monotonic()

health_router = APIRouter(prefix="/api", tags=["system"])


@health_router.get("/health")
def health() -> dict:
    """健康检查：免鉴权、无敏感信息，供宿主半边轮询。"""
    return envelope_ok({"status": "ok", "version": "0.1.0"})


v1_router = APIRouter(prefix="/api/v1", tags=["system"], dependencies=[])


@v1_router.get("/system/status")
def system_status(request: Request) -> dict:
    runtime = request.app.state.runtime
    db = request.app.state.db
    from ...database.migrations import EXPECTED_TABLES

    existing = set(db.table_names())
    return envelope_ok({
        "version": "0.1.0",
        "port": runtime.port,
        "started_at": runtime.started_at,
        "uptime_s": round(time.monotonic() - started_monotonic, 1),
        "python": sys.version.split()[0],
        "platform": platform.platform(),
        "data_dir": str(request.app.state.settings.data_dir),
        "db": {
            "user_version": db.user_version(),
            "tables_present": [name for name in EXPECTED_TABLES if name in existing],
            "tables_missing": [name for name in EXPECTED_TABLES if name not in existing],
        },
    })
