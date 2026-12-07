# -*- coding: utf-8 -*-
"""ASR 验证：faster-whisper 模型加载（走用户级 HF 缓存，不下载新内容）。"""
import sys

sys.path.insert(0, r"C:\Users\Andy\Documents\deepseek-harness\default-workspace\personal-knowledge-workspace\python-backend")

from app.services.link_collection.asr import transcribe  # noqa: E402

# 只验证模型加载链路：av 版本 + ctranslate2 + whisper small 模型缓存
import av  # noqa: E402

print("av version:", av.__version__)
from faster_whisper import WhisperModel  # noqa: E402

model = WhisperModel("small", device="cpu", compute_type="int8")
print("whisper small model loaded (user-level HF cache)")
print("ASR VERIFY PASS")
