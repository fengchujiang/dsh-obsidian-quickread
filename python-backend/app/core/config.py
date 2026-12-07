"""应用配置：从环境变量读取（由 Cordis 宿主半边注入）。

环境变量（名字刻意避开 KEY/TOKEN/SECRET/PASSWORD 字样——DSH subprocess
会剥离含这些词的变量）：
    PKW_PORT       后端监听端口（默认 8790）
    PKW_HOST       监听地址（默认 127.0.0.1，只允许回环）
    PKW_DATA_DIR   数据目录（默认 <python-backend>/data）
"""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

DEFAULT_PORT = 8790
DEFAULT_HOST = "127.0.0.1"


def _default_data_dir() -> Path:
    # app/core/config.py → parents[2] = python-backend/
    return Path(__file__).resolve().parents[2] / "data"


@dataclass(frozen=True)
class Settings:
    host: str = DEFAULT_HOST
    port: int = DEFAULT_PORT
    data_dir: Path = field(default_factory=_default_data_dir)

    @property
    def db_path(self) -> Path:
        return self.data_dir / "pkw.db"

    @property
    def runtime_path(self) -> Path:
        return self.data_dir / "runtime.json"

    @property
    def log_dir(self) -> Path:
        return self.data_dir / "logs"


def get_settings() -> Settings:
    port_raw = os.environ.get("PKW_PORT", str(DEFAULT_PORT))
    try:
        port = int(port_raw)
    except ValueError:
        port = DEFAULT_PORT
    host = os.environ.get("PKW_HOST", DEFAULT_HOST)
    data_raw = os.environ.get("PKW_DATA_DIR")
    data_dir = Path(data_raw) if data_raw else _default_data_dir()
    return Settings(host=host, port=port, data_dir=data_dir)
