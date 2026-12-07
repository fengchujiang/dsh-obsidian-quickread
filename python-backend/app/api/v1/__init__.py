"""API v1 路由聚合（system / settings / links / knowledge / dataview / pomodoro / weather）。"""
from fastapi import APIRouter

from .dataview import router as dataview_router
from .knowledge import router as knowledge_router
from .links import router as links_router
from .pomodoro import router as pomodoro_router
from .settings import router as settings_router
from .system import v1_router
from .weather import router as weather_router

api_router = APIRouter()
api_router.include_router(v1_router)
api_router.include_router(settings_router)
api_router.include_router(links_router)
api_router.include_router(knowledge_router)
api_router.include_router(dataview_router)
api_router.include_router(pomodoro_router)
api_router.include_router(weather_router)
api_router.include_router(knowledge_router)
