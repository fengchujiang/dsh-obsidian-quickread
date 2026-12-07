# -*- coding: utf-8 -*-
"""通用网页抽取：轻量 Readability（文本密度启发式），失败降级 meta description。"""
import html as htmllib
import re
from collections import defaultdict

from .common import http_text, clip

NOISE = ("script", "style", "nav", "header", "footer", "aside", "form",
         "noscript", "svg", "iframe", "button")


def _strip_tags(html):
    html = re.sub(r"<(script|style|noscript|svg|iframe)[^>]*>.*?</\1>", " ",
                  html, flags=re.S | re.I)
    html = re.sub(r"<br\s*/?>|</p>|</div>|</li>|</h\d>|</tr>", "\n", html,
                  flags=re.I)
    text = re.sub(r"<[^>]+>", "", html)
    text = htmllib.unescape(text)
    text = re.sub(r"[ \t\u3000]+", " ", text)
    text = re.sub(r"\n\s*\n+", "\n\n", text)
    return text.strip()


def _blocks(html):
    """按块级标签切片，返回 (text, tag) 列表。"""
    parts = re.split(r"(</(?:p|div|li|h[1-6]|section|article|blockquote|td)>)+",
                     html, flags=re.I)
    out = []
    for part in parts:
        t = _strip_tags(part)
        if t:
            out.append((t, len(t)))
    return out


def _main_text(html):
    """启发式：把页面切成块，取文本密度最高的连续区（简化 readability）。"""
    html = re.sub(
        r"<(nav|header|footer|aside|form|noscript|svg|iframe|button)"
        r"[^>]*>.*?</\1>", " ", html, flags=re.S | re.I)
    blocks = _blocks(html)
    if not blocks:
        return ""
    # 以中文/字母字符数衡量密度，取累计窗口最大的一段
    texts = [b[0] for b in blocks]
    lens = [b[1] for b in blocks]
    total = sum(lens)
    best, best_score, window = 0, 0, 30
    acc = sum(lens[:window])
    best = (0, window)
    best_score = acc
    for i in range(1, max(1, len(lens) - window + 1)):
        acc += lens[min(i + window - 1, len(lens) - 1)] - lens[i - 1]
        if acc > best_score:
            best_score, best = acc, (i, i + window)
    lo, hi = best
    joined = "\n\n".join(t for t in texts[lo:hi] if len(t) > 20)
    return joined if best_score >= 200 else "\n\n".join(
        t for t in texts if len(t) > 100)


def fetch(url, max_content=40000):
    html = http_text(url, referer="")
    title = ""
    m = (re.search(r'<meta property="og:title" content="([^"]*)"', html)
         or re.search(r"<title[^>]*>(.*?)</title>", html, re.S | re.I))
    if m:
        title = htmllib.unescape(m.group(1)).strip()

    desc = ""
    m = (re.search(r'<meta property="og:description" content="([^"]*)"', html)
         or re.search(r'<meta name="description" content="([^"]*)"', html, re.I))
    if m:
        desc = htmllib.unescape(m.group(1)).strip()

    m = re.search(r'<meta property="article:published_time" content="([^"]*)"|'
                  r'<time[^>]*datetime="([^"]*)"', html, re.I)
    publish_date = (m.group(1) or m.group(2) or "").strip()[:10] if m else ""

    content = _main_text(html)[:max_content]
    return {"url_type": "webpage", "url": url, "needs_manual": False,
            "title": clip(title, 200), "author": "", "publish_date": publish_date,
            "description": clip(desc, 600), "content": content,
            "content_len": len(content),
            "degraded": content and len(content) < 300}
