"""Windows DPAPI 加密（零第三方依赖，ctypes 直调 CryptProtectData）。

用于敏感配置（API Key / Cookie / SESSDATA）落库加密：
当前用户作用域（CryptProtectData 默认），换机器/换用户不可解密——符合本机单用户场景。
失败时返回原值（降级为明文存储），绝不因加密失败阻断业务。
"""
from __future__ import annotations

import base64
import ctypes
import os
from ctypes import wintypes

_PREFIX = "dpapi:"
_UI_FORBIDDEN = 0x1


class _DATA_BLOB(ctypes.Structure):
    _fields_ = [
        ("cbData", wintypes.DWORD),
        ("pbData", ctypes.POINTER(ctypes.c_char)),
    ]


def _blob_from_bytes(data: bytes) -> _DATA_BLOB:
    buf = ctypes.create_string_buffer(data, len(data))
    return _DATA_BLOB(len(data), ctypes.cast(buf, ctypes.POINTER(ctypes.c_char)))


def _bytes_from_blob(blob: _DATA_BLOB) -> bytes:
    out = ctypes.string_at(blob.pbData, blob.cbData)
    ctypes.windll.kernel32.LocalFree(blob.pbData)
    return out


def dpapi_available() -> bool:
    return os.name == "nt" and hasattr(ctypes, "windll")


def protect(data: bytes) -> bytes:
    if not dpapi_available():
        return data
    in_blob = _blob_from_bytes(data)
    out_blob = _DATA_BLOB()
    ok = ctypes.windll.crypt32.CryptProtectData(
        ctypes.byref(in_blob), None, None, None, None, _UI_FORBIDDEN, ctypes.byref(out_blob)
    )
    if not ok:
        raise OSError("CryptProtectData failed")
    return _bytes_from_blob(out_blob)


def unprotect(data: bytes) -> bytes:
    if not dpapi_available():
        return data
    in_blob = _blob_from_bytes(data)
    out_blob = _DATA_BLOB()
    ok = ctypes.windll.crypt32.CryptUnprotectData(
        ctypes.byref(in_blob), None, None, None, None, _UI_FORBIDDEN, ctypes.byref(out_blob)
    )
    if not ok:
        raise OSError("CryptUnprotectData failed")
    return _bytes_from_blob(out_blob)


def encrypt_text(text: str) -> str:
    """敏感字符串加密：返回 dpapi:<base64>；非 Windows 或失败时原样返回。"""
    try:
        return _PREFIX + base64.b64encode(protect(text.encode("utf-8"))).decode("ascii")
    except Exception:
        return text


def decrypt_text(value: str) -> str:
    """解密 dpapi:<base64>；非加密格式原样返回（兼容明文）。"""
    if not isinstance(value, str) or not value.startswith(_PREFIX):
        return value
    try:
        return unprotect(base64.b64decode(value[len(_PREFIX):])).decode("utf-8")
    except Exception:
        return ""
