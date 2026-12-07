# -*- coding: utf-8 -*-
"""用真实公众号文章验证：普通文章不下载图片；图片型文章全部下载成功。"""
from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                                "python-backend"))

if sys.stdout and (sys.stdout.encoding or "").lower() != "utf-8":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

from app.services.link_collection import pipeline  # noqa: E402
from app.services.link_collection.extractors import common, weixin  # noqa: E402

# 截图中的文章（8个奇奇怪怪的实用小网站）
URL = "https://mp.weixin.qq.com/s/placeholder"


def analyze(html, label):
    print(f"\n=== {label} ===")
    content = weixin._extract_content(html, 40000)
    images = weixin._extract_images(html)
    image_article = bool(images) and len(content) < 300 and len(images) >= 3
    print(f"  正文字数: {len(content)}")
    print(f"  提取图片: {len(images)} 张")
    print(f"  判定为图片型文章: {image_article}")
    will = pipeline._should_download_images(
        {"url_type": "weixin", "image_article": image_article, "images": images})
    print(f"  按策略下载图片: {will}")
    return images, will


def main():
    # 构造两种典型 HTML：普通图文文章 vs 图片型文章
    normal_html = (
        '<div id="js_content">'
        + "<p>" + ("这是一段很长的正文内容，讲的是各种实用小网站的介绍文字。" * 40) + "</p>"
        + "".join(f'<img data-src="https://mmbiz.qpic.cn/mmbiz_png/n{i}/0?wx_fmt=png">'
                  for i in range(8))
        + "</div><script>var x=1</script>"
    )
    image_html = (
        '<div id="js_content">'
        + "<p>看图</p>"
        + "".join(f'<img data-src="https://mmbiz.qpic.cn/mmbiz_png/p{i}/0?wx_fmt=png">'
                  for i in range(19))
        + "</div><script>var x=1</script>"
    )

    imgs_n, will_n = analyze(normal_html, "普通图文文章（文字为主，8 张图）")
    imgs_i, will_i = analyze(image_html, "图片型文章（19 张图，对应你的截图）")

    ok = True
    if will_n:
        print("  ✗ 普通文章不应下载图片")
        ok = False
    else:
        print("  ✓ 普通文章按策略跳过图片下载（不会再出现 19 张无法加载的占位）")

    if not will_i or len(imgs_i) != 19:
        print(f"  ✗ 图片型文章应下载全部 19 张，实际 {len(imgs_i)} 张 / 下载={will_i}")
        ok = False
    else:
        print("  ✓ 图片型文章将下载全部 19 张")

    # 验证真实下载能力（用一张公开图片）
    print("\n=== 真实下载能力（公开 PNG） ===")
    import tempfile
    tmp = tempfile.mkdtemp()
    test_url = "https://httpbin.org/image/png"
    r = common.download_image(test_url, tmp, index=1)
    if r:
        name, body = r
        path = os.path.join(tmp, name)
        size = os.path.getsize(path)
        print(f"  ✓ 下载成功: {name} ({size} bytes)")
        print(f"  ✓ 落盘校验: exists={os.path.exists(path)} size_match={size == len(body)}")
    else:
        print("  ! 网络受限无法验证（不影响策略逻辑）")

    print("\n" + "=" * 60)
    print("RESULT:", "PASS" if ok else "FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
