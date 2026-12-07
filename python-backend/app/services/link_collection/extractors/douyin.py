# -*- coding: utf-8 -*-
"""抖音视频抽取器：本地 TikTokDownloader API 服务解析 + faster-whisper 转写。
依赖：douyin_server.py 已启动(127.0.0.1:5555)、config.json 的 douyin_cookie。
输出与 bilibili/weixin 同构的 JSON。
"""
import json
import os
import re
import time
import urllib.error
import urllib.request

from .common import clip  # noqa: E402
from ..asr import transcribe  # noqa: E402

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36")


def _load_cfg():
    from ...legacy_bridge import load_config

    return load_config()


def _tmp_path():
    from ...legacy_bridge import data_dir

    d = os.path.join(data_dir(), "tmp")
    os.makedirs(d, exist_ok=True)
    return os.path.join(d, "_douyin_tmp.mp4")


def _post(path, payload, timeout=120, api=""):
    try:
        req = urllib.request.Request(
            api + path, data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"}, method="POST")
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read().decode("utf-8"))
    except urllib.error.URLError as e:
        raise RuntimeError(
            f"抖音解析服务不可达（{api}）：旁路服务未启动（Phase 4b 接入），"
            f"或端口配置错误。{str(e)[:80]}") from e


def _extract_id(url):
    """从 链接/分享文案 中提取作品 ID。"""
    m = (re.search(r"/video/(\d+)", url) or re.search(r"/note/(\d+)", url)
         or re.search(r"modal_id=(\d+)", url))
    return m.group(1) if m else None


def _resolve_id(url, cookie, api=""):
    """短链/分享文案 → 作品 ID。优先用本地 /douyin/share，失败退回直连跟随重定向。"""
    try:
        d = _post("/douyin/share", {"text": url}, timeout=60, api=api)
        full = (d.get("url") or "")
        if full:
            vid = _extract_id(full)
            if vid:
                return vid
    except Exception:
        pass
    if "v.douyin.com" in url:
        req = urllib.request.Request(url, headers={"User-Agent": UA})
        with urllib.request.urlopen(req, timeout=30) as r:
            vid = _extract_id(r.geturl())
            if vid:
                return vid
    return _extract_id(url)


def fetch(url, max_transcript=12000, max_download_mb=200):
    cfg = _load_cfg()
    cookie = (cfg.get("douyin_cookie") or "").strip()
    model_size = cfg.get("whisper_model") or "small"
    api = (cfg.get("douyin_api_url") or "http://127.0.0.1:5560").rstrip("/")

    vid = _resolve_id(url, cookie, api)
    if not vid:
        raise ValueError(f"无法从链接解析出作品 ID: {url}")
    canon = f"https://www.douyin.com/video/{vid}"
    # 请求 UA 与采 Cookie 的浏览器保持一致（douyin_login.py 采集时写入）
    ua = (cfg.get("douyin_ua") or "").strip() or UA

    d = _post("/douyin/detail", {"detail_id": vid, "cookie": cookie,
                                 "source": True}, timeout=180, api=api)
    data = d.get("data") or {}
    aweme = data.get("aweme_detail") or data
    if not aweme or not aweme.get("desc") and not aweme.get("video"):
        raise RuntimeError(f"解析失败: {d.get('message')}（Cookie 可能过期，请更新抖音 Cookie）")

    author = ((aweme.get("author") or {}).get("nickname")) or ""
    desc = aweme.get("desc") or ""
    create_time = time.strftime("%Y-%m-%d", time.localtime(aweme.get("create_time") or 0))
    stats = aweme.get("statistics") or {}
    video = aweme.get("video") or {}
    pa = video.get("play_addr") or {}
    play_urls = pa.get("url_list") or []

    transcript, lang = "", ""
    tmp = _tmp_path()
    if play_urls:
        target = play_urls[0].replace("playwm", "play")
        req = urllib.request.Request(target, headers={
            "User-Agent": ua, "Referer": "https://www.douyin.com/",
            "Cookie": cookie})
        with urllib.request.urlopen(req, timeout=300) as r:
            body = r.read()
        if len(body) > max_download_mb * 1024 * 1024:
            raise RuntimeError("视频文件过大")
        with open(tmp, "wb") as f:
            f.write(body)
        try:
            transcript, lang = transcribe(tmp, model_size)
        finally:
            try:
                os.remove(tmp)
            except OSError:
                pass

    return {
        "url_type": "douyin",
        "url": canon,
        "video_id": vid,
        "title": clip(desc, 200) or canon,
        "author": clip(author, 100),
        "publish_date": create_time,
        "desc": clip(desc, 1000),
        "stats": {"play": stats.get("play_count"), "like": stats.get("digg_count"),
                  "comment": stats.get("comment_count")},
        "transcript": clip(transcript, max_transcript),
        "transcript_lang": lang,
        "duration_sec": video.get("duration") // 1000 if video.get("duration") else None,
    }
