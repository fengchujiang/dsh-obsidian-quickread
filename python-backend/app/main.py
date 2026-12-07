"""FastAPI 应用工厂。

启动链路（lifespan）：
    建目录 → 初始化 SQLite + 迁移 → 写 runtime.json（Token）→ 就绪
关闭链路：
    删除 runtime.json（崩溃时残留，宿主以健康检查为准）→ 关闭数据库
"""
from __future__ import annotations

import logging
import os
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware

try:  # venv 缺系统证书链：urllib 全局走 certifi（旧项目系统 Python 自带）
    import certifi

    os.environ.setdefault("SSL_CERT_FILE", certifi.where())
except ImportError:
    pass

from .api.deps import require_token
from .api.v1.system import health_router
from .api.v1 import api_router as v1_router
from .core.config import get_settings
from .core.errors import install_error_handlers
from .core.logging import setup_logging
from .core.security import load_or_create_runtime, remove_runtime_file
from .database.db import Database
from .database.migrations import run_migrations
from .services import legacy_bridge
from .services.dataview.indexer import VaultIndex
from .services.link_collection.queue import LinkQueue


def create_app() -> FastAPI:
    settings = get_settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        logger = logging.getLogger("pkw.main")
        settings.data_dir.mkdir(parents=True, exist_ok=True)
        # TEMP 重定向到项目内：免疫会话/系统级 %TEMP% 写入限制
        # （Playwright 渲染 mkdtemp、pip 等依赖临时目录；CLI 桥与抖音服务为独立进程不受影响）
        tmp_dir = settings.data_dir / "tmp"
        tmp_dir.mkdir(parents=True, exist_ok=True)
        for key in ("TMP", "TEMP", "TMPDIR"):
            os.environ[key] = str(tmp_dir)
        db = Database(settings.db_path)
        try:
            version = run_migrations(db)
            app.state.db = db
            app.state.settings = settings
            app.state.runtime = load_or_create_runtime(settings)
            # 配置桥注入（旧模块经它读 SQLite 配置）+ 链接队列启动 + Vault 索引
            legacy_bridge.set_db(db)
            links = LinkQueue(db)
            app.state.links = links
            links.start()
            # 知识专题后台任务队列（持久化，重启可恢复）
            from .services.knowledge.jobs import KnowledgeJobQueue

            kjobs = KnowledgeJobQueue(db)
            app.state.kjobs = kjobs
            kjobs.start()
            vault_path = ""
            try:
                vault_path = (legacy_bridge.load_config().get("vault_path") or "").strip()
            except Exception:
                pass
            app.state.dv_index = VaultIndex(vault_path)
            # 辅助服务启动器需要的 scripts 目录（「手动启动」按钮用）
            app.state.scripts_dir = settings.data_dir.parent.parent / "scripts"
            logger.info("后端就绪 port=%s data=%s db_version=%s", settings.port, settings.data_dir, version)
            yield
        finally:
            try:
                app.state.links.stop()
            except Exception:
                pass
            try:
                app.state.kjobs.stop()
            except Exception:
                pass
            remove_runtime_file(settings)
            db.close()
            logger.info("后端已停止")

    app = FastAPI(title="Personal Knowledge Workspace Backend", version="0.1.0", lifespan=lifespan)
    install_error_handlers(app)

    # 同源反代架构下浏览器不直接访问后端；CORS 仅为本地调试直连时兜底。
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["http://127.0.0.1:59863", "http://localhost:59863"],
        allow_methods=["GET", "POST", "PUT", "DELETE", "PATCH"],
        allow_headers=["authorization", "content-type"],
    )

    # /api/health 免鉴权（宿主健康轮询 + 前端探活）；/api/v1/* 全部要求 Bearer Token。
    app.include_router(health_router)
    app.include_router(v1_router, dependencies=[Depends(require_token)])
    return app


app = create_app()
