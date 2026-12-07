# -*- coding: utf-8 -*-
"""公共 HTTP 工具：UA、gzip、超时、JSON 解析、文本截断、图片下载。仅标准库。"""
import gzip
import json
import os
import ssl
import time
import urllib.error
import urllib.request

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36")


def http_get(url, referer="", cookie="", timeout=30, retries=2):
    """GET 返回 bytes，自动处理 gzip；瞬态网络错误（SSL EOF/超时/URLError）自动重试。"""
    headers = {"User-Agent": UA, "Accept": "*/*",
               "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8"}
    if referer:
        headers["Referer"] = referer
    if cookie:
        headers["Cookie"] = cookie
    last_err = None
    for attempt in range(retries + 1):
        req = urllib.request.Request(url, headers=headers)
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                data = resp.read()
                if (resp.headers.get("Content-Encoding") == "gzip") or data[:2] == b"\x1f\x8b":
                    try:
                        data = gzip.decompress(data)
                    except Exception:
                        pass
                return data
        except (urllib.error.URLError, TimeoutError, OSError,
                ConnectionResetError, ssl.SSLError) as e:
            last_err = e
            if attempt < retries:
                time.sleep(1.5 * (attempt + 1))
    raise last_err


def http_text(url, **kw):
    """GET 并按 utf-8 解码（容错）。"""
    return http_get(url, **kw).decode("utf-8", errors="replace")


def get_json(url, **kw):
    return json.loads(http_text(url, **kw))


def clip(text, limit):
    if not text:
        return ""
    text = str(text).strip()
    return text if len(text) <= limit else text[:limit] + "…"


_IMG_EXT_BY_MAGIC = {
    "89504e47": "png",
    "ffd8ff": "jpg",
    "47494638": "gif",
    "52494646": "webp",  # RIFF....WEBP
}


def _sniff_ext(body, content_type=""):
    """按 magic bytes 判断图片类型；**无法确认时返回 None**（避免把 HTML 错误页当图片存盘）。"""
    magic = body[:8].hex()
    for prefix, ext in _IMG_EXT_BY_MAGIC.items():
        if magic.startswith(prefix):
            return ext
    ct = (content_type or "").lower()
    for ext in ("png", "jpeg", "jpg", "gif", "webp"):
        if ext in ct:
            return "jpg" if ext == "jpeg" else ext
    return None


def download_image(url, dst_dir, index=0, referer="", max_mb=15):
    """下载图片到 dst_dir，按内容 hash 命名（天然去重）。

    返回 (文件名, bytes) 或 None（非图片/失败）。
    可靠性（用户要求「确保全部图片下载成功」）：
    - 带 Referer + 完整浏览器 UA（微信/小红书 CDN 会校验来源）；
    - 失败重试一次（部分 CDN 首次连接被拒）；
    - 小于 1KB 视为占位/错误页；大于 max_mb 放弃（避免拖垮队列）；
    - 按 magic bytes 定扩展名（.gif/.webp 也正确识别，不误存成 .jpg）。
    """
    import hashlib
    headers = {"User-Agent": UA, "Accept": "image/avif,image/webp,image/apng,image/*,*/*;q=0.8",
               "Accept-Language": "zh-CN,zh;q=0.9"}
    if referer:
        headers["Referer"] = referer
    body = None
    ctype = ""
    last_err = None
    for attempt in range(2):
        try:
            req = urllib.request.Request(url, headers=headers)
            with urllib.request.urlopen(req, timeout=60) as r:
                body = r.read()
                ctype = r.headers.get("Content-Type", "")
            break
        except Exception as e:
            last_err = e
            if attempt == 0:
                time.sleep(0.4)
    if body is None:
        return None
    if len(body) > max_mb * 1024 * 1024 or len(body) < 1024:
        return None
    ext = _sniff_ext(body, ctype)
    if ext is None:
        return None  # 明确不是图片（HTML 错误页等）
    h = hashlib.sha1(body).hexdigest()[:8]
    os.makedirs(dst_dir, exist_ok=True)
    name = f"{index:02d}_{h}.{ext}"
    with open(os.path.join(dst_dir, name), "wb") as f:
        f.write(body)
    return name, body
