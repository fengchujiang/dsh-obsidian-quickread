# -*- coding: utf-8 -*-
"""B站视频抽取器：元信息 / 章节 / 弹幕分桶 / 热评 / （可选cookie）字幕与官方AI总结。
逻辑源自工作区 bili_fetch/ 已验证代码（wbi 签名、player/wbi/v2、reply/main、dm/list.so）。"""
import hashlib
import json
import re
import time
import urllib.parse
import urllib.request
import zlib
from collections import Counter, defaultdict

from .common import UA, http_get, http_text, get_json, clip

MIXIN_KEY_ENC_TAB = [
    46, 47, 18, 2, 53, 8, 23, 32, 15, 50, 10, 31, 58, 3, 45, 35, 27, 43, 5, 49,
    33, 9, 42, 19, 29, 28, 14, 39, 12, 38, 41, 13, 37, 48, 7, 16, 24, 55, 40,
    61, 26, 17, 0, 1, 60, 51, 30, 4, 22, 25, 54, 21, 56, 59, 6, 63, 57, 62, 11,
    36, 20, 34, 44, 52,
]

OUT_CAPS = {
    "desc": 1500, "transcript": 12000, "danmaku_stream": 6000,
    "comment": 200, "tags": 20, "chapters": 40, "comments": 15,
}


def _mixin_key(orig):
    return "".join(orig[i] for i in MIXIN_KEY_ENC_TAB)[:32]


def _wbi(params, img_key, sub_key):
    mixin = _mixin_key(img_key + sub_key)
    params["wts"] = round(time.time())
    params = dict(sorted(params.items()))
    params = {k: "".join(c for c in str(v) if c not in "!'()*")
              for k, v in params.items()}
    query = urllib.parse.urlencode(params)
    w_rid = hashlib.md5((query + mixin).encode()).hexdigest()
    return query + "&w_rid=" + w_rid


def resolve_url(url):
    """b23.tv 短链跟随重定向解析为最终视频页 URL。"""
    if "b23.tv" in urllib.parse.urlparse(url).netloc:
        req = urllib.request.Request(url, headers={"User-Agent": UA})
        with urllib.request.urlopen(req, timeout=20) as resp:
            url = resp.geturl()
    return url


def parse_video_id(url):
    """从 URL 提取 (bvid 或 aid, page_no)。"""
    m = re.search(r"/video/(BV[\w]+|av\d+)", url, re.I)
    if not m:
        return None, 1
    token = m.group(1)
    q = urllib.parse.parse_qs(urllib.parse.urlparse(url).query)
    page = int(q.get("p", ["1"])[0] or 1)
    if token.lower().startswith("av"):
        return ("aid", token[2:]), page
    return ("bvid", token), page


def _anon_cookie():
    """匿名指纹 buvid3/buvid4（实测可用）。"""
    try:
        d = get_json("https://api.bilibili.com/x/frontend/finger/spi")
        return f"buvid3={d['data']['b_3']}; buvid4={d['data']['b_4']}"
    except Exception:
        return ""


def _wbi_keys(cookie):
    nav = get_json("https://api.bilibili.com/x/web-interface/nav", cookie=cookie)
    img = nav["data"]["wbi_img"]["img_url"].split("/").pop().split(".")[0]
    sub = nav["data"]["wbi_img"]["sub_url"].split("/").pop().split(".")[0]
    return img, sub


def _danmaku(cid, bvid):
    """弹幕 XML → 按分钟分桶 + 高频词。返回 (stream_text, total, top_words)。
    dm/list.so 返回 raw-deflate 压缩流（实测 111KB→285KB），需先解压。
    弹幕只是辅助信号：接口失败时降级为空，不中断整体抓取。"""
    try:
        raw = http_get(f"https://api.bilibili.com/x/v1/dm/list.so?oid={cid}",
                       referer=f"https://www.bilibili.com/video/{bvid}/")
    except Exception:
        return "", 0, []
    text = None
    for wbits in (-15, 15, 47):
        try:
            text = zlib.decompress(raw, wbits).decode("utf-8", "replace")
            break
        except Exception:
            continue
    if text is None:
        text = raw.decode("utf-8", "replace")
    items = re.findall(r'<d p="([^"]+)">([^<]*)</d>', text)
    buckets, all_dm = defaultdict(list), []
    for p, content in items:
        try:
            stime = float(p.split(",")[0])
        except ValueError:
            continue
        content = content.strip()
        if content:
            buckets[int(stime // 60)].append((stime, content))
            all_dm.append(content)
    lines = []
    for minute in sorted(buckets):
        seg = " | ".join(f"[{t:.0f}s]{c}" for t, c in buckets[minute][:12])
        lines.append(f"--- {minute // 60}:{minute % 60:02d} --- {seg}")
    stream = "\n".join(lines)[:OUT_CAPS["danmaku_stream"]]
    top = [w for w, _ in Counter(all_dm).most_common(30)]
    return stream, len(all_dm), top


def _comments(aid, cookie, img_key="", sub_key="", sessdata=""):
    """热评多路径：
    - 有 SESSDATA：wbi/main 正确签名（实测匿名即使签名也 -403，登录后可用）→ top15
    - 匿名：旧端点 x/v2/reply（实测仅 3 条热门）+ reply/main 的置顶评论
    """
    referer = "https://www.bilibili.com/video/"
    out, seen = [], set()

    def push(r, pinned=False):
        msg = clip((r.get("content") or {}).get("message", ""), OUT_CAPS["comment"])
        if msg and msg not in seen:
            seen.add(msg)
            out.append({"user": r.get("member", {}).get("uname", "?"),
                        "likes": r.get("like", 0), "text": msg,
                        "pinned": pinned})

    if sessdata and img_key and sub_key:
        try:
            q = _wbi({"oid": aid, "type": "1", "mode": "3", "next": "0",
                      "pagination_str": json.dumps({"offset": ""})},
                     img_key, sub_key)
            d = get_json("https://api.bilibili.com/x/v2/reply/wbi/main?" + q,
                         referer=referer, cookie=cookie)
            for r in sorted((d.get("data") or {}).get("replies") or [],
                            key=lambda x: x.get("like", 0), reverse=True):
                push(r)
        except Exception:
            pass

    if len(out) < OUT_CAPS["comments"]:  # 匿名路径
        try:
            d = get_json("https://api.bilibili.com/x/v2/reply/main?"
                         + urllib.parse.urlencode({"oid": aid, "type": "1",
                                                   "mode": "3", "next": "0"}),
                         referer=referer, cookie=cookie)
            for r in (d.get("data") or {}).get("top_replies") or []:
                push(r, pinned=True)
        except Exception:
            pass
        try:
            d = get_json("https://api.bilibili.com/x/v2/reply?"
                         + urllib.parse.urlencode({"type": "1", "oid": aid,
                                                   "pn": "1", "ps": "20",
                                                   "sort": "2"}),
                         referer=referer, cookie=cookie)
            for r in sorted((d.get("data") or {}).get("replies") or [],
                            key=lambda x: x.get("like", 0), reverse=True):
                push(r)
        except Exception:
            pass

    return out[:OUT_CAPS["comments"]]


def _ai_conclusion(aid, cid, bvid, up_mid, img_key, sub_key, cookie_full):
    """官方 AI 总结（需登录，实测 -101；有 cookie 才调用）。"""
    if not cookie_full:
        return None
    try:
        q = _wbi({"aid": aid, "cid": cid, "bvid": bvid, "up_mid": up_mid},
                 img_key, sub_key)
        d = get_json("https://api.bilibili.com/x/web-interface/view/conclusion/get?" + q)
        mr = (d.get("data") or {}).get("model_result") or {}
        return {"summary": clip(mr.get("summary"), 2000),
                "outline": mr.get("outline") or []} if mr.get("summary") else None
    except Exception:
        return None


def fetch(url, sessdata="", max_transcript=12000):
    url = resolve_url(url)
    ids, page = parse_video_id(url)
    if not ids:
        raise ValueError(f"无法从 URL 解析出视频 ID: {url}")
    kind, vid = ids
    cookie = _anon_cookie()
    cookie_full = f"{cookie}; SESSDATA={sessdata}" if sessdata else cookie

    view = get_json("https://api.bilibili.com/x/web-interface/view?" +
                    urllib.parse.urlencode({kind: vid}), cookie=cookie)
    if view.get("code") != 0:
        raise RuntimeError(f"B站 view 接口失败: {view.get('code')} {view.get('message')}")
    vd = view["data"]
    bvid, aid = vd["bvid"], str(vd["aid"])
    pages = vd.get("pages") or []
    pg = pages[page - 1] if page <= len(pages) else pages[0] if pages else {}
    cid, part_title = str(pg.get("cid", vd.get("cid", ""))), pg.get("part", "")
    up_mid = str((vd.get("owner") or {}).get("mid", ""))
    # URL 规范化：剥掉 spm_id_from/vd_source 等跟踪参数，统一为规范链接
    # （否则同一视频换个分享参数会被判成两条不同链接）
    url = f"https://www.bilibili.com/video/{bvid}/"
    if page > 1:
        url += f"?p={page}"

    # 标签（匿名一般可用，失败忽略）
    tags = []
    try:
        tg = get_json("https://api.bilibili.com/x/tag/archive/tags?" +
                      urllib.parse.urlencode({"bvid": bvid}), cookie=cookie)
        tags = [t.get("tag_name", "") for t in (tg.get("data") or [])
                if t.get("tag_name")][:OUT_CAPS["tags"]]
    except Exception:
        pass

    # wbi 签名接口：章节(view_points) + 字幕状态
    chapters, sub_state = [], {"available": False, "need_login": None}
    img_key = sub_key = None
    try:
        img_key, sub_key = _wbi_keys(cookie)
        q = _wbi({"aid": aid, "cid": cid, "bvid": bvid}, img_key, sub_key)
        player = get_json("https://api.bilibili.com/x/player/wbi/v2?" + q,
                          cookie=cookie_full)
        sub = (player.get("data") or {}).get("subtitle", {})
        sub_state["need_login"] = sub.get("need_login_subtitle")
        sub_state["available"] = bool(sub.get("subtitles"))
        for vp in (player.get("data") or {}).get("view_points") or []:
            chapters.append({"from": vp.get("from"), "to": vp.get("to"),
                             "content": vp.get("content", "")})
    except Exception:
        pass

    transcript = None
    if img_key and sub_state["available"] and sessdata:
        try:
            subs = ((player.get("data") or {}).get("subtitle") or {}).get("subtitles") or []
            surl = subs[0].get("subtitle_url", "")
            if surl.startswith("//"):
                surl = "https:" + surl
            sd = get_json(surl, cookie=cookie_full)
            body = sd.get("body") or []
            transcript = "\n".join(
                f"[{int(b.get('from', 0))}s]{b.get('content', '').strip()}"
                for b in body if b.get("content"))[:max_transcript]
        except Exception:
            transcript = None

    dm_stream, dm_total, dm_top = _danmaku(cid, bvid)
    comments = _comments(aid, cookie, img_key or "", sub_key or "", sessdata)
    ai_summary = _ai_conclusion(aid, cid, bvid, up_mid, img_key or "", sub_key or "",
                                cookie_full)

    chapter_lines = [f"{int(c['from'] // 60):02d}:{int(c['from'] % 60):02d} "
                     f"{c['content']}" for c in chapters[:OUT_CAPS["chapters"]]]

    return {
        "url_type": "bilibili",
        "url": url,
        "bvid": bvid, "aid": aid, "cid": cid,
        "title": clip(vd.get("title"), 200),
        "author": (vd.get("owner") or {}).get("name", ""),
        "publish_date": time.strftime("%Y-%m-%d",
                                      time.localtime(vd.get("pubdate", 0))),
        "duration_sec": vd.get("duration", 0),
        "part": clip(part_title, 100) if len(pages) > 1 else "",
        "page_no": page, "page_total": len(pages),
        "desc": clip(vd.get("desc"), OUT_CAPS["desc"]),
        "tags": tags,
        "chapters": chapter_lines,
        "danmaku": {"total": dm_total, "top_words": dm_top, "stream": dm_stream},
        "comments": comments,
        "subtitle": sub_state,
        "transcript": transcript,
        "ai_summary": ai_summary,
        "stats": {"view": vd.get("stat", {}).get("view"),
                  "like": vd.get("stat", {}).get("like"),
                  "favorite": vd.get("stat", {}).get("favorite")},
    }
