"""本机鉴权：Token 生成与 runtime.json 交换。

设计（见 docs/architecture.md 决策 D3）：
- DSH subprocess 会剥离名字含 KEY/PASSWORD/SECRET/TOKEN 的环境变量，
  因此 Token 绝不经环境变量传递；
- 后端启动时生成/复用 Token，写入 data/runtime.json（含 port/pid/started_at），
  Cordis 宿主半边健康检查通过后读取该文件，反代时自动附 Bearer 头；
- 浏览器永远接触不到 Token。
"""
from __future__ import annotations

import hmac
import json
import os
import secrets
import subprocess
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

RUNTIME_VERSION = 1


@dataclass(frozen=True)
class RuntimeInfo:
    version: int
    host: str
    port: int
    token: str
    pid: int
    started_at: str

    def to_dict(self) -> dict:
        return {
            "version": self.version,
            "host": self.host,
            "port": self.port,
            "token": self.token,
            "pid": self.pid,
            "started_at": self.started_at,
        }


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _read_existing(path: Path) -> dict | None:
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
        if (
            isinstance(raw, dict)
            and raw.get("version") == RUNTIME_VERSION
            and isinstance(raw.get("token"), str)
            and raw.get("token")
        ):
            return raw
    except (OSError, ValueError):
        pass
    return None


def _tighten_acl_best_effort(path: Path) -> None:
    """Windows 下尽力收窄文件 ACL（失败静默——本地单用户场景影响有限）。"""
    if os.name != "nt":
        try:
            path.chmod(0o600)
        except OSError:
            pass
        return
    try:
        subprocess.run(
            ["icacls", str(path), "/inheritance:r", "/grant:r", f"{os.environ.get('USERNAME', 'CURRENT_USER')}:R"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            timeout=5,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            check=False,
        )
    except (OSError, subprocess.SubprocessError):
        pass


def load_or_create_runtime(settings) -> RuntimeInfo:
    """启动时调用：复用已存在的 Token（跨重启稳定），否则生成新 Token。"""
    settings.data_dir.mkdir(parents=True, exist_ok=True)
    runtime_path = settings.runtime_path
    existing = _read_existing(runtime_path)
    token = existing["token"] if existing else secrets.token_urlsafe(32)
    info = RuntimeInfo(
        version=RUNTIME_VERSION,
        host=settings.host,
        port=settings.port,
        token=token,
        pid=os.getpid(),
        started_at=_now_iso(),
    )
    tmp_path = runtime_path.with_suffix(".json.tmp")
    tmp_path.write_text(json.dumps(info.to_dict(), ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(tmp_path, runtime_path)
    if not existing:
        _tighten_acl_best_effort(runtime_path)
    return info


def verify_token(provided: str | None, runtime: RuntimeInfo) -> bool:
    if not provided:
        return False
    return hmac.compare_digest(provided, runtime.token)


def remove_runtime_file(settings) -> None:
    try:
        settings.runtime_path.unlink(missing_ok=True)
    except OSError:
        pass
