"""番茄时钟 API：状态/开始/暂停/继续/跳过/重置/配置/统计/历史。"""
from __future__ import annotations

from fastapi import APIRouter, Request
from pydantic import BaseModel, Field

from ...core.errors import envelope_ok
from ...services.pomodoro import timer

router = APIRouter(prefix="/api/v1/pomodoro", tags=["pomodoro"])


class StartBody(BaseModel):
    mode: str | None = Field(default=None, pattern="^(focus|short|long)$")


class ConfigBody(BaseModel):
    focus: int | None = Field(default=None, ge=1, le=180)
    short: int | None = Field(default=None, ge=1, le=180)
    long: int | None = Field(default=None, ge=1, le=180)
    long_interval: int | None = Field(default=None, ge=2, le=12)
    notify: bool | None = None
    sound: bool | None = None


def _db(request: Request):
    return request.app.state.db


@router.get("/state")
def get_state(request: Request):
    return envelope_ok(timer.state(_db(request)))


@router.post("/start")
def start(request: Request, body: StartBody | None = None):
    return envelope_ok(timer.start(_db(request), body.mode if body else None))


@router.post("/pause")
def pause(request: Request):
    return envelope_ok(timer.pause(_db(request)))


@router.post("/resume")
def resume(request: Request):
    return envelope_ok(timer.resume(_db(request)))


@router.post("/skip")
def skip(request: Request):
    return envelope_ok(timer.skip(_db(request)))


@router.post("/reset")
def reset(request: Request):
    return envelope_ok(timer.reset(_db(request)))


@router.get("/config")
def get_config(request: Request):
    return envelope_ok(timer._cfg(_db(request)))


@router.put("/config")
def put_config(request: Request, body: ConfigBody):
    from ...services import settings_store

    updates: dict = {}
    for key, value in body.model_dump().items():
        if value is None:
            continue
        updates[f"pomodoro.{key}"] = value
    saved, errors = settings_store.save_many(_db(request), updates)
    return envelope_ok({"saved": sorted(saved), "errors": errors, "config": timer._cfg(_db(request))})


@router.get("/stats")
def get_stats(request: Request, period: str = "day"):
    return envelope_ok(timer.stats(_db(request), period if period in ("day", "week", "month") else "day"))


@router.get("/history")
def get_history(request: Request, limit: int = 50):
    return envelope_ok({"sessions": timer.history(_db(request), max(1, min(limit, 200)))})
