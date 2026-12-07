# -*- coding: utf-8 -*-
"""加密的浏览器登录态存储（Playwright storage_state）。

安全要求（总指令 §5「凭证零落盘明文」）：
- storage_state 含 cookies（可能包含登录 token），**不得明文落盘**；
- 落盘格式 = DPAPI 密文（`dpapi:<base64>`），仅当前 Windows 用户可解密；
- Playwright 需要文件路径 → 解密到 data/tmp 下的临时文件，用完立即删除。

兼容：若磁盘上仍是旧版明文 JSON（旧项目导入），读取时自动迁移为密文并删除明文。
"""
from __future__ import annotations

import json
import logging
import os
import tempfile

from ..utils import win32

logger = logging.getLogger("pkw.state_store")

ENC_PREFIX = "dpapi:"


def _state_path(name: str) -> str:
    from .legacy_bridge import state_file

    return state_file(name)


def _tmp_dir() -> str:
    from .legacy_bridge import data_dir

    d = os.path.join(data_dir(), "tmp")
    os.makedirs(d, exist_ok=True)
    return d


def save_state(name: str, state: dict) -> str:
    """把 storage_state 加密落盘，返回路径。"""
    path = _state_path(name)
    text = json.dumps(state, ensure_ascii=False)
    encrypted = win32.encrypt_text(text)
    if not encrypted.startswith(ENC_PREFIX):
        # encrypt_text 失败会原样返回 —— 安全优先：拒绝写明文
        raise OSError("DPAPI 不可用，拒绝明文落盘 storage_state")
    with open(path, "w", encoding="utf-8") as f:
        f.write(encrypted)
    _harden(path)
    logger.info("storage_state saved (encrypted): %s", name)
    return path


def load_state(name: str) -> dict | None:
    """读取 storage_state；自动迁移旧版明文文件。"""
    path = _state_path(name)
    if not os.path.exists(path):
        return None
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            text = f.read()
    except OSError:
        return None

    if text.startswith(ENC_PREFIX):
        raw = win32.decrypt_text(text)
        if not raw:
            logger.warning("storage_state decrypt failed (empty)")
            return None
        try:
            return json.loads(raw)
        except json.JSONDecodeError:
            return None

    # 旧版明文 → 迁移为密文（迁移后磁盘只剩密文）
    try:
        state = json.loads(text)
    except json.JSONDecodeError:
        return None
    try:
        save_state(name, state)
        logger.info("migrated plaintext storage_state to encrypted: %s", name)
    except Exception as exc:
        logger.warning("migrate storage_state failed: %s", exc)
    return state


def materialize(name: str) -> str | None:
    """解密到临时文件，返回路径（供 Playwright storage_state 使用）。

    调用方负责在使用后删除；本模块也提供 cleanup()。
    """
    state = load_state(name)
    if state is None:
        return None
    fd, tmp_path = tempfile.mkstemp(prefix="pkw_state_", suffix=".json", dir=_tmp_dir())
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        json.dump(state, f, ensure_ascii=False)
    return tmp_path


def cleanup(tmp_path: str | None) -> None:
    if not tmp_path:
        return
    try:
        os.remove(tmp_path)
    except OSError:
        pass


def _harden(path: str) -> None:
    """收紧文件权限到当前用户（Windows ACL 通过 icacls 实现，失败不阻塞）。"""
    if os.name != "nt":
        try:
            os.chmod(path, 0o600)
        except OSError:
            pass
        return
    try:
        import subprocess

        user = os.environ.get("USERNAME") or ""
        if not user:
            return
        subprocess.run(
            ["icacls", path, "/inheritance:r", "/grant:r", f"{user}:F"],
            capture_output=True, timeout=10,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
    except Exception:
        pass
