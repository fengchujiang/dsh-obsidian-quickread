"""链接收藏 API：提交 / 队列 / 重试 / 删除 / 清理 / 状态 / SSE。"""
from __future__ import annotations

import asyncio
import json

from fastapi import APIRouter, Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from ...core.errors import PKWError, envelope_ok

router = APIRouter(prefix="/api/v1/links", tags=["links"])


def _queue(request: Request):
    q = getattr(request.app.state, "links", None)
    if q is None:
        raise PKWError("PKW-1006", "链接队列服务尚未初始化", http_status=503)
    return q


class SubmitBody(BaseModel):
    raw_text: str = ""


class ClearBody(BaseModel):
    scope: str = Field(default="finished", pattern="^(finished|manual|all)$")


class ReprocessBody(BaseModel):
    ids: list[str] = Field(default_factory=list)


class OpenBody(BaseModel):
    path: str = ""


@router.post("/submit")
def submit(body: SubmitBody, request: Request):
    q = _queue(request)
    added, skipped = q.submit_text(body.raw_text or "")
    return envelope_ok({"added": added, "skipped": skipped})


@router.get("/tasks")
def list_tasks(request: Request, state: str = "", limit: int = 100):
    q = _queue(request)
    return envelope_ok({"tasks": q.list_tasks(state or None, max(1, min(limit, 500)))})


@router.get("/tasks/{task_id}")
def task_detail(task_id: str, request: Request):
    q = _queue(request)
    task = q.get_task(task_id)
    if task is None:
        raise PKWError("PKW-1003", f"任务不存在：{task_id}", http_status=404)
    return envelope_ok(task)


@router.post("/tasks/{task_id}/retry")
def retry_task(task_id: str, request: Request):
    q = _queue(request)
    ok, msg = q.retry(task_id)
    if not ok:
        raise PKWError("PKW-1005", msg, http_status=409)
    return envelope_ok({"retried": True, "message": msg})


@router.delete("/tasks/{task_id}")
def delete_task(task_id: str, request: Request):
    q = _queue(request)
    ok, msg = q.delete_task(task_id)
    if not ok:
        raise PKWError("PKW-1005", msg, http_status=409)
    return envelope_ok({"deleted": True, "message": msg})


@router.post("/reprocess")
def reprocess(body: ReprocessBody, request: Request):
    q = _queue(request)
    return envelope_ok({"results": q.reprocess(body.ids)})


@router.post("/clear")
def clear(body: ClearBody, request: Request):
    q = _queue(request)
    return envelope_ok(q.clear(body.scope))


@router.get("/summary")
def summary(request: Request):
    q = _queue(request)
    return envelope_ok(q.summary())


@router.get("/status")
def links_status(request: Request):
    q = _queue(request)
    return envelope_ok(q.status())


@router.post("/check-cli")
def check_cli(request: Request):
    q = _queue(request)
    ok, msg = q.check_cli(force=True)
    return envelope_ok({"cli_ok": ok, "cli_msg": msg})


@router.post("/start-services")
def start_services(request: Request):
    """「手动启动」：拉起 Obsidian + CLI 桥 + 抖音解析，并立即刷新状态。

    返回每项服务的启动结果与刷新后的 status，前端可直接用返回的 status 更新界面。
    """
    from ...services import service_launcher

    scripts_dir = request.app.state.scripts_dir
    data_dir = str(request.app.state.settings.data_dir)
    result = service_launcher.start_all(str(scripts_dir), data_dir)
    # 启动后立即强制刷新 CLI 探测缓存（不等 TTL）
    q = _queue(request)
    try:
        q.check_cli(force=True)
    except Exception:
        pass
    result["status"] = q.status()
    return envelope_ok(result)


@router.post("/open")
def open_note(body: OpenBody, request: Request):
    from ...services.obsidian import obsidian_cli as obs

    path = (body.path or "").strip()
    if not path:
        raise PKWError("PKW-1004", "path 不能为空")
    try:
        obs.open_note(path)
    except Exception as e:
        raise PKWError("PKW-1006", f"打开笔记失败：{e}", http_status=502)
    return envelope_ok({"opened": path})


@router.get("/events")
async def links_events(request: Request):
    """SSE：任务列表快照（变化时推送，1s 采样；配合前端轮询兜底）。"""
    q = _queue(request)

    async def gen():
        last = None
        try:
            while True:
                if await request.is_disconnected():
                    break
                tasks = q.list_tasks(limit=200)
                snap = json.dumps(tasks, ensure_ascii=False)
                if snap != last:
                    last = snap
                    yield f"data: {snap}\n\n"
                await asyncio.sleep(1.0)
        except asyncio.CancelledError:  # noqa: BLE001
            pass

    return StreamingResponse(gen(), media_type="text/event-stream",
                             headers={"cache-control": "no-cache",
                                      "x-accel-buffering": "no"})
