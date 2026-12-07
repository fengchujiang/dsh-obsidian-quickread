# -*- coding: utf-8 -*-
"""共享 ASR：faster-whisper 转写封装（douyin/youtube 共用）。

重依赖（faster-whisper + 模型）在 Phase 4b 安装；未安装时给出明确错误，
由调用方降级处理。HF 端点选择惰性化（首次转写时探测，不在模块导入时联网）。
"""
import os
import urllib.request


def _pick_hf_endpoint():
    """模型下载端点：直连 huggingface.co 优先（TUN/代理环境），
    失败回退国内镜像 hf-mirror.com（无代理环境）。须在 import faster_whisper 前生效。"""
    if os.environ.get("HF_ENDPOINT"):
        return
    try:
        req = urllib.request.Request(
            "https://huggingface.co/api/models/Systran/faster-whisper-small",
            method="HEAD", headers={"User-Agent": "python-urllib"})
        with urllib.request.urlopen(req, timeout=8):
            return  # 直连可用：保持默认端点
    except Exception:
        os.environ["HF_ENDPOINT"] = "https://hf-mirror.com"


def _prepare_hf_env(model_size):
    """模型已在用户级缓存 → 纯离线（零网络检查、零树缓存写入噪音）；
    否则探测可达端点（直连优先、镜像回退）。须在 import faster_whisper 前生效。"""
    if os.environ.get("HF_HUB_OFFLINE"):
        return
    hub = os.path.join(os.path.expanduser("~"), ".cache", "huggingface", "hub")
    marker = f"models--Systran--faster-whisper-{model_size}"
    if os.path.isdir(os.path.join(hub, marker)):
        os.environ["HF_HUB_OFFLINE"] = "1"
        return
    _pick_hf_endpoint()


def transcribe(path, model_size="small"):
    """faster-whisper 转写 → ([秒]文本 行列表, 语言代码)。"""
    try:
        from faster_whisper import WhisperModel
    except ImportError as e:
        raise RuntimeError(
            "faster-whisper 未安装（Phase 4b 重依赖）：pip install faster-whisper") from e
    _prepare_hf_env(model_size)
    model = WhisperModel(model_size, device="cpu", compute_type="int8")
    segments, info = model.transcribe(path, vad_filter=True)
    lines, lang = [], info.language or ""
    for seg in segments:
        text = (seg.text or "").strip()
        if text:
            lines.append(f"[{int(seg.start)}s]{text}")
    return "\n".join(lines), lang
