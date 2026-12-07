# -*- coding: utf-8 -*-
"""OCR 离线验证：Pillow 生成中文测试图 -> rapidocr 识别（不碰网络）。"""
import sys

sys.path.insert(0, r"C:\Users\Andy\Documents\deepseek-harness\default-workspace\personal-knowledge-workspace\python-backend")

from PIL import Image, ImageDraw, ImageFont  # noqa: E402

img_path = r"C:\Users\Andy\Documents\deepseek-harness\default-workspace\personal-knowledge-workspace\python-backend\data\tmp\pkw_ocr_test.png"
import os

os.makedirs(os.path.dirname(img_path), exist_ok=True)
img = Image.new("RGB", (600, 160), "white")
draw = ImageDraw.Draw(img)
font = None
for candidate in (
    r"C:\Windows\Fonts\msyh.ttc",
    r"C:\Windows\Fonts\msyhbd.ttc",
    r"C:\Windows\Fonts\simhei.ttf",
):
    try:
        font = ImageFont.truetype(candidate, 48)
        break
    except Exception:
        continue
draw.text((20, 20), "Obsidian快读OCR测试123", fill="black", font=font)
draw.text((20, 90), "知识管理 知识归纳", fill="black", font=font)
img.save(img_path)
print("image saved")

from app.services.link_collection.ocr import ocr_image  # noqa: E402

text = ocr_image(img_path)
print("ocr result:", text.strip()[:120])
assert "OCR" in text or "123" in text, "OCR 未识别出目标文字"
print("OCR VERIFY PASS")
