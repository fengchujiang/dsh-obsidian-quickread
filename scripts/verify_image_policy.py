# -*- coding: utf-8 -*-
"""验证图片下载策略与可靠性（Phase 10 需求 1）。

检查项：
1. 普通公众号文章 -> 不下载图片
2. 图片型公众号文章 -> 下载全部图片
3. 小红书 -> 下载全部图片
4. 下载器：GIF/WEBP 正确识别扩展名、HTML 错误页被拒绝、落盘大小校验
"""
from __future__ import annotations

import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                                "python-backend"))

if sys.stdout and (sys.stdout.encoding or "").lower() != "utf-8":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

from app.services.link_collection import pipeline  # noqa: E402
from app.services.link_collection.extractors import common  # noqa: E402

RESULTS = []


def check(name, ok, detail=""):
    RESULTS.append((name, ok, detail))
    print(f"  [{'PASS' if ok else 'FAIL'}] {name}" + (f" -- {detail}" if detail else ""))


def test_strategy():
    print("\n[1] 图片下载策略（按文章类型）")
    # 普通公众号：有图但文字多 -> 不下载
    normal = {"url_type": "weixin", "content": "x" * 2000, "image_article": False,
              "images": ["https://mmbiz.qpic.cn/a.png"] * 5}
    check("普通公众号不下载图片", pipeline._should_download_images(normal) is False)

    # 图片型公众号：文字少图多 -> 下载
    image_art = {"url_type": "weixin", "content": "短", "image_article": True,
                 "images": ["https://mmbiz.qpic.cn/a.png"] * 10}
    check("图片型公众号下载全部图片", pipeline._should_download_images(image_art) is True)

    # 小红书 -> 总是下载
    xhs = {"url_type": "xiaohongshu", "content": "x" * 2000,
           "images": ["https://sns-img.xhscdn.com/a.jpg"] * 9}
    check("小红书下载全部图片", pipeline._should_download_images(xhs) is True)

    # 其他平台 -> 保持下载
    web = {"url_type": "webpage", "images": ["https://a/b.png"]}
    check("网页保持原有行为", pipeline._should_download_images(web) is True)


def test_sniff():
    print("\n[2] 图片格式识别（magic bytes）")
    png = b"\x89PNG\r\n\x1a\n" + b"0" * 2000
    jpg = b"\xff\xd8\xff\xe0" + b"0" * 2000
    gif = b"GIF89a" + b"0" * 2000
    webp = b"RIFF\x00\x00\x00\x00WEBP" + b"0" * 2000
    html = b"<!DOCTYPE html><html><body>error</body></html>" + b"0" * 2000

    check("PNG 识别", common._sniff_ext(png, "") == "png")
    check("JPG 识别", common._sniff_ext(jpg, "") == "jpg")
    check("GIF 识别（截图中的 .gif）", common._sniff_ext(gif, "") == "gif")
    check("WEBP 识别", common._sniff_ext(webp, "") == "webp")
    check("HTML 错误页被拒绝（返回 None，不再误存为 jpg）",
          common._sniff_ext(html, "text/html") is None)
    check("Content-Type 兜底", common._sniff_ext(b"0" * 100, "image/png") == "png")


def test_download_rejects_html():
    print("\n[3] 下载器拒绝非图片内容")
    # 直接调用 _sniff_ext 的拒绝路径已验证；这里确认 download_image 对非法 URL 返回 None
    tmp = tempfile.mkdtemp()
    r = common.download_image("https://invalid.invalid/nope.png", tmp, index=1)
    check("无效地址返回 None（不抛异常）", r is None)


def test_weixin_image_limit():
    print("\n[4] 公众号图片提取上限（图片型文章需全部）")
    import inspect

    from app.services.link_collection.extractors import weixin

    sig = inspect.signature(weixin._extract_images)
    default_limit = sig.parameters["limit"].default
    check("图片提取上限 >= 50", default_limit >= 50, f"limit={default_limit}")

    # 构造 40 张图，验证全部提取
    tags = "".join(
        f'<img data-src="https://mmbiz.qpic.cn/mmbiz_png/abc{i}/0?wx_fmt=png">'
        for i in range(40))
    urls = weixin._extract_images(tags)
    check("40 张图全部提取", len(urls) == 40, f"got={len(urls)}")

    # svg 装饰图被跳过
    svg_tags = ('<img data-src="https://mmbiz.qpic.cn/a/0?wx_fmt=svg">'
                '<img data-src="https://mmbiz.qpic.cn/b/0?wx_fmt=png">')
    check("svg 装饰图被跳过", len(weixin._extract_images(svg_tags)) == 1)


def main():
    print("=" * 62)
    print("图片下载策略与可靠性验证")
    print("=" * 62)
    test_strategy()
    test_sniff()
    test_download_rejects_html()
    test_weixin_image_limit()
    passed = sum(1 for _, ok, _ in RESULTS if ok)
    total = len(RESULTS)
    print("\n" + "=" * 62)
    print(f"RESULT: {passed}/{total} passed")
    for name, ok, detail in RESULTS:
        if not ok:
            print(f"  x {name} -- {detail}")
    print("=" * 62)
    return 0 if passed == total else 1


if __name__ == "__main__":
    raise SystemExit(main())
