# -*- coding: utf-8 -*-
"""URL 路由：平台分类 + 分发到六渠道抽取器（fetch_link.py 的服务化迁移）。"""
from __future__ import annotations

from urllib.parse import urlparse

PLATFORMS = ("bilibili", "weixin", "xiaohongshu", "douyin", "youtube", "webpage")


def classify(url: str) -> str:
    """按 host 分类到六平台之一。"""
    host = urlparse(url).netloc.lower()
    if "bilibili.com" in host or "b23.tv" in host:
        return "bilibili"
    if "mp.weixin.qq.com" in host:
        return "weixin"
    if "xiaohongshu.com" in host or "xhslink.com" in host:
        return "xiaohongshu"
    if "douyin.com" in host or "iesdouyin.com" in host or "tiktok.com" in host:
        return "douyin"
    if "youtube.com" in host or "youtu.be" in host:
        return "youtube"
    return "webpage"


def fetch(url: str, sessdata: str = "") -> dict:
    """按平台分发抽取。抽取器惰性导入（不在启动时加载重依赖模块）。"""
    platform = classify(url)
    if platform == "bilibili":
        from .extractors import bilibili

        return bilibili.fetch(url, sessdata=sessdata)
    if platform == "weixin":
        from .extractors import weixin

        return weixin.fetch(url)
    if platform == "xiaohongshu":
        from .extractors import xiaohongshu

        return xiaohongshu.fetch(url)
    if platform == "douyin":
        from .extractors import douyin

        return douyin.fetch(url)
    if platform == "youtube":
        from .extractors import youtube

        return youtube.fetch(url)
    from .extractors import webpage

    return webpage.fetch(url)
