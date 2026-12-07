"""API 鉴权依赖：Bearer Token 校验（常量时间比较）。"""
from __future__ import annotations

from fastapi import Request

from ..core.errors import PKWError
from ..core.security import verify_token


def require_token(request: Request) -> None:
    runtime = getattr(request.app.state, "runtime", None)
    if runtime is None:
        raise PKWError("PKW-1006", "后端尚未完成初始化", http_status=503)
    auth = request.headers.get("authorization", "")
    provided = auth[7:].strip() if auth.startswith("Bearer ") else None
    if not verify_token(provided, runtime):
        raise PKWError("PKW-1001", "未授权：Token 缺失或无效", http_status=401)
