# -*- coding: utf-8 -*-
"""番茄钟计时服务：**时间戳基准**（不靠前端 setInterval 累加）。

设计（对应总指令 §9.5「计时可靠性」）：
- 剩余时间 = planned_seconds − (now − started_at) + paused_accumulated，全部由服务端时钟推算；
  前端每秒只做「本地插值显示」，任何时刻以服务端 state 为准 → 休眠/切窗/刷新都不产生偏差。
- 暂停：记录 paused_at，剩余冻结；恢复：把暂停时长累加进 paused_accumulated，重设 started_at。
- 持久化：活动会话存 app_settings（pomodoro.active_session，JSON），进程重启后可恢复；
  完成/中断的会话写入 pomodoro_sessions 表用于统计。
- 模式循环：focus → short（每 long_interval 个番茄后为 long）→ focus …
"""
from __future__ import annotations

import datetime
import json
import logging
import time
import uuid

from .. import settings_store

logger = logging.getLogger("pkw.pomodoro")

ACTIVE_KEY = "pomodoro.active_session"
# 无活动会话时的「待开始」指针：记录下一模式与已完成番茄数（结算后持久化，避免连续调用丢失推进）
NEXT_KEY = "pomodoro.next_slot"

MODE_FOCUS = "focus"
MODE_SHORT = "short"
MODE_LONG = "long"

_DEFAULTS = {"focus": 25, "short": 5, "long": 15, "long_interval": 4}


def _now() -> float:
    return time.time()


def _iso(ts: float | None = None) -> str:
    return datetime.datetime.fromtimestamp(ts if ts is not None else _now()).isoformat(timespec="seconds")


def _cfg(db) -> dict:
    """读取番茄钟配置（分钟），缺省 25/5/15/4。"""
    stored = settings_store.load_all(db)
    out = {}
    for mode in ("focus", "short", "long"):
        try:
            v = int(stored.get(f"pomodoro.{mode}", _DEFAULTS[mode]) or _DEFAULTS[mode])
        except (TypeError, ValueError):
            v = _DEFAULTS[mode]
        out[mode] = max(1, min(v, 180))  # 1–180 分钟
    try:
        li = int(stored.get("pomodoro.long_interval", _DEFAULTS["long_interval"]) or 4)
    except (TypeError, ValueError):
        li = 4
    out["long_interval"] = max(2, min(li, 12))
    out["notify"] = bool(stored.get("pomodoro.notify", True))
    out["sound"] = bool(stored.get("pomodoro.sound", True))
    return out


def _planned_seconds(cfg: dict, mode: str) -> int:
    return int(cfg.get(mode, _DEFAULTS[mode])) * 60


def _load_active(db) -> dict | None:
    raw = settings_store.load_all(db).get(ACTIVE_KEY)
    if isinstance(raw, dict) and raw.get("mode"):
        return raw
    return None


def _save_active(db, session: dict | None) -> None:
    if session is None:
        settings_store.delete(db, ACTIVE_KEY)
        return
    # json 类型键：直接存 dict（settings_store 会 json.dumps 序列化）
    settings_store.save_many(db, {ACTIVE_KEY: session})


def _new_session(cfg: dict, mode: str, cycle_done: int) -> dict:
    now = _now()
    return {
        "id": uuid.uuid4().hex[:12],
        "mode": mode,
        "planned_seconds": _planned_seconds(cfg, mode),
        "started_at": now,          # 本轮真正开始计时的时间戳
        "paused_at": None,          # 暂停时刻（非 None 表示暂停中）
        "paused_accum": 0.0,        # 历史暂停累计秒
        "cycle_done": cycle_done,   # 已完成的专注个数（用于长休息判定）
        "created": _iso(now),
    }


def _elapsed(session: dict) -> float:
    """已计入的计时秒数（不含暂停期间）。"""
    start = float(session.get("started_at") or 0)
    acc = float(session.get("paused_accum") or 0)
    paused_at = session.get("paused_at")
    if paused_at:
        # 暂停中：时间冻结在 paused_at
        return max(0.0, float(paused_at) - start - acc)
    return max(0.0, _now() - start - acc)


def _remaining(session: dict) -> float:
    return max(0.0, float(session["planned_seconds"]) - _elapsed(session))


def _finish(db, session: dict, completed: bool, interrupted: bool) -> None:
    """把会话写入历史表（completed=自然结束；interrupted=跳过/重置中断）。

    actual_seconds 以 planned_seconds 为上限：自然完成时不应因为检测延迟（轮询间隔）
    把时长记成 25分01秒这类超出计划的值。
    """
    planned = int(session["planned_seconds"])
    actual = int(round(_elapsed(session)))
    if completed:
        actual = min(actual, planned)
    actual = max(0, actual)
    now_iso = _iso()
    db.execute(
        "INSERT INTO pomodoro_sessions(id, mode, started_at, ended_at, planned_seconds, "
        "actual_seconds, interrupted, linked_task) VALUES(?,?,?,?,?,?,?,?)",
        (session["id"], session["mode"], _iso(float(session["started_at"])), now_iso,
         planned, actual, 0 if completed else 1, None),
    )
    logger.info("pomodoro finished: mode=%s actual=%ss completed=%s", session["mode"], actual, completed)


def _next_mode(cfg: dict, current_mode: str, cycle_done: int) -> tuple[str, int]:
    """返回 (下一模式, 新的已完成专注数)。"""
    if current_mode == MODE_FOCUS:
        done = cycle_done + 1
        if done % int(cfg["long_interval"]) == 0:
            return MODE_LONG, done
        return MODE_SHORT, done
    return MODE_FOCUS, cycle_done


def _load_slot(db) -> dict:
    """读取「待开始」指针（下一模式 + 已完成番茄数）。"""
    raw = settings_store.load_all(db).get(NEXT_KEY)
    if isinstance(raw, dict) and raw.get("mode") in (MODE_FOCUS, MODE_SHORT, MODE_LONG):
        return {"mode": raw["mode"], "cycle_done": int(raw.get("cycle_done") or 0)}
    return {"mode": MODE_FOCUS, "cycle_done": 0}


def _save_slot(db, mode: str, cycle_done: int) -> None:
    settings_store.save_many(db, {NEXT_KEY: {"mode": mode, "cycle_done": int(cycle_done)}})


def state(db) -> dict:
    """当前状态（自动结算到期的会话）。"""
    cfg = _cfg(db)
    session = _load_active(db)
    if session is None:
        slot = _load_slot(db)
        mode = slot["mode"]
        done = slot["cycle_done"]
        return {
            "active": False, "mode": mode, "running": False, "paused": False,
            "remaining_seconds": _planned_seconds(cfg, mode),
            "planned_seconds": _planned_seconds(cfg, mode),
            "elapsed_seconds": 0, "progress": 0.0, "cycle_done": done,
            "config": cfg, "session_id": None,
        }

    remaining = _remaining(session)
    if remaining <= 0 and not session.get("paused_at"):
        # 自然到期 → 结算并推进到下一阶段（不自动开始，等用户点开始）
        _finish(db, session, completed=True, interrupted=False)
        nxt, done = _next_mode(cfg, session["mode"], int(session.get("cycle_done") or 0))
        _save_active(db, None)
        _save_slot(db, nxt, done)   # 持久化推进，连续调用 state() 结果稳定
        return {
            "active": False, "mode": nxt, "running": False, "paused": False,
            "remaining_seconds": _planned_seconds(cfg, nxt),
            "planned_seconds": _planned_seconds(cfg, nxt),
            "elapsed_seconds": 0, "progress": 0.0, "cycle_done": done,
            "config": cfg, "session_id": None, "just_finished": session["mode"],
        }

    planned = float(session["planned_seconds"])
    elapsed = _elapsed(session)
    return {
        "active": True,
        "mode": session["mode"],
        "running": session.get("paused_at") is None,
        "paused": session.get("paused_at") is not None,
        "remaining_seconds": int(round(remaining)),
        "planned_seconds": int(planned),
        "elapsed_seconds": int(round(elapsed)),
        "progress": round(min(1.0, elapsed / planned), 4) if planned else 0.0,
        "cycle_done": int(session.get("cycle_done") or 0),
        "config": cfg,
        "session_id": session["id"],
    }


def start(db, mode: str | None = None) -> dict:
    """开始一个会话（若已有活动会话则先中断结算）。"""
    cfg = _cfg(db)
    current = _load_active(db)
    if current is not None:
        _finish(db, current, completed=False, interrupted=True)
        _save_active(db, None)
    slot = _load_slot(db)
    chosen = mode or slot["mode"]
    if chosen not in (MODE_FOCUS, MODE_SHORT, MODE_LONG):
        chosen = MODE_FOCUS
    session = _new_session(cfg, chosen, int(slot["cycle_done"]))
    _save_active(db, session)
    return state(db)


def pause(db) -> dict:
    session = _load_active(db)
    if session is None or session.get("paused_at"):
        return state(db)
    session["paused_at"] = _now()
    _save_active(db, session)
    return state(db)


def resume(db) -> dict:
    session = _load_active(db)
    if session is None or not session.get("paused_at"):
        return state(db)
    paused_at = float(session["paused_at"])
    session["paused_accum"] = float(session.get("paused_accum") or 0) + (_now() - paused_at)
    session["paused_at"] = None
    _save_active(db, session)
    return state(db)


def skip(db) -> dict:
    """跳过当前阶段（记为中断），直接进入下一阶段但**不自动开始**。"""
    cfg = _cfg(db)
    session = _load_active(db)
    if session is None:
        slot = _load_slot(db)
        nxt, done = _next_mode(cfg, slot["mode"], slot["cycle_done"])
        _save_slot(db, nxt, done)
        return {
            "active": False, "mode": nxt, "running": False, "paused": False,
            "remaining_seconds": _planned_seconds(cfg, nxt),
            "planned_seconds": _planned_seconds(cfg, nxt),
            "elapsed_seconds": 0, "progress": 0.0, "cycle_done": done,
            "config": cfg, "session_id": None,
        }
    _finish(db, session, completed=False, interrupted=True)
    nxt, done = _next_mode(cfg, session["mode"], int(session.get("cycle_done") or 0))
    _save_active(db, None)
    _save_slot(db, nxt, done)
    return {
        "active": False, "mode": nxt, "running": False, "paused": False,
        "remaining_seconds": _planned_seconds(cfg, nxt),
        "planned_seconds": _planned_seconds(cfg, nxt),
        "elapsed_seconds": 0, "progress": 0.0, "cycle_done": done,
        "config": cfg, "session_id": None,
    }


def reset(db) -> dict:
    """放弃当前会话（不推进 cycle），回到当前模式的初始态。"""
    cfg = _cfg(db)
    session = _load_active(db)
    if session is not None:
        _finish(db, session, completed=False, interrupted=True)
        _save_active(db, None)
        mode = session["mode"]
        done = int(session.get("cycle_done") or 0)
        _save_slot(db, mode, done)
    else:
        slot = _load_slot(db)
        mode, done = slot["mode"], slot["cycle_done"]
    return {
        "active": False, "mode": mode, "running": False, "paused": False,
        "remaining_seconds": _planned_seconds(cfg, mode),
        "planned_seconds": _planned_seconds(cfg, mode),
        "elapsed_seconds": 0, "progress": 0.0, "cycle_done": done,
        "config": cfg, "session_id": None,
    }


def stats(db, period: str = "day") -> dict:
    """统计：day（今天）/ week（近 7 天）/ month（近 30 天）。

    返回：完成番茄数、专注总时长（分钟）、中断次数、平均专注时长、按日明细。
    """
    today = datetime.date.today()
    span = {"day": 0, "week": 6, "month": 29}.get(period, 0)
    since = (today - datetime.timedelta(days=span)).isoformat()
    rows = db.query_all(
        "SELECT mode, started_at, actual_seconds, interrupted FROM pomodoro_sessions "
        "WHERE date(started_at) >= ? ORDER BY started_at", (since,))

    focus_done = focus_interrupted = 0
    focus_seconds = 0
    completed_seconds = 0   # 仅「完成」的专注，用于平均时长
    by_day: dict[str, dict] = {}
    for r in rows:
        if r["mode"] != MODE_FOCUS:
            continue
        secs = int(r["actual_seconds"] or 0)
        day = str(r["started_at"])[:10]
        d = by_day.setdefault(day, {"date": day, "count": 0, "seconds": 0, "interrupted": 0})
        if r["interrupted"]:
            focus_interrupted += 1
            d["interrupted"] += 1
        else:
            focus_done += 1
            completed_seconds += secs
            d["count"] += 1
        focus_seconds += secs
        d["seconds"] += secs

    # 平均时长只统计「自然完成」的专注（中断会话时长不具代表性）
    avg = round(completed_seconds / focus_done / 60, 1) if focus_done else 0.0
    return {
        "period": period,
        "since": since,
        "focus_done": focus_done,
        "focus_minutes": round(focus_seconds / 60, 1),
        "interrupted": focus_interrupted,
        "avg_minutes": avg,
        "by_day": sorted(by_day.values(), key=lambda x: x["date"]),
    }


def history(db, limit: int = 50) -> list[dict]:
    rows = db.query_all(
        "SELECT * FROM pomodoro_sessions ORDER BY started_at DESC LIMIT ?", (limit,))
    return [dict(r) for r in rows]
