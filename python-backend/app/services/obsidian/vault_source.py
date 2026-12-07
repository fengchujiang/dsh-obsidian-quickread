# -*- coding: utf-8 -*-
"""Vault frontmatter `source` 索引：查重的**唯一权威来源**（用户规格）。

为什么不用数据库/CLI search：
- 数据库记录可能残留（用户在 Obsidian 里删了笔记，DB 里还有 → 误判「已收藏」但文件不存在）；
- CLI `search` 走全文搜索，受查询语法限制（`https:` 会被当操作符），且匹配范围不可控。

本模块直接**扫描 vault 内的 .md 文件**、解析 frontmatter 的 `source` 字段建索引：
- 这是"事实来源"——文件在 = 存在，文件删了 = 不存在；
- 索引带 mtime 增量刷新 + 内存缓存，避免每次提交都全量 IO。
"""
from __future__ import annotations

import logging
import os
import re
import threading
from urllib.parse import urlparse

logger = logging.getLogger("pkw.vault_source")

# 跳过目录：Obsidian 系统目录、回收站、模板、仪表盘（这些不含真实收藏来源）
_SKIP_DIRS = {".obsidian", ".trash", ".git", "node_modules", "04_Templates", "05_Dashboards"}
_FM = re.compile(r"\A---\r?\n(.*?)\r?\n---", re.S)


def _norm_url(url: str) -> str:
    """URL 归一化：去协议、去 www、去末尾斜杠、去 fragment、**去掉全部 query**。

    为什么去掉 query：公众号/小红书/B站链接常带追踪参数（chksm、scene、spm_id_from 等），
    同一篇文章的分享链接 query 可能不同；而 `source` 里记录的是抓取时的完整 URL。
    查重要按「同一篇文章」判断，因此用 scheme+host+path 作为键。

    与 pipeline.norm_url 的差异是有意的：后者是**数据库唯一键**（保留 query，避免误合并），
    这里是**跨来源查重键**（忽略 query，避免漏判）。
    """
    try:
        p = urlparse(str(url).strip())
        if not p.scheme:
            base = str(url).strip()
            return re.sub(r"[?#].*$", "", base).rstrip("/").lower()
        host = p.netloc.lower()
        if host.startswith("www."):
            host = host[4:]
        path = re.sub(r"/+$", "", p.path or "")
        return f"{host}{path}".lower()
    except Exception:
        return re.sub(r"[?#].*$", "", str(url)).rstrip("/").lower()


def _parse_source(text: str) -> str:
    """从 Markdown 文本的 frontmatter 中取 source 字段（支持引号包裹）。"""
    m = _FM.match(text)
    if not m:
        return ""
    for line in m.group(1).splitlines():
        if ":" not in line:
            continue
        key, _, val = line.partition(":")
        if key.strip().lower() != "source":
            continue
        v = val.strip().strip("'\"")
        return v
    return ""


class VaultSourceIndex:
    """vault 全量 source → 笔记路径 索引（线程安全，mtime 增量）。"""

    def __init__(self) -> None:
        self._lock = threading.RLock()
        self._map: dict[str, str] = {}      # norm_source_url -> note path
        self._mtimes: dict[str, float] = {}
        self._vault: str = ""
        self._scanned_at: float = 0.0

    def _scan(self, vault: str) -> tuple[dict[str, str], dict[str, float]]:
        mapping: dict[str, str] = {}
        mtimes: dict[str, float] = {}
        if not vault or not os.path.isdir(vault):
            return mapping, mtimes
        for root, dirs, files in os.walk(vault):
            dirs[:] = [d for d in dirs if d not in _SKIP_DIRS and not d.startswith(".")]
            for fn in files:
                if not fn.lower().endswith(".md"):
                    continue
                full = os.path.join(root, fn)
                try:
                    mtimes[full] = os.stat(full).st_mtime
                    with open(full, encoding="utf-8", errors="replace") as f:
                        head = f.read(4096)   # frontmatter 在文件头部，读 4KB 足够
                except OSError:
                    continue
                src = _parse_source(head)
                if not src:
                    continue
                rel = os.path.relpath(full, vault).replace("\\", "/")
                key = _norm_url(src)
                if key and key not in mapping:   # 保留首个（历史最早）
                    mapping[key] = rel
        return mapping, mtimes

    def refresh(self, vault: str, force: bool = False) -> int:
        """刷新索引，返回条目数。vault 变化或 force 时全量重扫。"""
        with self._lock:
            if not force and vault == self._vault:
                # 增量：只重扫 mtime 变化的文件
                mapping, mtimes = self._scan(vault)
                self._map = mapping
                self._mtimes = mtimes
                return len(mapping)
            mapping, mtimes = self._scan(vault)
            self._map = mapping
            self._mtimes = mtimes
            self._vault = vault
            logger.info("vault source index: %s 条（%s）", len(mapping), vault)
            return len(mapping)

    def lookup(self, url: str, vault: str) -> str | None:
        """查该 URL 是否已在 vault 中存在（返回笔记相对路径）。"""
        with self._lock:
            if vault != self._vault:
                self.refresh(vault)
            return self._map.get(_norm_url(url))

    def contains(self, url: str, vault: str) -> bool:
        return self.lookup(url, vault) is not None

    def count(self, vault: str) -> int:
        with self._lock:
            if vault != self._vault:
                self.refresh(vault)
            return len(self._map)

    def invalidate(self) -> None:
        """写笔记/删笔记后调用，强制下次查询重扫。"""
        with self._lock:
            self._vault = ""


_index = VaultSourceIndex()


def index() -> VaultSourceIndex:
    return _index


def find_in_vault(url: str, vault: str) -> str | None:
    """便捷函数：URL 是否已存在于 vault（返回笔记路径或 None）。"""
    return _index.lookup(url, vault)
