"""番茄钟单测：时间戳推算、暂停冻结、恢复、跳过/重置、统计聚合。

时间推进通过 monkeypatch timer._now 实现（不 sleep，测试快且确定）。
"""
from __future__ import annotations

import pytest

from app.services.pomodoro import timer


@pytest.fixture()
def clock(monkeypatch):
    """可控时钟：clock.advance(秒) 推进时间。

    基数取「今天 00:05」——必须与 stats() 的日期筛选（今天/近7天/近30天）对齐，
    否则推进 50 分钟可能跨日或落在统计窗口外。
    """
    import datetime as _dt

    class Clock:
        # 今天 00:05，保证测试内推进（最长 50 分钟）仍在同一天
        t = _dt.datetime.combine(_dt.date.today(), _dt.time(0, 5)).timestamp()

        def now(self):
            return self.t

        def advance(self, sec: float):
            self.t += sec

    c = Clock()
    monkeypatch.setattr(timer, "_now", c.now)
    return c


@pytest.fixture()
def db(client):
    return client.app.state.db


def test_initial_state(db, clock):
    st = timer.state(db)
    assert st["active"] is False
    assert st["mode"] == "focus"
    assert st["remaining_seconds"] == 25 * 60
    assert st["config"]["focus"] == 25


def test_start_counts_down_by_timestamp(db, clock):
    timer.start(db, "focus")
    clock.advance(60)
    st = timer.state(db)
    assert st["active"] and st["running"]
    assert st["remaining_seconds"] == 24 * 60
    assert st["elapsed_seconds"] == 60
    assert 0 < st["progress"] < 1


def test_pause_freezes_and_resume_continues(db, clock):
    timer.start(db, "focus")
    clock.advance(120)
    timer.pause(db)
    # 暂停期间时间流逝不影响剩余
    clock.advance(600)
    st = timer.state(db)
    assert st["paused"] is True and st["running"] is False
    assert st["remaining_seconds"] == 25 * 60 - 120

    timer.resume(db)
    clock.advance(60)
    st = timer.state(db)
    assert st["paused"] is False and st["running"] is True
    # 恢复后只累计真实计时：120 + 60
    assert st["elapsed_seconds"] == 180
    assert st["remaining_seconds"] == 25 * 60 - 180


def test_auto_finish_and_next_mode(db, clock):
    timer.start(db, "focus")
    clock.advance(25 * 60 + 1)  # 超过计划时长
    st = timer.state(db)  # 触发结算
    assert st["active"] is False
    assert st["just_finished"] == "focus"
    assert st["mode"] == "short"       # 第 1 个番茄后短休息
    assert st["cycle_done"] == 1
    # 写入历史表
    rows = timer.history(db)
    assert len(rows) == 1
    assert rows[0]["mode"] == "focus"
    assert rows[0]["interrupted"] == 0
    assert rows[0]["actual_seconds"] == 25 * 60


def test_long_break_after_interval(db, clock):
    # 连续完成 long_interval(默认4) 个专注 → 长休息
    for i in range(4):
        timer.start(db, "focus")
        clock.advance(25 * 60 + 1)
        st = timer.state(db)
    assert st["mode"] == "long"
    assert st["cycle_done"] == 4


def test_skip_marks_interrupted_and_advances(db, clock):
    timer.start(db, "focus")
    clock.advance(300)
    st = timer.skip(db)
    assert st["active"] is False
    assert st["mode"] == "short"
    assert st["cycle_done"] == 1
    rows = timer.history(db)
    assert rows[0]["interrupted"] == 1
    assert rows[0]["actual_seconds"] == 300


def test_reset_keeps_mode_and_marks_interrupted(db, clock):
    timer.start(db, "focus")
    clock.advance(120)
    st = timer.reset(db)
    assert st["active"] is False
    assert st["mode"] == "focus"      # 重置不推进 cycle
    assert st["cycle_done"] == 0
    rows = timer.history(db)
    assert rows[0]["interrupted"] == 1


def test_stats_aggregation(db, clock):
    # 完成 2 个专注，中断 1 个
    for _ in range(2):
        timer.start(db, "focus")
        clock.advance(25 * 60)
        timer.state(db)
    timer.start(db, "focus")
    clock.advance(120)
    timer.reset(db)

    s = timer.stats(db, "day")
    assert s["focus_done"] == 2
    assert s["interrupted"] == 1
    assert s["focus_minutes"] == pytest.approx(50.0 + 2.0, abs=0.2)
    assert s["avg_minutes"] == pytest.approx(25.0, abs=0.2)
    assert len(s["by_day"]) == 1
    assert s["by_day"][0]["count"] == 2


def test_config_override_affects_planned(db, clock):
    from app.services import settings_store

    settings_store.save_many(db, {"pomodoro.focus": 1, "pomodoro.short": 1})
    st = timer.state(db)
    assert st["config"]["focus"] == 1
    assert st["remaining_seconds"] == 60
    timer.start(db, "focus")
    clock.advance(61)
    st = timer.state(db)
    assert st["active"] is False
    assert st["mode"] == "short"


def test_restart_recovery(db, clock):
    """活动会话存 app_settings，重新读取 state 仍能恢复（模拟进程重启）。"""
    timer.start(db, "focus")
    clock.advance(90)
    # 直接读持久化层，模拟新进程加载
    from app.services import settings_store

    raw = settings_store.load_all(db).get(timer.ACTIVE_KEY)
    assert raw and raw["mode"] == "focus"
    st = timer.state(db)
    assert st["active"] is True
    assert st["remaining_seconds"] == 25 * 60 - 90
