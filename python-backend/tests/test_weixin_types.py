# -*- coding: utf-8 -*-
"""微信图文类型判别专项测试（0.21.0）。

覆盖用户反馈的真实误判场景：
- 「图片推文」没有 js_content，正文图在 JS 数组里 → 必须判为图片型并取到全部图；
- 「普通推文」有 js_content，正文是文字 → 必须判为普通型且不下载图；
- 判别只能依赖服务端字段/页面结构，**不得依赖「文字长度 < N」启发式**。

fixture 按真实页面结构手工构造（离线，不联网）。
"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "python-backend"))

from app.services.link_collection.extractors import weixin  # noqa: E402
from app.services.link_collection import pipeline  # noqa: E402


# ---------------------------------------------------------------- fixtures

def _picture_article_html() -> str:
    """模拟「图片推文」：appmsg_type=10002、item_show_type=8、无 js_content。"""
    return """<!DOCTYPE html><html><head>
<meta property="og:title" content="Github近30天Top5视觉skill">
<meta property="og:description" content="AI现在做一个页面已经不难了\\x0a真正难的是：为什么它一眼AI味？\\x0a\\x0a我筛了近30天增长最快的视觉设计Skill">
</head><body>
<script>
_g.appmsg_type = "10002";
window.item_show_type = '8';
window.real_item_show_type = '8';
window.msg_title = window.title = 'Github近30天Top5视觉skill';
window.picture_page_info_list = ((window.cgiDataNew && window.cgiDataNew.picture_page_info_list) || []).slice(0, 20);
</script>
<div class="share_media_swiper_content"><div id="img_list" class="share_media"></div>
<div id="img_list_indicator_wrp"></div></div>
<div class="cgi-data">picture_page_info_list: [
  { cdn_url: 'https://mmbiz.qpic.cn/sz_mmbiz_png/AAA111/0?wx_fmt=png', width: '1086', height: '1448' },
  { cdn_url: 'https://mmbiz.qpic.cn/mmbiz_png/BBB222/0?wx_fmt=png', width: '900', height: '1200' },
  { cdn_url: '', width: '0', height: '0' },
  { cdn_url: 'http://320.wxapp.tc.qq.com/320/20304/stodownload?m=deadbeef\\x26amp;filekey=1' },
  { cdn_url: 'https://mmbiz.qpic.cn/sz_mmbiz_jpg/CCC333/0?wx_fmt=jpeg', width: '800', height: '600' },
  { cdn_url: 'https://mmbiz.qpic.cn/sz_mmbiz_png/AAA111/0?wx_fmt=png', width: '1086', height: '1448' },
]
</div>
<img src="https://res.wx.qq.com/mmbizappmsg/zh_CN/images/pic/pic_blank.gif">
<img src="http://mmbiz.qpic.cn/sz_mmbiz_png/COVER999/0?wx_fmt=png">
</body></html>"""


def _normal_article_html() -> str:
    """模拟「普通推文」：appmsg_type=9、有 js_content、图片在 <img>。"""
    return """<!DOCTYPE html><html><head>
<meta property="og:title" content="你也能造一个DeepSeek了">
<meta property="og:article:author" content="彭彭">
<meta property="og:description" content="拥有一个属于自己的专属 DeepSeek">
</head><body>
<script>
_g.appmsg_type = "9";
var create_time = "1763683200";
</script>
<div id="js_content" class="rich_media_content">
  <p>最近很多朋友正跟 DeepSeek 聊到灵感爆发，屏幕突然弹出「额度已达上限」。</p>
  <p>但先别急着吐槽，最近 DeepSeek 的大动作有点多，比如正式开放全家桶 API。</p>
  <p>哪怕你不是资深程序员，也能花极低的成本做出自己的专属助手。</p>
  <img data-src="https://mmbiz.qpic.cn/mmbiz_png/IMG001/0?wx_fmt=png">
  <p>第一步：先把 Key 配好，注意不要泄露。</p>
  <img data-src="https://mmbiz.qpic.cn/mmbiz_jpg/IMG002/0?wx_fmt=jpeg">
  <p>第二步：选择合适的模型与参数。</p>
</div>
<img src="https://res.wx.qq.com/mmbizappmsg/zh_CN/images/pic/pic_blank.gif">
</body></html>"""


# ------------------------------------------------- 1. 类型判别（核心）

def test_picture_article_detected_by_appmsg_type():
    is_pic, reason = weixin._detect_image_article(_picture_article_html())
    assert is_pic is True
    assert "appmsg_type=10002" in reason


def test_normal_article_not_picture():
    is_pic, reason = weixin._detect_image_article(_normal_article_html())
    assert is_pic is False
    assert "js_content=True" in reason


def test_appmsg_type_alone_is_enough_without_heuristics():
    """只有 appmsg_type=10002、正文很长，也必须判为图片型（旧启发式会误判）。"""
    html = ('<script>_g.appmsg_type = "10002";</script>'
            '<div id="js_content">' + "很长的正文" * 300 + "</div>")
    is_pic, reason = weixin._detect_image_article(html)
    assert is_pic is True, "不得因正文长而否定图片型"
    assert "10002" in reason


def test_item_show_type_fallback_when_appmsg_missing():
    html = ("<script>window.item_show_type = '8';</script>"
            '<div class="share_media_swiper_content"></div>')
    is_pic, reason = weixin._detect_image_article(html)
    assert is_pic is True
    assert "item_show_type=8" in reason


def test_structural_fallback_no_js_content_with_swiper():
    """无服务端字段时，用结构特征兜底：无 js_content + 有轮播容器 → 图片型。"""
    html = '<div class="share_media_swiper_content"><div class="img_list_indicator"></div></div>'
    is_pic, reason = weixin._detect_image_article(html)
    assert is_pic is True
    assert "no-js_content+swiper" in reason


def test_short_text_does_not_imply_picture_article():
    """旧启发式「文字少+图多」必须不再生效：短文本普通图文不能判为图片型。"""
    html = ('<script>_g.appmsg_type = "9";</script>'
            '<div id="js_content"><p>短</p>'
            '<img data-src="https://mmbiz.qpic.cn/a/0">'
            '<img data-src="https://mmbiz.qpic.cn/b/0">'
            '<img data-src="https://mmbiz.qpic.cn/c/0"></div>')
    is_pic, _ = weixin._detect_image_article(html)
    assert is_pic is False


# ------------------------------------------------- 2. 图片抽取

def test_picture_images_from_js_array():
    imgs = weixin._extract_picture_images(_picture_article_html())
    assert len(imgs) == 3, f"应取到 3 张唯一内容图，实际 {len(imgs)}: {imgs}"
    assert all("mmbiz.qpic.cn" in u for u in imgs)


def test_picture_images_exclude_video_and_empty():
    imgs = weixin._extract_picture_images(_picture_article_html())
    assert not any("wxapp.tc.qq.com" in u for u in imgs), "视频 URL 不得混入"
    assert not any(u.strip() == "" for u in imgs), "空 cdn_url 不得混入"


def test_picture_images_dedupe():
    imgs = weixin._extract_picture_images(_picture_article_html())
    assert len(imgs) == len(set(imgs))


def test_picture_images_empty_when_no_array():
    assert weixin._extract_picture_images("<html>nothing</html>") == []


def test_img_tag_extraction_rejects_placeholder():
    """`res.wx.qq.com/...pic_blank.gif` 含 "mmbiz" 字样，是最易漏掉的假图。"""
    imgs = weixin._extract_images(_normal_article_html())
    assert not any("blank" in u for u in imgs), "占位图不得混入"
    assert not any("res.wx.qq.com" in u for u in imgs)
    assert len(imgs) == 2, f"应取到 2 张正文图，实际 {imgs}"


def test_img_picture_article_only_placeholder_and_cover():
    """图片推文里 <img> 几乎没有正文图 —— 证明必须靠 JS 数组。"""
    tag_imgs = weixin._extract_images(_picture_article_html())
    array_imgs = weixin._extract_picture_images(_picture_article_html())
    assert len(array_imgs) > len(tag_imgs)


def test_is_content_image_rules():
    assert weixin._is_content_image("https://mmbiz.qpic.cn/a/0?wx_fmt=png")
    assert weixin._is_content_image("http://mmbiz.qlogo.cn/b/0")
    assert not weixin._is_content_image("https://res.wx.qq.com/mmbizappmsg/x/pic_blank.gif")
    assert not weixin._is_content_image("http://320.wxapp.tc.qq.com/320/x")
    assert not weixin._is_content_image("")
    assert not weixin._is_content_image("https://mmbiz.qpic.cn/a/0?wx_fmt=svg")


# ------------------------------------------------- 3. 文本/数组工具

def test_unescape_js_text():
    assert weixin._unescape_js_text("a\\x0ab") == "a\nb"
    assert weixin._unescape_js_text("\\x26lt;a\\x26gt;") == "<a>"
    assert weixin._unescape_js_text("\\x26amp;") == "&"
    assert weixin._unescape_js_text("") == ""


def test_slice_js_array_handles_nested_and_strings():
    """字符串里的括号不得影响配平（真实数据里 cdn_url 就含 `}` 之类字符）。"""
    text = "x: [{a: '[}]'}, {b: [1,2]}] tail"
    start = text.index("[")
    got = weixin._slice_js_array(text, start)
    assert got == "[{a: '[}]'}, {b: [1,2]}]"


def test_slice_js_array_stops_at_matching_close():
    """数组在正确的 `]` 处结束，不吞掉后续内容。"""
    text = "[{a: 1}], {b: 2}"
    assert weixin._slice_js_array(text, 0) == "[{a: 1}]"


def test_slice_js_array_unterminated_returns_rest():
    assert weixin._slice_js_array("[1, 2", 0).startswith("[1, 2")


# ------------------------------------------------- 4. 下载策略

def test_should_download_images_picture_true():
    assert pipeline._should_download_images(
        {"url_type": "weixin", "image_article": True}) is True


def test_should_download_images_normal_false():
    assert pipeline._should_download_images(
        {"url_type": "weixin", "image_article": False}) is False


def test_should_download_images_xiaohongshu_always_true():
    assert pipeline._should_download_images(
        {"url_type": "xiaohongshu", "image_article": False}) is True


def test_should_download_images_other_platforms_default_true():
    assert pipeline._should_download_images({"url_type": "bilibili"}) is True
    assert pipeline._should_download_images({}) is True


# ------------------------------------------------- 5. 配置默认值一致性

def test_legacy_bridge_defaults_match_settings_spec():
    """`_LEGACY_MAP` 的兜底值必须与 settings_spec 一致（曾出现 30 vs 60）。"""
    from app.services import legacy_bridge as lb
    from app.services import settings_spec as spec

    defaults = spec.default_map()
    mismatched = [
        (legacy, new, fallback, defaults[new])
        for legacy, (new, fallback) in lb._LEGACY_MAP.items()
        if new in defaults and defaults[new] != fallback
    ]
    assert not mismatched, f"默认值双重来源不一致：{mismatched}"


def test_max_images_default_is_60():
    from app.services import legacy_bridge as lb
    from app.services import settings_spec as spec

    assert spec.default_map()["links.max_images"] == 60
    assert lb._LEGACY_MAP["max_images"][1] == 60
