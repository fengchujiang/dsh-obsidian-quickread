# -*- coding: utf-8 -*-
"""本地 OCR 封装：rapidocr（离线，中文强）。失败返回空串，不中断主流程。"""
import os
import sys

_DIR = os.path.dirname(os.path.abspath(__file__))
_engine = None


def ocr_image(path):
    """识别图片中的文字，返回按阅读顺序拼接的文本。"""
    global _engine
    try:
        if _engine is None:
            from rapidocr_onnxruntime import RapidOCR
            _engine = RapidOCR()
        result, _ = _engine(path)
        if not result:
            return ""
        lines = [item[1] for item in result if item and len(item) > 1 and item[1]]
        return "\n".join(lines).strip()
    except Exception as e:
        print(f"[ocr] {os.path.basename(path)} 失败: {e}", file=sys.stderr)
        return ""
