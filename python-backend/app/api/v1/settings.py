"""设置中心 API：GET 读取（敏感字段脱敏）+ PUT 批量保存。"""
from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Request
from pydantic import BaseModel, Field

from ...core.errors import PKWError, envelope_ok
from ...services import settings_store
from ...services.settings_spec import SETTINGS_SPEC, help_text as SETTINGS_SPEC_HELP

router = APIRouter(prefix="/api/v1/settings", tags=["settings"])


class SettingsUpdate(BaseModel):
    """批量保存：接受 {key: value}。"""

    values: dict[str, Any] = Field(default_factory=dict)


@router.get("")
def get_settings(request: Request) -> dict:
    db = request.app.state.db
    return envelope_ok({
        "values": settings_store.get_masked(db),
        "spec": {
            key: {
                "type": spec["type"],
                "category": spec["category"],
                "sensitive": bool(spec.get("sensitive")),
                "default": spec.get("default"),
                "options": spec.get("options"),
                # 帮助文案：前端渲染为字段旁的 ⓘ 图标（悬停显示获取教程）
                "help": SETTINGS_SPEC_HELP(key),
            }
            for key, spec in SETTINGS_SPEC.items()
            if not spec.get("internal")  # 内部状态键不进设置表单
        },
    })


@router.put("")
def put_settings(request: Request, payload: SettingsUpdate) -> dict:
    """批量保存：返回已保存键与逐项错误（部分成功也返回 200，便于前端提示）。"""
    db = request.app.state.db
    saved, errors = settings_store.save_many(db, payload.values)
    return envelope_ok({
        "saved": sorted(saved),
        "errors": errors,
        "masked": settings_store.get_masked(db),
    })


@router.delete("/{key}")
def delete_setting(request: Request, key: str) -> dict:
    db = request.app.state.db
    ok = settings_store.delete(db, key)
    if not ok:
        raise PKWError("PKW-1003", f"未知设置项：{key}", http_status=404)
    return envelope_ok({"deleted": key})


@router.post("/test/ai")
def test_ai(request: Request) -> dict:
    """AI 连接测试：一次极小对话验证 base_url / api_key / model。不回显任何凭证。"""
    import time as _t

    from ...services.ai import llm

    start = _t.time()
    try:
        reply = llm.chat([{"role": "user", "content": "回复两个字：正常"}],
                         max_tokens=20, temperature=0.1, timeout=30)
        return envelope_ok({
            "ok": True,
            "latency_ms": round((_t.time() - start) * 1000),
            "reply": str(reply)[:50],
        })
    except llm.LLMError as e:
        return envelope_ok({"ok": False, "error": str(e)[:250]})
    except Exception as e:
        return envelope_ok({"ok": False, "error": f"连接失败：{str(e)[:200]}"})
