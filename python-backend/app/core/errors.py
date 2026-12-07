"""统一错误码与响应包络。

包络格式（前后端契约，见 docs/architecture.md §4）：
    成功：{"ok": true, "data": ...}
    失败：{"ok": false, "error": {"code": "PKW-xxxx", "message": "...", "details"?}}

错误码分段：
    PKW-1000 内部错误（500，详情只进日志，不回传给前端）
    PKW-1001 未授权 / Token 缺失或无效（401）
    PKW-1003 资源不存在（404）
    PKW-1004 请求参数校验失败（422）
    PKW-1005 冲突 / 重复（409）
    PKW-1006 依赖不可用（503，如 Obsidian CLI 未就绪）
    PKW-1007 忙碌 / 操作进行中（409，如后端重启中）
"""
from __future__ import annotations

import logging
from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

logger = logging.getLogger("pkw.errors")


class PKWError(Exception):
    """业务错误：携带错误码与 HTTP 状态。"""

    def __init__(self, code: str, message: str, http_status: int = 400, details: Any = None) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.http_status = http_status
        self.details = details


def envelope_ok(data: Any) -> dict:
    return {"ok": True, "data": data}


def envelope_err(code: str, message: str, details: Any = None) -> dict:
    error: dict = {"code": code, "message": message}
    if details is not None:
        error["details"] = details
    return {"ok": False, "error": error}


def install_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(PKWError)
    async def handle_pkw_error(_: Request, exc: PKWError) -> JSONResponse:
        return JSONResponse(status_code=exc.http_status, content=envelope_err(exc.code, exc.message, exc.details))

    @app.exception_handler(StarletteHTTPException)
    async def handle_http_exception(_: Request, exc: StarletteHTTPException) -> JSONResponse:
        code = "PKW-1003" if exc.status_code == 404 else "PKW-1000"
        if exc.status_code == 401:
            code = "PKW-1001"
        return JSONResponse(status_code=exc.status_code, content=envelope_err(code, str(exc.detail)))

    @app.exception_handler(RequestValidationError)
    async def handle_validation_error(_: Request, exc: RequestValidationError) -> JSONResponse:
        return JSONResponse(
            status_code=422,
            content=envelope_err("PKW-1004", "请求参数校验失败", {"errors": exc.errors()}),
        )

    @app.exception_handler(Exception)
    async def handle_unexpected(_: Request, exc: Exception) -> JSONResponse:
        logger.exception("未处理异常：%s", exc)
        return JSONResponse(status_code=500, content=envelope_err("PKW-1000", "内部错误"))
