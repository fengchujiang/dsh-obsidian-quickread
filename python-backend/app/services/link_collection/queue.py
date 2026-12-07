# -*- coding: utf-8 -*-
"""链接任务队列服务：线程 worker 串行消费 + SQLite 持久化 + 状态查询。

设计要点（对应 docs/architecture.md §D 系列）：
- 并发=1 串行（旧项目实测节奏，避免平台风控）；后续可配置。
- 状态机：queued → running → done | duplicate | error（manual=done 的降级卡片标记）。
- 去重双保险：提交时 DB 唯一约束（in-flight + 历史），处理时 CLI 全库搜索。
- CLI 健康检查带 30s TTL（旧项目踩坑：只在启动测一次会缓存陈旧 false）。
"""
from __future__ import annotations

import datetime
import logging
import queue as queue_mod
import re
import sqlite3
import threading
import time
import uuid
import urllib.request
from urllib.parse import urlparse

from . import pipeline
from .router import classify

logger = logging.getLogger("pkw.links.queue")

_LINK_RE = re.compile(r"https?://[^\s，,。；;）)】​]+")
_FINISHED_STATES = ("done", "duplicate", "error")


def _now() -> str:
    return datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def _new_id() -> str:
    return datetime.datetime.now().strftime("%y%m%d%H%M%S") + uuid.uuid4().hex[:6]


def extract_urls(raw_text: str) -> list[str]:
    """从多行文本/分享文案中提取 http(s) 链接（保留顺序去重）。"""
    urls: list[str] = []
    for line in (raw_text or "").splitlines():
        line = (line or "").strip()
        if not line:
            continue
        found = _LINK_RE.findall(line)
        for u in found or [line]:
            if urlparse(u).scheme.startswith("http") and u not in urls:
                urls.append(u)
    return urls


class LinkQueue:
    def __init__(self, db):
        self.db = db
        self._q: "queue_mod.Queue[str | None]" = queue_mod.Queue()
        self._worker_thread: threading.Thread | None = None
        self._cli_cache: dict = {"ts": 0.0, "ok": None, "msg": "未检测"}

    # ---------- 生命周期 ----------

    def _vault_path(self) -> str:
        """当前配置的 vault 绝对路径（vault source 查重用）。"""
        try:
            from ..obsidian import obsidian_cli as obs

            return (obs.load_config().get("vault_path") or "").strip()
        except Exception:
            return ""

    def start(self) -> None:
        # 重启恢复：中断任务标记为可重试的失败
        self.db.execute(
            "UPDATE link_tasks SET state='error', error='后端重启中断', stage='失败' "
            "WHERE state IN ('queued','running')")
        self._worker_thread = threading.Thread(
            target=self._worker, daemon=True, name="pkw-links-worker")
        self._worker_thread.start()

    def stop(self) -> None:
        self._q.put(None)
        if self._worker_thread is not None:
            self._worker_thread.join(timeout=8)

    def _worker(self) -> None:
        while True:
            task_id = self._q.get()
            if task_id is None:
                break
            try:
                pipeline.process_task(self.db, task_id)
            except Exception:
                logger.exception("worker 处理任务 %s 时未预期异常", task_id)

    # ---------- 提交 / 查询 ----------

    def submit_text(self, raw_text: str) -> tuple[list[dict], list[dict]]:
        """提交多行文本。返回 (added, skipped)。

        查重顺序（用户规格：**以 vault 中 frontmatter 的 source 为权威标准**）：
        1. vault source 索引命中 → 直接判「重复」，**不入队、不解析、不生成笔记**；
        2. DB 里同 URL 且仍在处理中 → 跳过（防并发重复提交）；
        3. DB 唯一约束冲突但 vault 里没有该 source（用户已删除笔记）→
           **删除残留 DB 记录后重新入库**（而不是误报"已收藏"）。
        """
        from ..obsidian import vault_source

        added: list[dict] = []
        skipped: list[dict] = []
        vault = self._vault_path()
        for u in extract_urls(raw_text):
            norm = pipeline.norm_url(u)

            # 1. vault 权威查重：文件在 = 已收藏过
            if vault:
                try:
                    existing = vault_source.find_in_vault(u, vault)
                except Exception as exc:
                    existing = None
                    logger.warning("vault source 查重失败（继续后续流程）：%s", exc)
                if existing:
                    skipped.append({
                        "url": u,
                        "reason": f"重复：vault 中已存在该来源的笔记（{existing}）",
                        "duplicate": True,
                        "note_path": existing,
                    })
                    continue

            # 2. 处理中
            inflight = self.db.query_one(
                "SELECT id FROM link_tasks WHERE url_norm=? AND state IN ('queued','running')",
                (norm,))
            if inflight:
                skipped.append({"url": u, "reason": "该链接正在处理中"})
                continue

            task_id = _new_id()
            try:
                self.db.execute(
                    "INSERT INTO link_tasks(id, raw_input, url, url_norm, platform, state, "
                    "stage, progress, created_at, updated_at) VALUES(?,?,?,?,?,?,?,?,?,?)",
                    (task_id, (raw_text or "")[:2000], u, norm, classify(u),
                     "queued", "等待处理", 0, _now(), _now()))
            except sqlite3.IntegrityError:
                # 3. DB 有残留但 vault 无对应笔记 → 清理残留后重试入库
                stale = self.db.query_one(
                    "SELECT id, note_path FROM link_tasks WHERE url_norm=?", (norm,))
                if stale:
                    logger.info("清理残留 DB 记录 %s（vault 中已无该来源）", stale["id"])
                    self.db.execute("DELETE FROM link_tasks WHERE id=?", (stale["id"],))
                    self.db.execute(
                        "DELETE FROM task_logs WHERE task_type='link' AND task_id=?",
                        (stale["id"],))
                    try:
                        self.db.execute(
                            "INSERT INTO link_tasks(id, raw_input, url, url_norm, platform, "
                            "state, stage, progress, created_at, updated_at) "
                            "VALUES(?,?,?,?,?,?,?,?,?,?)",
                            (task_id, (raw_text or "")[:2000], u, norm, classify(u),
                             "queued", "等待处理", 0, _now(), _now()))
                    except sqlite3.IntegrityError:
                        skipped.append({"url": u, "reason": "入库失败：唯一约束冲突"})
                        continue
                else:
                    skipped.append({"url": u, "reason": "入库失败：唯一约束冲突"})
                    continue
            self._q.put(task_id)
            added.append({"id": task_id, "url": u, "platform": classify(u)})
        return added, skipped

    @staticmethod
    def _row_to_dict(row) -> dict:
        if row is None:
            return {}
        d = dict(row)
        d.pop("raw_input", None)
        return d

    def list_tasks(self, state: str | None = None, limit: int = 100) -> list[dict]:
        if state:
            rows = self.db.query_all(
                "SELECT * FROM link_tasks WHERE state=? ORDER BY created_at DESC LIMIT ?",
                (state, limit))
        else:
            rows = self.db.query_all(
                "SELECT * FROM link_tasks ORDER BY created_at DESC LIMIT ?", (limit,))
        return [self._row_to_dict(r) for r in rows]

    def get_task(self, task_id: str) -> dict | None:
        row = self.db.query_one("SELECT * FROM link_tasks WHERE id=?", (task_id,))
        if row is None:
            return None
        d = dict(row)
        logs = self.db.query_all(
            "SELECT level, ts, message FROM task_logs WHERE task_type='link' AND task_id=? "
            "ORDER BY id", (task_id,))
        d["logs"] = [dict(x) for x in logs]
        return d

    # ---------- 操作 ----------

    def retry(self, task_id: str) -> tuple[bool, str]:
        row = self.db.query_one("SELECT state, note_path, manual FROM link_tasks WHERE id=?",
                                (task_id,))
        if row is None:
            return False, "任务不存在"
        if row["state"] in ("queued", "running"):
            return False, "任务正在处理中，不能重试"
        # 若之前生成了降级链接卡片，先删除再重跑（旧项目语义）
        if row["note_path"] and row["manual"]:
            from ..obsidian import obsidian_cli as obs

            try:
                obs.delete_note(row["note_path"])
            except Exception:
                pass
        self.db.execute(
            "UPDATE link_tasks SET state='queued', stage='等待处理', progress=0, error=NULL, "
            "manual=0, note_path=NULL, title=NULL, tags=NULL, retry_count=retry_count+1, "
            "finished_at=NULL, updated_at=? WHERE id=?", (_now(), task_id))
        self._q.put(task_id)
        return True, "已重新排队"

    def delete_task(self, task_id: str) -> tuple[bool, str]:
        row = self.db.query_one("SELECT state, note_path, manual FROM link_tasks WHERE id=?",
                                (task_id,))
        if row is None:
            return False, "任务不存在"
        if row["state"] in ("queued", "running"):
            return False, "任务正在处理中，不能删除"
        if row["note_path"] and row["manual"]:
            from ..obsidian import obsidian_cli as obs

            try:
                obs.delete_note(row["note_path"])
            except Exception:
                pass
        self.db.execute("DELETE FROM link_tasks WHERE id=?", (task_id,))
        self.db.execute("DELETE FROM task_logs WHERE task_type='link' AND task_id=?", (task_id,))
        return True, "已删除"

    def reprocess(self, ids: list[str]) -> list[dict]:
        out = []
        for tid in ids or []:
            ok, msg = self.retry(str(tid))
            out.append({"id": tid, "ok": ok, "message": msg})
        return out

    def clear(self, scope: str = "finished") -> dict:
        """scope: finished(done/duplicate/error) | manual | all(不含进行中)。"""
        if scope == "manual":
            rows = self.db.query_all(
                "SELECT id FROM link_tasks WHERE manual=1 AND state='done'")
            ids = [r["id"] for r in rows]
            self.db.execute("DELETE FROM link_tasks WHERE manual=1 AND state='done'")
        elif scope == "all":
            rows = self.db.query_all(
                "SELECT id FROM link_tasks WHERE state NOT IN ('queued','running')")
            ids = [r["id"] for r in rows]
            self.db.execute("DELETE FROM link_tasks WHERE state NOT IN ('queued','running')")
        else:  # finished
            rows = self.db.query_all(
                "SELECT id FROM link_tasks WHERE state IN (?,?,?)", _FINISHED_STATES)
            ids = [r["id"] for r in rows]
            self.db.execute(
                "DELETE FROM link_tasks WHERE state IN (?,?,?)", _FINISHED_STATES)
        if ids:
            marks = ",".join("?" for _ in ids)
            self.db.execute(
                f"DELETE FROM task_logs WHERE task_type='link' AND task_id IN ({marks})", ids)
        return {"deleted": len(ids), "ids": ids}

    def summary(self) -> dict:
        counts = {s: 0 for s in ("queued", "running", "done", "duplicate", "error")}
        for r in self.db.query_all("SELECT state, COUNT(*) AS n FROM link_tasks GROUP BY state"):
            counts[r["state"]] = r["n"]
        recent = self.list_tasks(limit=5)
        return {"counts": counts, "recent": recent}

    # ---------- 配置状态 ----------

    def check_cli(self, force: bool = False) -> tuple[bool | None, str]:
        """CLI 健康检查：桥健康走 15s 桥缓存；否则本地 30s TTL。"""
        from ..obsidian import obsidian_cli as obs

        if obs.bridge_health(force=force):
            try:
                ok, msg = obs.check_cli()
            except Exception as exc:
                ok, msg = False, str(exc)
            self._cli_cache.update({"ts": time.time(), "ok": ok, "msg": msg})
            return ok, msg
        if not force and time.time() - float(self._cli_cache.get("ts") or 0) < 30:
            return self._cli_cache["ok"], self._cli_cache["msg"]
        ok, msg = obs.check_cli()
        self._cli_cache.update({"ts": time.time(), "ok": ok, "msg": msg})
        return ok, msg

    def _probe_douyin(self, api_url: str) -> bool:
        try:
            with urllib.request.urlopen(api_url.rstrip("/") + "/docs", timeout=3) as r:
                return r.status == 200
        except Exception:
            return False

    def status(self) -> dict:
        """配置状态总览（只含布尔与路径，不含任何凭证值）。"""
        from ..obsidian import obsidian_cli as obs

        cfg = obs.load_config()
        cli_ok, cli_msg = self.check_cli()
        api_url = (cfg.get("douyin_api_url") or "http://127.0.0.1:5560").rstrip("/")
        return {
            "cli_ok": cli_ok,
            "cli_msg": cli_msg,
            "ai_key_set": bool((cfg.get("api_key") or "").strip()),
            "sessdata_set": bool((cfg.get("sessdata") or "").strip()),
            "douyin_cookie_set": bool((cfg.get("douyin_cookie") or "").strip()),
            "douyin_api_ok": self._probe_douyin(api_url),
            "xhs_cookie_set": bool((cfg.get("xiaohongshu_cookie") or "").strip()),
            "vault": cfg.get("vault_name") or "",
            "vault_path": cfg.get("vault_path") or "",
            "archive_dir": cfg.get("default_dir") or "00_Inbox",
            # 桥诊断：区分「没启动」「启动了但 CLI 不可用」「正常」三态，
            # 前端据此显示不同的引导文案（比只给一个 false 有用得多）
            "bridge": _bridge_diag(cfg),
        }


def _bridge_diag(cfg: dict) -> dict:
    """桥诊断（供前端展示精确引导，而不是只给一个 cli_ok=false）。

    三态：
    - ready：端口通 + CLI 可用 → 一切正常
    - running_but_cli_dead：端口通但 CLI 不可用 → 桥在 DSH 进程树内，需用户重启桥
    - absent：端口没开 → 桥没启动
    """
    import os as _os

    try:
        from ..service_launcher import probe_bridge, repair_hint
    except Exception:
        return {"state": "unknown", "detail": "诊断模块不可用"}

    url = (cfg.get("cli_bridge_url") or "http://127.0.0.1:8795").rstrip("/")
    port = 8795
    try:
        if ":" in url.rsplit("//", 1)[-1]:
            port = int(url.rsplit(":", 1)[-1].split("/")[0])
    except (ValueError, IndexError):
        pass

    info = probe_bridge(port)
    # 定位项目根（本文件在 python-backend/app/services/link_collection/queue.py，
    # 向上 4 层到 python-backend，再上一层才是项目根）
    here = _os.path.abspath(__file__)
    pkg_root = _os.path.dirname(_os.path.dirname(_os.path.dirname(_os.path.dirname(here))))
    project_root = _os.path.dirname(pkg_root)
    scripts_dir = _os.path.join(project_root, "scripts")
    if not _os.path.isdir(scripts_dir):
        scripts_dir = _os.path.join(pkg_root, "scripts")
    if info["state"] != "ready":
        hint = repair_hint(scripts_dir, port)
        info["bat_path"] = hint.get("bat_path", "")
        info["bat_exists"] = hint.get("bat_exists", False)
        info["steps"] = hint.get("steps", [])
    return info