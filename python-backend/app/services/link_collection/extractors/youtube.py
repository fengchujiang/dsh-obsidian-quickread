# -*- coding: utf-8 -*-
"""YouTube 视频抽取：元数据(yt-dlp) + 字幕降级链（youtube-transcript-api →
音频+faster-whisper 兜底）。输出与其它渠道同构 JSON。"""
import os
import re

from .common import clip  # noqa: E402
from ..asr import transcribe  # noqa: E402


def _load_cfg():
    from ...legacy_bridge import load_config

    return load_config()


def _vid(url):
    m = (re.search(r"[?&]v=([\w-]{11})", url)
         or re.search(r"youtu\.be/([\w-]{11})", url)
         or re.search(r"/(?:shorts|live|embed)/([\w-]{11})", url))
    return m.group(1) if m else None


def _ydl_opts(cfg):
    opts = {"quiet": True, "no_warnings": True, "noplaylist": True,
            "socket_timeout": 30}
    proxy = (cfg.get("youtube_proxy") or "").strip()
    if proxy:
        opts["proxy"] = proxy
    return opts


def _meta(url, cfg):
    try:
        import yt_dlp
    except ImportError as e:
        raise RuntimeError("yt-dlp 未安装（轻依赖）：pip install yt-dlp") from e
    with yt_dlp.YoutubeDL(_ydl_opts(cfg)) as ydl:
        info = ydl.extract_info(url, download=False)
    return {
        "title": info.get("title") or "",
        "author": info.get("uploader") or info.get("channel") or "",
        "upload_date": (info.get("upload_date") or ""),
        "duration_sec": info.get("duration"),
        "desc": clip(info.get("description") or "", 1500),
        "stats": {"views": info.get("view_count"), "likes": info.get("like_count")},
    }


def _transcript(vid, cfg):
    """字幕降级链：人工字幕 → 自动字幕（youtube-transcript-api）。
    返回 (transcript, lang, 来源)。"""
    try:
        from youtube_transcript_api import YouTubeTranscriptApi
        api = YouTubeTranscriptApi()
        proxy = (cfg.get("youtube_proxy") or "").strip()
        if proxy:
            from youtube_transcript_api.proxies import GenericProxyConfig
            api = YouTubeTranscriptApi(proxy_config=GenericProxyConfig(
                http_url=proxy, https_url=proxy))
        tlist = api.list(vid)
        for langs in (["en"], ["zh-Hans", "zh"], None):
            try:
                tr = tlist.find_transcript(langs) if langs else next(iter(tlist))
                fetched = tr.fetch()
                lines = [f"[{int(s.start)}s]{s.text.strip()}"
                         for s in fetched if s.text.strip()]
                return "\n".join(lines), tr.language_code, \
                    ("manual" if not tr.is_generated else "auto")
            except Exception:
                continue
    except Exception:
        pass
    return "", "", ""


def _audio_transcribe(url, vid, cfg):
    """兜底：yt-dlp 下载音频 → faster-whisper（未装则优雅降级为空字幕）。"""
    try:
        import yt_dlp
    except ImportError as e:
        raise RuntimeError("yt-dlp 未安装（轻依赖）：pip install yt-dlp") from e
    import tempfile
    opts = _ydl_opts(cfg)
    tmpdir = tempfile.mkdtemp(prefix="yt_")
    opts.update({"format": "bestaudio[ext=m4a]/bestaudio",
                 "outtmpl": os.path.join(tmpdir, "audio.%(ext)s"),
                 "skip_download": False})
    with yt_dlp.YoutubeDL(opts) as ydl:
        ydl.download([f"https://www.youtube.com/watch?v={vid}"])
    files = [os.path.join(tmpdir, f) for f in os.listdir(tmpdir)]
    if not files:
        return "", ""
    try:
        try:
            return transcribe(files[0], cfg.get("whisper_model") or "small")
        except Exception:
            return "", ""  # faster-whisper 未装（Phase 4b 重依赖）：降级，不带字幕继续
    finally:
        for f in files:
            try:
                os.remove(f)
            except OSError:
                pass
        try:
            os.rmdir(tmpdir)
        except OSError:
            pass


def fetch(url, max_transcript=12000):
    cfg = _load_cfg()
    vid = _vid(url)
    if not vid:
        raise ValueError(f"无法解析 YouTube 视频 ID: {url}")
    canon = f"https://www.youtube.com/watch?v={vid}"

    meta = _meta(canon, cfg)
    transcript, lang, source = _transcript(vid, cfg)
    if not transcript:
        transcript, lang = _audio_transcribe(canon, vid, cfg)
        source = "whisper" if transcript else ""

    return {
        "url_type": "youtube",
        "url": canon,
        "video_id": vid,
        "title": clip(meta["title"], 200),
        "author": clip(meta["author"], 100),
        "publish_date": (meta["upload_date"][:4] + "-" + meta["upload_date"][4:6]
                         + "-" + meta["upload_date"][6:]) if meta["upload_date"] else "",
        "duration_sec": meta["duration_sec"],
        "desc": meta["desc"],
        "stats": meta["stats"],
        "transcript": clip(transcript, max_transcript),
        "transcript_lang": lang,
        "transcript_source": source,
    }
