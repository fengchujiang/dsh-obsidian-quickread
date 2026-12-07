"""app_settings 读写服务：落库、读取、脱敏、批量保存。

规则：
- 写：PUT 只接受白名单内键；按规范 coerce 后存 UTF-8；敏感键存原值（不回传）。
- 读：GET 对敏感键只返回 set/unset 掩码，绝不回传值。
- 值统一存为 JSON 文本，方便存 bool/json 类型。
"""
from __future__ import annotations

import json
import logging
from datetime import datetime, timezone
from typing import Any

from ..database.db import Database
from .settings_spec import SETTINGS_SPEC, all_keys, coerce_value, is_sensitive, validate_options

logger = logging.getLogger("pkw.settings")


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _dump(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False)


def _load(raw: str) -> Any:
    try:
        return json.loads(raw)
    except (ValueError, TypeError):
        return raw


def load_all(db: Database) -> dict[str, Any]:
    """读取全部已存储设置（值原样返回，供服务端内部使用；敏感值自动解密）。"""
    from ..utils.win32 import decrypt_text

    rows = db.query_all("SELECT key, value FROM app_settings")
    out: dict[str, Any] = {}
    for row in rows:
        key = str(row["key"])
        spec = SETTINGS_SPEC.get(key)
        if spec is None:
            continue
        raw = row["value"]
        if spec.get("sensitive"):
            value = _load(decrypt_text(raw))
        else:
            value = _load(raw)
        if value is None:
            continue
        out[key] = value
    return out


def get_masked(db: Database) -> dict[str, Any]:
    """读取全部设置，敏感键只返回 {set: true} / {set: false}，不回传值。"""
    stored = load_all(db)
    out: dict[str, Any] = {}
    for key in all_keys():
        spec = SETTINGS_SPEC[key]
        if spec.get("internal"):
            continue  # 内部状态键不对外暴露
        if is_sensitive(key):
            out[key] = {"set": key in stored}
        else:
            out[key] = stored.get(key, spec.get("default"))
    return out


def save_many(db: Database, updates: dict[str, Any]) -> tuple[dict[str, Any], list[str]]:
    """批量保存。返回 (已保存的键集合, 错误列表)。未知键忽略并记入错误。

    敏感键：值经 Windows DPAPI 加密后落库（换机器/用户不可解密）；
    raw 为 None 视为「未提交」，跳过（清除请用 DELETE）。
    """
    from ..utils.win32 import encrypt_text

    saved: set[str] = set()
    errors: list[str] = []
    for key, raw in updates.items():
        spec = SETTINGS_SPEC.get(key)
        if spec is None:
            errors.append(f"未知设置项：{key}")
            logger.warning("拒绝保存未知设置项：%s", key)
            continue
        if raw is None:
            continue
        try:
            value = coerce_value(key, raw)
            validate_options(key, value)
        except (ValueError, TypeError) as exc:
            errors.append(f"{key}：{exc}")
            continue
        stored = _dump(value)
        if spec.get("sensitive"):
            stored = encrypt_text(stored)
        db.execute(
            "INSERT INTO app_settings(key, value, sensitive, updated_at) VALUES(?,?,?,?) "
            "ON CONFLICT(key) DO UPDATE SET value=excluded.value, sensitive=excluded.sensitive, "
            "updated_at=excluded.updated_at",
            (key, stored, 1 if spec.get("sensitive") else 0, _now()),
        )
        saved.add(key)
    return saved, errors


def delete(db: Database, key: str) -> bool:
    if key not in SETTINGS_SPEC:
        return False
    db.execute("DELETE FROM app_settings WHERE key=?", (key,))
    return True
