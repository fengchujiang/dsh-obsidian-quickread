"""天气 API：当前天气 + 逐日预报（Open-Meteo，免 Key）。

城市来源优先级：weather.city > weather.location > 默认「北京」。
"""
from __future__ import annotations

from fastapi import APIRouter, Request
from pydantic import BaseModel, Field

from ...core.errors import PKWError, envelope_ok
from ...services import settings_store
from ...services.weather import service as weather_service

router = APIRouter(prefix="/api/v1/weather", tags=["weather"])


class LocateBody(BaseModel):
    city: str = Field(min_length=1, max_length=80)


def _cfg(request: Request) -> dict:
    values = settings_store.load_all(request.app.state.db)
    city = (values.get("weather.city") or values.get("weather.location") or "").strip()
    return {
        "city": city or "北京",
        "unit": (values.get("weather.unit") or "c").lower(),
        "enabled": bool(values.get("weather.enabled", True)),
        "cache_minutes": int(values.get("weather.cache_minutes") or 30),
        # 6 天 = 今天 + 未来 5 天（首页天气条显示「今天」+ 5 个后续日）
        "days": 6,
    }


@router.get("/now")
def now(request: Request, force: bool = False):
    cfg = _cfg(request)
    if not cfg["enabled"]:
        raise PKWError("PKW-1006", "天气功能已在设置中关闭", http_status=400)
    try:
        data = weather_service.service().fetch(
            cfg["city"], unit=cfg["unit"], days=cfg["days"],
            cache_minutes=cfg["cache_minutes"], force=force)
    except weather_service.WeatherError as exc:
        raise PKWError("PKW-1006", str(exc), http_status=502)
    return envelope_ok(data)


@router.get("/forecast")
def forecast(request: Request, days: int = 5, force: bool = False):
    cfg = _cfg(request)
    if not cfg["enabled"]:
        raise PKWError("PKW-1006", "天气功能已在设置中关闭", http_status=400)
    try:
        data = weather_service.service().fetch(
            cfg["city"], unit=cfg["unit"], days=max(1, min(days, 7)),
            cache_minutes=cfg["cache_minutes"], force=force)
    except weather_service.WeatherError as exc:
        raise PKWError("PKW-1006", str(exc), http_status=502)
    return envelope_ok({"city": data["city"], "unit": data["unit"],
                        "unit_symbol": data["unit_symbol"],
                        "forecast": data["forecast"], "cached": data["cached"],
                        "stale": data.get("stale", False)})


@router.post("/refresh")
def refresh(request: Request):
    """强制刷新（忽略缓存）。"""
    weather_service.service().clear()
    return now(request, force=True)


@router.post("/locate")
def locate(request: Request, body: LocateBody):
    """校验城市名并返回地理编码结果（设置页「测试城市」用）。"""
    try:
        geo = weather_service.service().geocode(body.city)
    except weather_service.WeatherError as exc:
        raise PKWError("PKW-1004", str(exc), http_status=400)
    return envelope_ok(geo)


@router.get("/search")
def search(q: str = ""):
    """城市模糊查找（首页手动输入城市时的联想候选，返回 0..N 条）。"""
    items = weather_service.service().search(q)
    return envelope_ok({"keyword": q, "matches": items})
