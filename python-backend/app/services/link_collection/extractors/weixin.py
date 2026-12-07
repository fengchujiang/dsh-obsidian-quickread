# -*- coding: utf-8 -*-
"""微信公众号文章抽取：标题/作者/发布时间/正文文本 + 图片。

## 微信有两类完全不同的文章页面（0.21.0 实测确认）

| | 普通图文 | **图片消息（图片推文 / 小绿书）** |
|---|---|---|
| `_g.appmsg_type` | `9` | **`10002`** |
| `window.item_show_type` | 无（cfg 里是 `0`） | **`8`** |
| `<div id="js_content">` | **有**（正文容器） | **无** |
| 正文文本位置 | `js_content` 内 | `og:description` / `content_noencode` |
| 正文图片位置 | `<img data-src>` 标签 | **`picture_page_info_list[].cdn_url`**（JS 数组） |
| 轮播容器 | 无 | `share_media_swiper_content` / `img_list` |

**判别必须用服务端字段，不能用「文字少+图多」这类启发式**（用户反馈误判的根因）。

## 关键坑

1. 图片推文**没有 `js_content`** —— 基于它的抽取会得到空正文；
2. 图片推文的正文图**不在 `<img>` 标签里** —— 只数 `<img>` 会漏掉全部正文图，
   却把 `res.wx.qq.com/.../pic_blank.gif` 这类**占位图**当成内容图；
3. 因此本模块：
   - `_detect_image_article()` 用 `appmsg_type`/`item_show_type` 优先判别；
   - `_extract_picture_images()` 从 `picture_page_info_list` 取全部正文图；
   - `_extract_images()` 收紧为**只接受 mmbiz.qpic.cn 内容图**，剔除占位/装饰图。
"""
import html as htmllib
import re
import time
from urllib.parse import urlparse, parse_qs

from .common import http_text, clip

# ---- 图片消息的服务端标识 ----
# 仅收录**实测确认**的值（普通图文分别为 appmsg_type="9" / item_show_type="0"）。
# 遇到新变体时由 `_detect_image_article` 的「结构兜底」接管，不要凭猜测往这里加值。
_PICTURE_APPMG_TYPES = {"10002"}
_PICTURE_SHOW_TYPES = {"8"}

# 正文图片的合法 CDN（占位图/装饰图在 res.wx.qq.com，必须排除）
_CONTENT_IMG_HOSTS = ("mmbiz.qpic.cn", "mmbiz.qlogo.cn")
# 明确的占位/装饰图特征
_DECOR_IMG_HINTS = ("blank.gif", "pic_blank", "wx_fmt=svg", "wx_fmt=mmbiz",
                    "mmbizappmsg", "res.wx.qq.com")


def _strip_tags(html):
    if not html:
        return ""
    html = re.sub(r"<(script|style)[^>]*>.*?</\1>", " ", html, flags=re.S | re.I)
    html = re.sub(r"<br\s*/?>|</p>|</section>|</h\d>|</li>|</blockquote>", "\n",
                  html, flags=re.I)
    text = re.sub(r"<[^>]+>", "", html)
    text = htmllib.unescape(text)
    text = text.replace("\u200b", "").replace("\xa0", " ")
    text = re.sub(r"[ \t\u3000]+", " ", text)
    text = re.sub(r"\n\s*\n+", "\n\n", text)
    return text.strip()


def _extract_content(html, max_content):
    """定位 js_content 起点 → 取到其后最近的 <script 为止（位置切分，非正则跨分支）。"""
    m = re.search(r'<div[^>]*id="js_content"[^>]*>', html, re.I)
    if not m:
        return ""
    start = m.end()
    end = html.find("<script", start)
    if end == -1 or end - start > 300000:
        end = min(start + 300000, len(html))
    return _strip_tags(html[start:end])[:max_content]


def _is_content_image(url: str) -> bool:
    """是否正文内容图（排除占位图/装饰图/UI 资源）。"""
    u = (url or "").strip()
    if not u:
        return False
    low = u.lower()
    if any(h in low for h in _DECOR_IMG_HINTS):
        return False
    return any(h in low for h in _CONTENT_IMG_HOSTS)


def _extract_images(html, limit=60):
    """**普通图文**的正文图片：从 `<img>` 标签取（按文章顺序去重）。

    data-src 优先于 src（微信懒加载）。只接受 mmbiz.qpic.cn 内容图 ——
    早期实现用 `"mmbiz" in tag` 判断，会把 `res.wx.qq.com/mmbizappmsg/.../pic_blank.gif`
    这类 UI 占位图当成正文图（实测普通/图片推文都能命中）。
    """
    urls, seen = [], set()
    for m in re.finditer(r"<img[^>]+>", html, re.I):
        tag = m.group(0)
        m2 = re.search(r'data-src="([^"]+)"', tag) or re.search(r'\bsrc="([^"]+)"', tag)
        if not m2:
            continue
        src = htmllib.unescape(m2.group(1)).replace("&amp;", "&")
        if not _is_content_image(src) or src in seen:
            continue
        seen.add(src)
        urls.append(src)
        if len(urls) >= limit:
            break
    return urls


def _slice_js_array(text: str, start_bracket: int) -> str:
    """从 `[` 位置起，按括号配平切出完整 JS 数组（跳过字符串字面量内的括号）。"""
    depth = 0
    i = start_bracket
    quote = None
    n = len(text)
    while i < n:
        ch = text[i]
        if quote:
            if ch == "\\":
                i += 2
                continue
            if ch == quote:
                quote = None
        else:
            if ch in "'\"":
                quote = ch
            elif ch in "[{":
                depth += 1
            elif ch in "]}":
                depth -= 1
                if depth == 0:
                    return text[start_bracket:i + 1]
        i += 1
    return text[start_bracket:]


def _unescape_js_text(s: str) -> str:
    """还原 JS 字符串里的转义：`\\x0a`→换行、`\\x26lt;`→`<` 等。"""
    if not s:
        return ""
    out = s
    # \\x26 = &，微信把 HTML 实体二次转义成了 \x26xx; 形式
    # 注意必须是**捕获组**（早期误写成 (?:...) 非捕获组 → 调用 group(1) 抛 IndexError）
    out = re.sub(r"\\x26(amp|lt|gt|quot|nbsp|apos);",
                 lambda m: {"amp": "&", "lt": "<", "gt": ">",
                            "quot": '"', "nbsp": " ", "apos": "'"}[m.group(1)],
                 out)
    out = out.replace("\\x0a", "\n").replace("\\x0d", "\r")
    out = out.replace("\\n", "\n").replace("\\t", " ").replace("\\/", "/")
    out = out.replace("\\x26", "&")
    out = htmllib.unescape(out)
    out = re.sub(r"[ \t\u3000]+", " ", out)
    out = re.sub(r"\n{3,}", "\n\n", out)
    return out.strip()


def _g_str(html: str, name: str):
    """读 `_g.<name> = "..."`（服务端下发的全局配置，最可靠）。"""
    m = re.search(rf'_g\.{name}\s*=\s*"([^"]*)"', html)
    return m.group(1) if m else None


def _window_str(html: str, name: str):
    """读 `window.<name> = '...' | "..."`。"""
    for pat in (rf"window\.{name}\s*=\s*'([^']*)'", rf'window\.{name}\s*=\s*"([^"]*)"'):
        m = re.search(pat, html)
        if m:
            return m.group(1)
    return None


def _detect_image_article(html: str) -> tuple[bool, str]:
    """判别是否微信「图片消息」（图片推文）。

    返回 (is_image_article, reason)。**优先服务端字段，其次页面结构**，
    不使用「文字长度 < N」这类启发式（那是误判根因）。
    """
    appmsg = _g_str(html, "appmsg_type")
    if appmsg and appmsg in _PICTURE_APPMG_TYPES:
        return True, f"appmsg_type={appmsg}"

    show = _window_str(html, "item_show_type")
    if show is not None and show in _PICTURE_SHOW_TYPES:
        return True, f"item_show_type={show}"
    real_show = _window_str(html, "real_item_show_type")
    if real_show is not None and real_show in _PICTURE_SHOW_TYPES:
        return True, f"real_item_show_type={real_show}"

    # 结构兜底：没有正文容器，但有图片轮播容器 → 图片消息
    has_js_content = bool(re.search(r'<div[^>]*id="js_content"', html, re.I))
    has_swiper = bool(re.search(r"share_media_swiper|img_list_indicator|"
                                r'id="img_list"', html, re.I))
    if not has_js_content and has_swiper:
        return True, "no-js_content+swiper"

    return False, (f"normal(appmsg_type={appmsg}, item_show_type={show}, "
                   f"js_content={has_js_content})")


def _extract_picture_images(html: str, limit=60) -> list[str]:
    """**图片消息**的正文图片：从 `picture_page_info_list[].cdn_url` 取全部。

    为什么不能用 `<img>`：图片消息的图由 JS 渲染，静态 HTML 里只有占位 gif，
    真正的 24 张正文图全在这个 JS 数组里（实测）。
    """
    m = re.search(r"picture_page_info_list\s*:\s*\[", html)
    if not m:
        return []
    block = _slice_js_array(html, m.end() - 1)

    urls, seen = [], set()
    for m2 in re.finditer(r"cdn_url\s*:\s*'([^']*)'", block):
        raw = m2.group(1)
        u = raw.replace("\\x26amp;", "&").replace("\\x26", "&").replace("&amp;", "&")
        if not _is_content_image(u) or u in seen:
            continue
        seen.add(u)
        urls.append(u)
        if len(urls) >= limit:
            break
    return urls


def fetch(url, max_content=40000):
    html = http_text(url, referer="https://mp.weixin.qq.com/")

    # 验证/风控页检测：微信风控页是小页面；真实文章通常 >100KB 且正文在头部样板之后，
    # 限定小页面范围可避免正文提及"操作频繁/环境异常"时误判
    small = html[:60000]
    is_verify = ((("环境异常" in small) or ("操作频繁" in small))
                 and len(html) < 50000) \
        or ("完成验证" in small and "验证" in small)
    if is_verify:
        return {"url_type": "weixin", "url": url, "needs_manual": True,
                "title": "", "author": "", "publish_date": "",
                "content": "", "content_len": 0,
                "reason": "微信返回验证页：请在浏览器打开该链接，若能正常显示，"
                          "说明是接口风控，稍后重试或复制正文发我处理"}

    m = re.search(r'<meta property="og:title" content="([^"]*)"', html)
    title = htmllib.unescape(m.group(1)).strip() if m else ""
    if not title:
        # 图片消息的标题在 JS 变量里
        title = _unescape_js_text(_window_str(html, "msg_title") or "")
    if not title:
        m = re.search(r'<h1[^>]*id="activity-name"[^>]*>(.*?)</h1>', html, re.S)
        title = _strip_tags(m.group(1)) if m else ""

    author = ""
    m = re.search(r'<meta property="og:article:author" content="([^"]*)"', html)
    if m:
        author = htmllib.unescape(m.group(1)).strip()
    if not author:
        m = re.search(r'<a[^>]*id="js_name"[^>]*>(.*?)</a>', html, re.S)
        if m:
            author = _strip_tags(m.group(1) or "")
    if not author:
        m = re.search(r'var nickname\s*=\s*"([^"]*)"', html)
        if m:
            author = htmllib.unescape(m.group(1)).strip()
    if not author:
        q = parse_qs(urlparse(url).query)
        author = q.get("__biz", [""])[0] and "公众号" or ""

    # 发布时间：create_time 是 unix 秒级时间戳
    publish_date = ""
    m = re.search(r'var create_time = "(\d+)"', html)
    if m:
        publish_date = time.strftime("%Y-%m-%d", time.localtime(int(m.group(1))))
    if not publish_date:
        m = re.search(r"create_time\s*:\s*'([\d:\- ]{10,})'", html)
        if m:
            publish_date = m.group(1).strip()[:10]
    if not publish_date:
        m = re.search(r'<em[^>]*id="publish_time"[^>]*>\s*([^<]+?)\s*<', html)
        publish_date = m.group(1).strip()[:10] if m else ""

    # ---------------- 类型判别（服务端字段优先）----------------
    is_picture, reason = _detect_image_article(html)

    # ---------------- 空页守卫（0.21.0）----------------
    # 微信风控有概率返回既非验证页（is_verify 检测不到）也非文章页的空壳页
    # （无 og:title、无 js_content、无图片消息标记）。此前会静默产出「未命名」笔记。
    # 现在明确判为 needs_manual，让用户知道需要重试。
    if not title and not is_picture:
        has_body = bool(re.search(r'<div[^>]*id="js_content"', html, re.I))
        has_any_img = bool(re.search(r'mmbiz\.qpic\.cn', html))
        if not has_body and not has_any_img:
            return {"url_type": "weixin", "url": url, "needs_manual": True,
                    "title": "", "author": "", "publish_date": "",
                    "content": "", "content_len": 0,
                    "reason": "微信返回了空页面（可能触发了轻度风控或页面未加载完成），"
                              "请稍后重试；若浏览器能正常打开该链接，"
                              "可复制正文粘贴到知识归纳卡处理"}

    if is_picture:
        # 图片消息：正文是 og:description / content_noencode（带 JS 转义），
        # 图片在 picture_page_info_list（不在 <img> 里）
        content = ""
        for field in ("content_noencode",):
            m = re.search(rf"{field}\s*:\s*'((?:[^'\\]|\\.)*)'", html)
            if m:
                content = _unescape_js_text(m.group(1))
                break
        if not content:
            m = re.search(r'<meta property="og:description" content="([^"]*)"', html)
            if m:
                content = _unescape_js_text(htmllib.unescape(m.group(1)))
        content = content[:max_content]

        images = _extract_picture_images(html)
        # 兜底：万一数组没解析到，退回 <img> 内容图
        if not images:
            images = _extract_images(html)
        return {"url_type": "weixin", "url": url, "needs_manual": False,
                "title": clip(title, 200), "author": clip(author, 100),
                "publish_date": publish_date,
                "content": content, "content_len": len(content),
                "images": images,
                "image_article": bool(images),
                "article_kind": "picture",
                "kind_reason": reason}

    # ---------------- 普通图文 ----------------
    content = _extract_content(html, max_content)
    if not content:  # 降级：og:description
        m = re.search(r'<meta property="og:description" content="([^"]*)"', html)
        content = htmllib.unescape(m.group(1)).strip() if m else ""

    images = _extract_images(html)
    return {"url_type": "weixin", "url": url, "needs_manual": False,
            "title": clip(title, 200), "author": clip(author, 100),
            "publish_date": publish_date,
            "content": content, "content_len": len(content),
            "images": images,
            "image_article": False,
            "article_kind": "normal",
            "kind_reason": reason}
