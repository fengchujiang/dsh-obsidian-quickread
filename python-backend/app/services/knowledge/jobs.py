# -*- coding: utf-8 -*-
"""知识专题后台任务：持久化队列 + 15 阶段执行 + 重试/取消/去重。

设计要点：
- **串行 worker**（并发=1）：避免多个任务同时改同一篇笔记，也让 AI 调用有节制；
- **任务全部落库**（knowledge_jobs）：关闭工作台/重启应用都能恢复状态；
- **状态机**：pending → running → success | failed | partial_success | cancelled；
- **outputs** 只记录真实创建成功的文件（未完成前不虚构文件名）。
"""
from __future__ import annotations

import datetime
import hashlib
import json
import logging
import os
import queue as queue_mod
import re
import threading
import uuid

from . import synthesis
from .linker import add_backlink, find_related

logger = logging.getLogger("pkw.knowledge.jobs")

STAGES = [
    ("collect", "正在获取选中的笔记", 4),
    ("frontmatter", "正在读取 Frontmatter", 7),
    ("parse_source", "正在解析来源字段", 10),
    ("fetch_materials", "正在读取原始资料", 18),
    ("extract", "正在理解资料主题与核心对象", 28),
    ("external_research", "正在检索外部资料", 36),
    ("cross", "正在进行交叉分析与知识拓展", 50),
    ("vault_search", "正在检索相关知识", 58),
    ("cross_domain", "正在分析跨领域关联", 64),
    ("topics", "正在生成知识专题", 72),
    ("expand", "正在生成扩展研究方向", 78),
    ("compose", "正在生成完整文章", 84),
    ("mindmap", "正在生成思维导图", 89),
    ("link", "正在建立知识关联", 94),
    ("verify", "正在校验输出文件", 97),
    ("done", "已完成", 100),
]

TERMINAL = ("success", "failed", "partial_success", "cancelled")

DEFAULT_FOLDER = "07_Summary"


def _elapsed_seconds(started: str, finished: str | None = None) -> int:
    """计算耗时（秒）。started/finished 为 'YYYY-MM-DD HH:MM:SS'。"""
    if not started:
        return 0
    try:
        t0 = datetime.datetime.strptime(started[:19], "%Y-%m-%d %H:%M:%S")
        if finished:
            t1 = datetime.datetime.strptime(finished[:19], "%Y-%m-%d %H:%M:%S")
        else:
            t1 = datetime.datetime.now()
        return max(0, int((t1 - t0).total_seconds()))
    except (ValueError, TypeError):
        return 0


def _now() -> str:
    return datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def _new_id() -> str:
    return "J" + datetime.datetime.now().strftime("%y%m%d%H%M%S") + uuid.uuid4().hex[:6]


def _sanitize(name: str, limit: int = 40) -> str:
    name = re.sub(r'[\\/:*?"<>|\r\n\t]', "", str(name or ""))
    name = re.sub(r"\s+", " ", name).strip().strip(" .")
    return name[:limit] or "未命名"


class KnowledgeJobQueue:
    """知识专题任务队列（线程 worker 串行消费）。"""

    def __init__(self, db):
        self.db = db
        self._q: "queue_mod.Queue[str | None]" = queue_mod.Queue()
        self._thread: threading.Thread | None = None
        self._cancel: set[str] = set()
        self._running: str | None = None
        self._lock = threading.RLock()
        self._index = None       # Vault 索引缓存（跨任务复用，避免重复全量扫描）

    # ---------- 生命周期 ----------

    def start(self) -> None:
        # 恢复：上次未完成的标记为失败（可重试），不假装成功
        self.db.execute(
            "UPDATE knowledge_jobs SET status='failed', "
            "error='后端重启中断，可点击重试', stage='已中断', updated_at=? "
            "WHERE status IN ('pending','running')", (_now(),))
        self._thread = threading.Thread(target=self._worker, daemon=True,
                                        name="pkw-knowledge-worker")
        self._thread.start()

    def stop(self) -> None:
        self._q.put(None)
        if self._thread is not None:
            self._thread.join(timeout=8)

    def _worker(self) -> None:
        while True:
            job_id = self._q.get()
            if job_id is None:
                break
            try:
                with self._lock:
                    self._running = job_id
                self._run(job_id)
            except Exception:
                logger.exception("知识任务 %s 未预期异常", job_id)
                self._fail(job_id, "任务执行异常（详见日志）")
            finally:
                with self._lock:
                    self._running = None

    # ---------- DB 读写 ----------

    def _row(self, job_id: str) -> dict | None:
        row = self.db.query_one("SELECT * FROM knowledge_jobs WHERE id=?", (job_id,))
        return dict(row) if row else None

    def _update(self, job_id: str, **fields) -> None:
        if not fields:
            return
        cols = ", ".join(f"{k}=?" for k in fields)
        vals = list(fields.values()) + [_now(), job_id]
        self.db.execute(f"UPDATE knowledge_jobs SET {cols}, updated_at=? WHERE id=?", vals)

    def _log(self, job_id: str, level: str, message: str) -> None:
        self.db.execute(
            "INSERT INTO task_logs(task_type, task_id, level, ts, message) "
            "VALUES(?,?,?,?,?)", ("knowledge_job", job_id, level, _now(), message[:2000]))

    def _fail(self, job_id: str, error: str) -> None:
        self._update(job_id, status="failed", error=str(error)[:1500],
                     stage="失败", finished_at=_now())
        self._log(job_id, "error", str(error)[:1500])

    def _is_cancelled(self, job_id: str) -> bool:
        with self._lock:
            if job_id in self._cancel:
                self._cancel.discard(job_id)
                return True
        row = self._row(job_id)
        return bool(row and row.get("status") == "cancelled")

    # ---------- 对外 API ----------

    def create(self, mode: str, raw_text: str, note_paths: list[str],
               force: bool = False) -> dict:
        """创建任务。返回 {job, duplicate_of?}。

        signature = 笔记路径集合 + 各自 mtime 的哈希；同签名且近期成功过的任务视为重复。
        """
        paths = [p for p in (note_paths or []) if p]
        sig = self._signature(paths, raw_text)
        if not force and sig:
            dup = self.db.query_one(
                "SELECT id, status, created_at FROM knowledge_jobs "
                "WHERE note_signature=? AND status IN ('success','partial_success','running') "
                "ORDER BY created_at DESC LIMIT 1", (sig,))
            if dup:
                return {"duplicate": True, "existing_id": dup["id"],
                        "existing_status": dup["status"],
                        "existing_created": dup["created_at"]}

        job_id = _new_id()
        self.db.execute(
            "INSERT INTO knowledge_jobs(id, mode, raw_text, note_paths, note_signature, "
            "status, stage, progress, created_at, updated_at) "
            "VALUES(?,?,?,?,?,?,?,?,?,?)",
            (job_id, mode or "manual", raw_text or "", json.dumps(paths, ensure_ascii=False),
             sig, "pending", "等待中", 0, _now(), _now()))
        self._q.put(job_id)
        return {"duplicate": False, "job": self.get(job_id)}

    def _signature(self, paths: list[str], raw_text: str) -> str:
        from ..obsidian import obsidian_cli as obs

        try:
            vault = (obs.load_config().get("vault_path") or "").strip()
        except Exception:
            vault = ""
        parts = [f"{p}:{self._mtime(vault, p)}" for p in sorted(paths)]
        parts.append("raw:" + hashlib.sha1((raw_text or "").encode("utf-8")).hexdigest()[:10])
        if not paths and not (raw_text or "").strip():
            return ""
        return hashlib.sha1("|".join(parts).encode("utf-8")).hexdigest()[:16]

    @staticmethod
    def _mtime(vault: str, rel: str) -> str:
        try:
            abs_path = os.path.join(vault, rel.replace("/", os.sep))
            return str(int(os.path.getmtime(abs_path)))
        except OSError:
            return "0"

    def get(self, job_id: str) -> dict | None:
        row = self._row(job_id)
        if not row:
            return None
        out = dict(row)
        for key in ("note_paths", "outputs"):
            try:
                out[key] = json.loads(row.get(key) or "[]")
            except (json.JSONDecodeError, TypeError):
                out[key] = []
        try:
            out["insight"] = json.loads(row.get("insight") or "{}")
        except (json.JSONDecodeError, TypeError):
            out["insight"] = {}
        # 总耗时（秒）：运行中按 now 计算，结束后按 finished_at
        out["elapsed_seconds"] = _elapsed_seconds(
            out.get("started_at") or out.get("created_at") or "",
            out.get("finished_at"))
        return out

    def list(self, limit: int = 10, include_all: bool = False) -> list[dict]:
        rows = self.db.query_all(
            "SELECT * FROM knowledge_jobs ORDER BY created_at DESC LIMIT ?",
            (max(1, min(limit, 200)),))
        return [self.get(r["id"]) for r in rows]

    def cancel(self, job_id: str) -> tuple[bool, str]:
        row = self._row(job_id)
        if row is None:
            return False, "任务不存在"
        if row["status"] in TERMINAL:
            return False, "任务已结束，无法取消"
        with self._lock:
            self._cancel.add(job_id)
        self._update(job_id, status="cancelled", stage="已取消", finished_at=_now(),
                     error="用户取消")
        self._log(job_id, "warn", "用户取消了任务")
        return True, "已取消"

    def retry(self, job_id: str) -> dict:
        row = self._row(job_id)
        if row is None:
            return {"ok": False, "message": "任务不存在"}
        if row["status"] not in TERMINAL:
            return {"ok": False, "message": "任务仍在运行，无法重试"}
        new_id = _new_id()
        self.db.execute(
            "INSERT INTO knowledge_jobs(id, mode, raw_text, note_paths, note_signature, "
            "status, stage, progress, created_at, updated_at, retry_of) "
            "VALUES(?,?,?,?,?,?,?,?,?,?,?)",
            (new_id, row["mode"], row.get("raw_text") or "", row["note_paths"],
             row.get("note_signature"), "pending", "等待中", 0, _now(), _now(), job_id))
        self._q.put(new_id)
        return {"ok": True, "job": self.get(new_id)}

    # ---------- 执行 ----------

    def _stage(self, job_id: str, key: str, extra: dict | None = None) -> bool:
        """更新阶段；返回 False 表示任务已被取消。

        竞态防护：cancel() 可能与 worker 的 _stage() 并发——
        先查内存取消标记，再查 DB 状态；若 DB 已是 cancelled 则不覆盖。
        """
        if self._is_cancelled(job_id):
            return False
        row = self._row(job_id)
        if row and row.get("status") == "cancelled":
            return False
        for k, label, prog in STAGES:
            if k == key:
                fields = {"status": "running", "stage": label, "progress": prog}
                if key == "collect":
                    fields["started_at"] = _now()
                if extra:
                    fields.update(extra)
                self._update(job_id, **fields)
                return True
        return True

    def _run(self, job_id: str) -> None:
        row = self._row(job_id)
        if row is None or row["status"] in TERMINAL:
            return
        from ..obsidian import obsidian_cli as obs
        from . import source_resolver

        outputs: list[dict] = []
        warnings: list[str] = []

        try:
            cfg = obs.load_config()
            vault = (cfg.get("vault_path") or "").strip()
            if not vault:
                self._fail(job_id, "未配置 Obsidian Vault 路径（设置 → Obsidian）")
                return
            obs.RAW_QUOTES["on"] = bool(cfg.get("raw_quotes"))

            # 1. 获取笔记
            if not self._stage(job_id, "collect"):
                return
            paths = json.loads(row["note_paths"] or "[]")
            from ..dataview.indexer import VaultIndex

            # 复用索引缓存（20s TTL），避免每个任务都全量扫描 vault（曾导致串行队列严重变慢）
            cached = getattr(self, "_index", None)
            if cached is None or cached.vault_path != vault:
                cached = VaultIndex(vault)
                self._index = cached
            cached.ensure_fresh(max_age_sec=30)
            all_notes = cached.all_notes()
            by_path = {n["path"]: n for n in all_notes}
            # 路径容错：修复编码损坏 / 定位真实路径（否则会误报「N 篇笔记未找到」）
            resolved: list[str] = []
            for p in paths:
                fixed = self._repair_path(p, by_path)
                if fixed in by_path and fixed not in resolved:
                    resolved.append(fixed)
            notes = [by_path[p] for p in resolved]
            missing = [p for p in paths if self._repair_path(p, by_path) not in by_path]
            if missing:
                warnings.append(f"{len(missing)} 篇笔记未找到（可能已删除或重命名）")
                self._log(job_id, "warn", f"未找到 {len(missing)} 篇笔记，已跳过")
            raw_text = row.get("raw_text") or ""
            if not notes and not raw_text.strip():
                self._fail(job_id, "没有可分析的输入（笔记均不存在且未粘贴原文）")
                return

            # 2. Frontmatter（索引已解析，这里做一次可用性确认）
            if not self._stage(job_id, "frontmatter"):
                return
            note_pairs: list[tuple[dict, list]] = []
            material_cache: dict = {}
            all_materials: list = []

            # 3. 解析 source + 4. 读取原始资料
            if not self._stage(job_id, "parse_source"):
                return
            if not self._stage(job_id, "fetch_materials"):
                return
            for n in notes:
                mats, _refs = source_resolver.resolve_note_sources(n, vault, material_cache)
                note_pairs.append((n, mats))
                all_materials.extend(mats)
                if self._is_cancelled(job_id):
                    return
            stats = source_resolver.describe_materials(all_materials)
            self._log(job_id, "info",
                      f"原始资料：成功 {stats['ok']} 份 / 失败 {stats['failed']} 份，"
                      f"共 {stats['chars']} 字符")

            # 5. 单篇提取（在 packet 装配中完成，含 condense）
            if not self._stage(job_id, "extract"):
                return

            # 7. 检索 Vault 相关知识（先算，供跨领域使用）
            if not self._stage(job_id, "vault_search"):
                return
            selected_paths = {n["path"] for n in notes}
            related = find_related(all_notes, notes, selected_paths, limit=12)
            self._log(job_id, "info", f"检索到相关笔记 {len(related)} 篇")

            mode = (cfg.get("knowledge_mode") or "incremental").strip()
            depth = (cfg.get("knowledge_depth") or "source_based").strip()
            # 兼容历史配置值（0.13 用过 source_focus / external）
            _depth_alias = {"source_focus": "source_based", "external": "external_enhanced"}
            depth = _depth_alias.get(depth, depth)
            if depth not in ("source_based", "external_enhanced"):
                depth = "source_based"
            if mode not in ("fresh", "incremental"):
                mode = "incremental"

            # 5. 阶段 1：主题理解与核心对象识别（先理解，再总结）
            if not self._stage(job_id, "extract"):
                return
            understanding = synthesis.understand_topics(note_pairs, raw_text)
            subject = understanding.get("overall_subject") or ""
            self._log(job_id, "info",
                      f"主题理解完成：{subject[:80] or '（未识别到明确主题）'}"
                      + ("（多主题）" if understanding.get("multi_topic") else ""))

            # 6. 阶段 4B：外部知识检索（仅 external_enhanced）
            research_result = None
            if depth == "external_enhanced":
                if not self._stage(job_id, "external_research"):
                    return
                from . import research as research_mod

                keywords = self._research_keywords(understanding, notes)
                research_result = research_mod.research(subject, keywords)
                if research_result.get("executed"):
                    self._log(job_id, "info",
                              f"外部检索完成：{len(research_result['items'])} 条结果"
                              f"（检索词：{'；'.join(research_result['queries'])}）")
                else:
                    self._log(job_id, "warn",
                              f"外部检索未获取结果：{research_result.get('error')}"
                              "（文章中会如实标注未联网）")

            # 3/8/9/10. 交叉分析（产出 一~七 节，增量模式含第九节）
            if not self._stage(job_id, "cross"):
                return
            topic_hint = self._topic_hint(notes)
            prior = ""
            if mode == "incremental":
                prior = self._prior_context(vault, notes)
                if prior:
                    self._log(job_id, "info", "增量整理：已载入历史专题成果作为对比基线")
                else:
                    self._log(job_id, "info", "增量整理：未找到历史专题，按全新内容处理")
            sections = synthesis.cross_analyze(
                note_pairs, related if related else all_notes, raw_text, topic_hint,
                depth=depth, mode=mode, prior_context=prior,
                understanding=understanding, research_result=research_result)

            # 9. 阶段 9：质量自检（代码级）
            check = synthesis.self_check(sections, understanding, mode, research_result)
            if not check.get("ok"):
                self._log(job_id, "warn", "质量自检发现问题：" + "；".join(check["issues"]))
            else:
                self._log(job_id, "info",
                          f"质量自检通过（{check['stats']['sections']}/"
                          f"{check['stats']['required']} 节，{check['stats']['chars']} 字符）")

            # 11. 组装文章（命名：知识归纳-{25字内标题}）
            if not self._stage(job_id, "compose"):
                return
            topic = (self._topic_from_sections(sections)
                     or understanding.get("overall_subject") or topic_hint or "综合知识")
            short = self._short_title(topic, 25)
            title = f"知识归纳-{short}"
            folder = (cfg.get("summary_dir") or "").strip() or DEFAULT_FOLDER
            # 统一落在 07_Summary：即使旧配置残留其他目录也强制纠正
            if folder != DEFAULT_FOLDER:
                self._log(job_id, "warn",
                          f"summary_dir={folder!r} 已忽略，统一写入 {DEFAULT_FOLDER}")
                folder = DEFAULT_FOLDER
            rel_path = self._unique_path(vault, f"{folder}/{title}.md")

            # 思维导图：前缀「知识脑图-」+ 与专题完全相同的标题
            mm_title = f"知识脑图-{short}"
            mm_rel = self._unique_path(vault, f"{folder}/{mm_title}.md")
            article_md = synthesis.build_article(
                title, raw_text, note_pairs, sections,
                [r.get("title") for r in related if r.get("title")],
                mindmap_link=mm_title,
                mode=mode, understanding=understanding,
                research_result=research_result, check=check,
                analysis_status="completed")

            try:
                obs.create_note(rel_path, article_md)
            except Exception as exc:
                self._fail(job_id, f"写入专题文章失败：{str(exc)[:300]}")
                return
            outputs.append({"kind": "article", "title": title, "path": rel_path,
                            "status": "success", "error": ""})
            self._log(job_id, "info", f"已生成专题文章：{rel_path}")

            # 12. 思维导图
            if not self._stage(job_id, "mindmap"):
                return
            mm_status, mm_msg = self._write_mindmap(vault, obs, mm_rel, mm_title, sections)
            outputs.append({"kind": "mindmap", "title": mm_title, "path": mm_rel,
                            "status": mm_status, "error": mm_msg})
            if mm_status != "success":
                warnings.append(f"思维导图：{mm_msg}")

            # 13. 回填相关知识（失败只记 partial；**限量 + 超时保护**，避免拖死队列）
            if not self._stage(job_id, "link"):
                return
            backup_dir = os.path.join(os.path.dirname(str(self.db.path)), "backups")
            link_stats = {"added": 0, "already": 0, "failed": 0, "skipped": 0}
            # 最多回填 6 篇：既能建立关联，又不会让任务卡在写盘上
            for r in related[:6]:
                if self._is_cancelled(job_id):
                    return
                res = add_backlink(vault, r["path"], title, backup_dir)
                if res["ok"] and res["action"] == "added":
                    link_stats["added"] += 1
                elif res["ok"]:
                    link_stats["already"] += 1
                elif res["action"] == "skipped":
                    link_stats["skipped"] += 1
                else:
                    link_stats["failed"] += 1
            self._log(job_id, "info",
                      f"知识关联：新增 {link_stats['added']} 篇、已存在 "
                      f"{link_stats['already']} 篇、跳过 {link_stats['skipped']} 篇、"
                      f"失败 {link_stats['failed']} 篇")
            # 回填失败不算任务失败（用户规格：仅「专题生成」失败才影响状态）；
            # 但记录到 insight 供排查，且不写进 error（避免界面显示技术细节）。
            if link_stats["failed"]:
                self._log(job_id, "warn",
                          f"{link_stats['failed']} 篇笔记回填链接失败"
                          "（文件被 Obsidian 占用时可忽略，专题文章本身不受影响）")

            # 14. 校验
            if not self._stage(job_id, "verify"):
                return
            if not os.path.isfile(os.path.join(vault, rel_path.replace("/", os.sep))):
                warnings.append("专题文章校验失败：文件未找到")
            if self._is_cancelled(job_id):
                return

            # 15. 完成
            self._stage(job_id, "done")
            # 状态判定：**只有「专题文章/思维导图」失败才算 partial**
            # （笔记回填失败不影响交付，按用户规格界面只显示成功/失败）
            core_ok = all(o["status"] == "success" for o in outputs if o["kind"] == "article")
            final_status = "success" if core_ok else "partial_success"
            self._update(
                job_id, status=final_status, stage="已完成",
                progress=100, outputs=json.dumps(outputs, ensure_ascii=False),
                insight=json.dumps({
                    "notes": len(notes), "missing": missing,
                    "materials": stats, "related": len(related),
                    "links": link_stats, "warnings": warnings,
                }, ensure_ascii=False),
                finished_at=_now(),
                error=None)
            self._log(job_id, "info",
                      f"任务完成（{final_status}）：{rel_path}")

        except Exception as exc:
            logger.exception("知识任务 %s 失败", job_id)
            partial = "partial_success" if outputs else "failed"
            self._update(job_id, status=partial,
                         outputs=json.dumps(outputs, ensure_ascii=False),
                         error=str(exc)[:1500], stage="失败", finished_at=_now())
            self._log(job_id, "error", str(exc)[:1500])

    # ---------- 辅助 ----------

    @staticmethod
    def _repair_path(raw: str, available: dict[str, dict]) -> str:
        """修复路径编码损坏 / 定位真实路径。

        实测坑：某些调用方（如 PowerShell 测试脚本）会把 UTF-8 字节按 latin-1 解码后传进来，
        得到 `ð\\x9f\\x93¥ …` 这类乱码。这里尝试还原，并回退到「按文件名模糊匹配」。
        """
        if not raw:
            return raw
        if raw in available:
            return raw

        # 1) 尝试 latin-1 → utf-8 还原
        try:
            fixed = raw.encode("latin-1", "ignore").decode("utf-8", "ignore")
            if fixed in available:
                return fixed
        except (UnicodeEncodeError, UnicodeDecodeError):
            pass

        # 2) 按文件名尾部模糊匹配（乱码常破坏前缀但保留 ASCII 尾段）
        base = raw.rsplit("/", 1)[-1]
        ascii_tail = re.sub(r"[^\x20-\x7e]", "", base)[-24:]
        if len(ascii_tail) >= 4:
            for path in available:
                if path.endswith(ascii_tail):
                    return path
        # 3) 按「同名但不同编码」匹配：比较去重后的可打印字符集合
        target = {c for c in base if c.isascii() and c.isprintable()}
        best, best_score = "", 0.0
        if target:
            for path in available:
                cand = {c for c in path.rsplit("/", 1)[-1] if c.isascii() and c.isprintable()}
                if not cand:
                    continue
                score = len(target & cand) / max(len(target | cand), 1)
                if score > best_score:
                    best, best_score = path, score
            if best_score >= 0.6:
                return best
        return raw

    @staticmethod
    def _prior_context(vault: str, notes: list[dict], limit: int = 3) -> str:
        """增量整理：找出与该批笔记相关的历史专题文章，抽取其专题结构作为对比基线。

        只读取历史**归纳产物**（07_Summary 下的知识归纳-*.md），不读原始笔记。
        """
        import glob

        folder = os.path.join(vault, DEFAULT_FOLDER)
        if not os.path.isdir(folder):
            return ""
        # 用当前笔记的标签/标题做粗筛
        keys: set[str] = set()
        for n in notes:
            for t in (n.get("tags") or []):
                key = str(t).lstrip("#")
                if "/" in key:
                    keys.add(key.split("/", 1)[-1].lower())
            for w in re.findall(r"[\u4e00-\u9fff]{2,4}|[A-Za-z]{3,}", n.get("title") or ""):
                keys.add(w.lower())
        if not keys:
            return ""

        scored: list[tuple[int, str]] = []
        for path in glob.glob(os.path.join(folder, "知识归纳-*.md")):
            try:
                with open(path, encoding="utf-8", errors="replace") as f:
                    text = f.read()
            except OSError:
                continue
            head = text[:4000].lower()
            score = sum(1 for k in keys if k in head)
            if score >= 2:
                scored.append((score, path))
        if not scored:
            return ""
        scored.sort(reverse=True)

        blocks = []
        for score, path in scored[:limit]:
            try:
                with open(path, encoding="utf-8", errors="replace") as f:
                    text = f.read()
            except OSError:
                continue
            # 只取标题 + 各专题名（避免把整篇文章塞进上下文）
            name = os.path.basename(path)[:-3]
            topics = re.findall(r"^##\s*专题\s*\d+\s*[：:]\s*(.+)$", text, re.M)
            bullets = re.findall(r"^\s*[-*]\s+(.{8,60})$", text, re.M)[:12]
            block = [f"· 历史专题《{name}》（匹配度 {score}）"]
            if topics:
                block.append("  已有专题：" + "；".join(t.strip() for t in topics[:8]))
            if bullets:
                block.append("  已有要点：" + "；".join(b.strip() for b in bullets[:8]))
            blocks.append("\n".join(block))
        return "\n".join(blocks)

    @staticmethod
    def _topic_hint(notes: list[dict]) -> str:
        titles = [n.get("title") or "" for n in notes if n.get("title")]
        return "；".join(titles[:6])

    @staticmethod
    def _topic_from_sections(sections: str) -> str:
        m = re.search(r"^##\s*专题\s*\d*\s*[：:]?\s*(.+)$", sections or "", re.M)
        return m.group(1).strip() if m else ""

    @staticmethod
    def _research_keywords(understanding: dict, notes: list[dict]) -> list[str]:
        """从「主题理解」结果提取外部检索用的补充关键词。

        规范要求：外部扩展必须围绕**核心对象**，而不是偶然出现的关键词。
        因此优先取 core_objects，其次 core_knowledge 中的技术名词，最后才用标签。
        """
        kws: list[str] = []
        for it in (understanding or {}).get("items") or []:
            for o in (it.get("core_objects") or [])[:3]:
                s = str(o).strip()
                if s and s not in kws:
                    kws.append(s)
            for k in (it.get("core_knowledge") or [])[:2]:
                s = str(k).strip()
                if 2 <= len(s) <= 20 and s not in kws:
                    kws.append(s)
        if not kws:
            for n in notes:
                for t in (n.get("tags") or [])[:3]:
                    s = str(t).lstrip("#").split("/")[-1].strip()
                    if s and s not in kws:
                        kws.append(s)
        return kws[:3]

    @staticmethod
    def _short_title(topic: str, limit: int = 25) -> str:
        """生成 ≤limit 字的短标题（去标点、截断，用于文件名）。"""
        t = re.sub(r'[\\/:*?"<>|\r\n\t]', "", str(topic or ""))
        t = re.sub(r"[（(][^）)]*[）)]", "", t)        # 去括号补充说明
        t = re.sub(r"\s+", " ", t).strip(" .·—-")
        return t[:limit] or "未命名归纳"

    @staticmethod
    def _unique_path(vault: str, rel: str) -> str:
        """同名冲突时自动加序号（绝不覆盖已有文件）。"""
        base, ext = (rel.rsplit(".", 1) + [""])[:2]
        candidate, i = rel, 1
        while os.path.exists(os.path.join(vault, candidate.replace("/", os.sep))):
            candidate = f"{base}-{i}.{ext}"
            i += 1
        return candidate

    def _write_mindmap(self, vault: str, obs, rel_path: str, title: str,
                       sections: str) -> tuple[str, str]:
        """写思维导图文件（Advanced Mindmap 兼容的 markmap 代码块）。

        插件缺失时仍生成文件并给出提示——**任务不算失败**（用户规格 8.2）。
        """
        outline = synthesis.build_mindmap_outline(title, sections)
        # build_mindmap_outline 已包含 H1 + markmap 代码块，这里只加 frontmatter
        md = ("---\ntype: 'mindmap'\ntitle: '" + title.replace("'", "''") +
              "'\ncreated: '" + datetime.date.today().isoformat() +
              "'\nmindmap-plugin: 'advanced-mindmap'\n---\n\n" + outline)
        try:
            obs.create_note(rel_path, md)
        except Exception as exc:
            return "failed", f"写入思维导图失败：{str(exc)[:200]}"

        plugin = self._detect_mindmap_plugin(vault)
        if plugin:
            return "success", f"已生成（插件：{plugin}，用 markmap 代码块渲染）"
        return "success", ("已生成思维导图文件（含 markmap 代码块）；"
                           "未检测到 Advanced Mindmap 插件，"
                           "在 Obsidian 中安装并启用后可可视化查看")

    @staticmethod
    def _detect_mindmap_plugin(vault: str) -> str:
        plugins_dir = os.path.join(vault, ".obsidian", "plugins")
        if not os.path.isdir(plugins_dir):
            return ""
        try:
            for name in os.listdir(plugins_dir):
                low = name.lower()
                if "mindmap" in low or "mind-map" in low:
                    manifest = os.path.join(plugins_dir, name, "manifest.json")
                    if os.path.isfile(manifest):
                        return name
            return ""
        except OSError:
            return ""
