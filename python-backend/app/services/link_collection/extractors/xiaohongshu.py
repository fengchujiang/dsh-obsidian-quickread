# -*- coding: utf-8 -*-
"""小红书笔记抽取（混合路线）：
requests SSR 优先（Cookie+UA 一致）→ 被风控时 Playwright 渲染兜底（B2）。
支持图文笔记（imageList）；视频笔记降级链接卡片。"""
import html as htmllib
import json
import os
import re
import sys
import time
import urllib.request

from .common import clip  # noqa: E402

_DEFAULT_UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
               "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36")


def _state_file():
    """登录态 storage_state（新项目存放在后端 data 目录）。"""
    from ...legacy_bridge import state_file

    return state_file("xhs_storage_state.json")


def _load_cfg():
    from ...legacy_bridge import load_config

    return load_config()


def _load_cookie():
    return (_load_cfg().get("xiaohongshu_cookie") or "").strip()


def _load_ua():
    return (_load_cfg().get("xiaohongshu_ua") or "").strip() or _DEFAULT_UA


def _resolve(url, cookie, ua):
    """xhslink 短链跟随重定向。"""
    if "xhslink.com" in url:
        req = urllib.request.Request(url, headers={"User-Agent": ua, "Cookie": cookie})
        with urllib.request.urlopen(req, timeout=30) as r:
            url = r.geturl()
    return url


def _note_id(url):
    m = (re.search(r"/(?:explore|discovery/item)/([0-9a-f]{24})", url)
         or re.search(r"/search_result/([0-9a-f]{24})", url))
    return m.group(1) if m else None


def _get(url, cookie, ua):
    req = urllib.request.Request(url, headers={
        "User-Agent": ua, "Cookie": cookie,
        "Accept": "text/html,application/xhtml+xml",
        "Accept-Language": "zh-CN,zh;q=0.9",
        "Referer": "https://www.xiaohongshu.com/"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read().decode("utf-8", "replace")


def _extract_state(html):
    """从 HTML 提取 __INITIAL_STATE__（JS undefined → null）。"""
    m = re.search(r"window\.__INITIAL_STATE__\s*=\s*(\{.*?\})</script>", html, re.S)
    if not m:
        return None
    try:
        return json.loads(re.sub(r"\bundefined\b", "null", m.group(1)))
    except json.JSONDecodeError:
        return None


def _find_note(state, nid):
    """从 __INITIAL_STATE__ 定位笔记数据。返回 note dict 或 None。"""
    if not state:
        return None
    note_map = ((state.get("note") or {}).get("noteDetailMap")) or {}
    entry = note_map.get(nid) or (next(iter(note_map.values())) if note_map else None)
    note = (entry or {}).get("note") or {}
    return note or None


def _render_fallback(url, ua):
    """B2 兜底：Playwright 真实渲染笔记页（storage_state 登录态）。
    页面水合时会用自己上下文里的签名函数拉数据并填进 __INITIAL_STATE__，
    因此无需自行实现 x-s/x-t 签名。等数据到位后读渲染后 HTML。

    登录态以 DPAPI 密文存储（state_store），此处解密到临时文件供 Playwright 使用，
    用完立即删除（不留下明文 cookie 文件）。"""
    from ...state_store import cleanup, materialize

    tmp_state = None
    try:
        from playwright.sync_api import sync_playwright

        tmp_state = materialize("xhs_storage_state.json")
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            kwargs = {}
            if tmp_state:
                kwargs["storage_state"] = tmp_state
            ctx = browser.new_context(user_agent=ua, **kwargs)
            page = ctx.new_page()
            page.goto(url, wait_until="domcontentloaded", timeout=45000)
            nid = _note_id(url) or ""
            for _ in range(15):  # 最多等 15 秒水合
                ready = page.evaluate(
                    """(id) => {
                        const s = window.__INITIAL_STATE__;
                        if (!s || !s.note) return false;
                        const e = (s.note.noteDetailMap || {})[id];
                        if (!e || !e.note) return false;
                        const n = e.note;
                        return !!(n.title || n.desc) && Array.isArray(n.imageList) &&
                               (n.imageList.length > 0 || n.type === 'video');
                    }""", nid)
                if ready:
                    break
                page.wait_for_timeout(1000)
            html = page.content()
            browser.close()
            return html
    except Exception:
        return None
    finally:
        cleanup(tmp_state)


def _build_result(note, url):
    if note.get("type") == "video":
        return {"url_type": "xiaohongshu", "url": url, "needs_manual": True,
                "title": clip(htmllib.unescape(str(note.get("title") or "")), 200),
                "author": clip((note.get("user") or {}).get("nickname") or "", 100),
                "publish_date": "", "content": "", "content_len": 0,
                "images": [], "image_article": False,
                "article_kind": "video",
                "reason": "小红书视频笔记暂不支持（本期仅图文），已存为链接卡片"}

    title = htmllib.unescape(str(note.get("title") or "")).strip()
    desc = htmllib.unescape(str(note.get("desc") or "")).strip()
    ts = note.get("time")
    publish_date = time.strftime("%Y-%m-%d", time.localtime(ts / 1000)) if ts else ""
    images = []
    for img in note.get("imageList") or []:
        # url 字段常为空，实际地址在 infoList（多尺寸，取最后一个=最大图）
        u = img.get("url") or ""
        if not u:
            infos = img.get("infoList") or []
            u = next((i.get("url") for i in reversed(infos) if i.get("url")), "")
        if u:
            images.append(u)
    return {"url_type": "xiaohongshu", "url": url, "needs_manual": False,
            "title": clip(title, 200),
            "author": clip((note.get("user") or {}).get("nickname") or "", 100),
            "publish_date": publish_date, "content": desc[:20000],
            "content_len": len(desc), "images": images,
            # 小红书以图为主 → 恒按「图片型」处理，图片即内容（用户规格：全部下载）
            "image_article": bool(images),
            "article_kind": "picture",
            "kind_reason": "xiaohongshu(图片即内容)"}


def fetch(url, max_content=20000):
    cfg = _load_cfg()
    cookie = (cfg.get("xiaohongshu_cookie") or "").strip()
    ua = _load_ua()

    url = _resolve(url, cookie, ua)
    nid = _note_id(url)
    if not nid:
        raise ValueError(f"无法解析小红书笔记 ID: {url}")

    # 快路径：requests SSR（保留完整 URL，新版小红书要求 xsec_token）
    state = _extract_state(_get(url, cookie, ua))
    note = _find_note(state, nid) if state else None

    # 慢路径 B2：登录态下笔记数据也走签名 XHR 水合（SSR 是空壳），
    # 用 Playwright 真实渲染，等页面自己把数据填进 __INITIAL_STATE__
    if note is None:
        html2 = _render_fallback(url, ua)
        note = _find_note(_extract_state(html2), nid) if html2 else None

    if note is None:
        return {"url_type": "xiaohongshu", "url": url, "needs_manual": True,
                "title": "", "author": "", "publish_date": "", "content": "",
                "content_len": 0, "images": [], "image_article": False,
                "reason": "无法获取笔记数据：请双击「小红书扫码登录.bat」刷新登录态后重试"}
    return _build_result(note, url)
