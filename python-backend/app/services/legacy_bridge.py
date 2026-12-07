"""配置桥：旧模块的 config.json 键名 ↔ 新项目 SQLite app_settings。

旧抽取器/CLI/LLM 模块全部按 `load_config()` 返回旧键名 dict 的约定调用
（从 link_to_obsidian 只读抽取适配，业务逻辑零改动）。
本模块把这些键映射到 settings_spec 登记的新键，值来自 SQLite（敏感值已解密）。

用法（app 启动时）：
    from app.services import legacy_bridge
    legacy_bridge.set_db(db)          # lifespan 里调用
旧模块内：
    from ..legacy_bridge import load_config
"""
from __future__ import annotations

import threading
from typing import Any, Optional

from ..core.config import get_settings
from . import settings_store

_db = None
_lock = threading.RLock()

# 旧键名 → (新键名, 旧默认值)
_LEGACY_MAP: dict[str, tuple[str, Any]] = {
    "vault_name": ("obsidian.vault_name", ""),
    "vault_path": ("obsidian.vault_path", ""),
    "raw_quotes": ("obsidian.raw_quotes", True),
    "api_key": ("ai.api_key", None),
    "model": ("ai.model", "deepseek-chat"),
    "base_url": ("ai.base_url", "https://api.deepseek.com"),
    "sessdata": ("links.sessdata", None),
    "douyin_cookie": ("links.douyin_cookie", None),
    "douyin_ua": ("links.douyin_ua", None),
    "douyin_api_url": ("links.douyin_api_url", "http://127.0.0.1:5560"),
    "xiaohongshu_cookie": ("links.xhs_cookie", None),
    "xiaohongshu_ua": ("links.xhs_ua", None),
    "youtube_proxy": ("links.youtube_proxy", None),
    "whisper_model": ("links.whisper_model", "small"),
    "ocr_enable": ("links.ocr_enable", True),
    "max_images": ("links.max_images", 60),
    "default_dir": ("links.default_dir", "00_Inbox"),
    "knowledge_dir": ("obsidian.knowledge_dir", "00_Inbox"),
    "summary_dir": ("obsidian.summary_dir", "07_Summary"),
    "knowledge_mode": ("knowledge.mode", "incremental"),
    "knowledge_depth": ("knowledge.depth", "source_based"),
    "cli_bridge_url": ("links.cli_bridge_url", "http://127.0.0.1:8795"),
}


def set_db(db) -> None:
    """注入数据库连接（app lifespan 时调用；测试也可注入）。

    注：注入后顺带把 vault 名/路径导出到 `scripts/config.json`——
    CLI 桥的 `/write-file` 需要它校验目标路径（0.21.0）。
    """
    global _db
    with _lock:
        _db = db
    try:
        _export_bridge_cfg()
    except Exception:  # 导出失败不阻断启动
        pass


def _bridge_cfg_path() -> str:
    """scripts/config.json 绝对路径（本文件位于 python-backend/app/services/）。"""
    import os
    from pathlib import Path

    root = Path(__file__).resolve().parent.parent.parent.parent  # → 项目根
    return str(root / "scripts" / "config.json")


def export_bridge_cfg() -> None:
    """公开导出入口（设置保存后由 API 层调用，保持桥配置同步）。"""
    _export_bridge_cfg()


def _export_bridge_cfg() -> None:
    """把 vault 名/路径写入 scripts/config.json（CLI 桥读取做路径校验）。

    绝不写入任何敏感值（cookie/key 等）——只有 vault 名与非敏感的 vault 路径。
    """
    import json
    import os

    cfg = load_config()
    payload = {
        "vault_name": cfg.get("vault_name") or "",
        "vault_path": cfg.get("vault_path") or "",
    }
    path = _bridge_cfg_path()
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)


def db():
    return _db


def load_config() -> dict[str, Any]:
    """返回旧键名配置 dict（旧模块零改动兼容）。

    **默认值以 `settings_spec` 为唯一事实源**（0.21.0 修正）：
    早期实现直接 `stored.get(new_key, default)` 用 `_LEGACY_MAP` 里的硬编码兜底值，
    导致「设置页显示默认 60、实际运行时是 30」这类静默不一致
    （实测 `links.max_images`：spec 默认 60，bridge 兜底 30 → 图片被截断）。
    现在顺序为：DB 显式值 → settings_spec 默认值 → `_LEGACY_MAP` 兜底（最后保底）。
    """
    stored: dict[str, Any] = {}
    with _lock:
        current = _db
    if current is not None:
        try:
            stored = settings_store.load_all(current)
        except Exception:
            stored = {}

    try:
        from . import settings_spec

        spec_defaults = settings_spec.default_map()
    except Exception:  # 理论上不会失败；失败时退回旧行为
        spec_defaults = {}

    out: dict[str, Any] = {}
    for legacy_key, (new_key, default) in _LEGACY_MAP.items():
        if new_key in stored:
            value = stored[new_key]
        elif new_key in spec_defaults:
            value = spec_defaults[new_key]
        else:
            value = default
        if value is None and legacy_key in ("vault_name",):
            value = default
        out[legacy_key] = value
    return out


def data_dir() -> str:
    """后端数据目录（临时文件/状态文件所在）。"""
    return str(get_settings().data_dir)


def state_file(name: str) -> str:
    """数据目录下的状态文件绝对路径（如 xhs_storage_state.json）。"""
    import os

    d = get_settings().data_dir
    d.mkdir(parents=True, exist_ok=True)
    return str(d / name)
