"""日志：滚动文件 + 可选 stdout（pythonw 下 stdout 为 None 时自动跳过）。

脱敏规则（SensitiveFilter）：不把 Bearer 凭证、sk- 开头的密钥写入日志。
"""
from __future__ import annotations

import logging
import re
import sys
from logging.handlers import RotatingFileHandler
from pathlib import Path

_MASK_PATTERNS = [
    re.compile(r"(Bearer\s+)[A-Za-z0-9_\-\.=+/]{8,}", re.IGNORECASE),
    re.compile(r"(sk-)[A-Za-z0-9]{8,}"),
]

_MAX_LOG_BYTES = 2 * 1024 * 1024
_BACKUP_COUNT = 5


class SensitiveFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        try:
            message = record.getMessage()
            masked = message
            for pattern in _MASK_PATTERNS:
                masked = pattern.sub(lambda m: m.group(1) + "***", masked)
            if masked != message:
                record.msg = masked
                record.args = None
        except Exception:  # noqa: BLE001 — 脱敏绝不能让日志本身抛错
            pass
        return True


def setup_logging(data_dir: Path) -> None:
    log_dir = data_dir / "logs"
    log_dir.mkdir(parents=True, exist_ok=True)
    formatter = logging.Formatter(
        "%(asctime)s %(levelname)s [%(name)s] %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )
    sensitive = SensitiveFilter()

    root = logging.getLogger()
    root.setLevel(logging.INFO)
    # 幂等：重复 setup（测试多次 create_app）不再叠加 handler
    for handler in list(root.handlers):
        root.removeHandler(handler)

    file_handler = RotatingFileHandler(
        log_dir / "backend.log",
        maxBytes=_MAX_LOG_BYTES,
        backupCount=_BACKUP_COUNT,
        encoding="utf-8",
    )
    file_handler.setFormatter(formatter)
    file_handler.addFilter(sensitive)
    root.addHandler(file_handler)

    # pythonw 下 sys.stdout 可能为 None（旧项目踩坑：任何 print 会崩溃）
    if sys.stdout is not None:
        stream_handler = logging.StreamHandler(sys.stdout)
        stream_handler.setFormatter(formatter)
        stream_handler.addFilter(sensitive)
        root.addHandler(stream_handler)

    logging.getLogger("uvicorn.access").setLevel(logging.WARNING)
