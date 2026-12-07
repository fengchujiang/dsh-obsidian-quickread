# -*- coding: utf-8 -*-
"""知识归纳输入解析：txt / md / docx / pdf → 纯文本。

文件一律经此层解析（来源不可信）：限制大小、剥离二进制；解析失败给明确错误。
"""
from __future__ import annotations

import io

MAX_BYTES = 20 * 1024 * 1024  # 20MB


class ParseError(RuntimeError):
    pass


def parse_bytes(filename: str, data: bytes) -> str:
    """按扩展名解析上传文件为纯文本。"""
    if len(data) > MAX_BYTES:
        raise ParseError(f"文件过大（{len(data) // (1024 * 1024)}MB，上限 20MB）")
    ext = (filename.rsplit(".", 1)[-1] if "." in filename else "").lower()
    if ext in ("txt", "md", "markdown", ""):
        return _parse_text(data)
    if ext == "docx":
        return _parse_docx(data)
    if ext == "pdf":
        return _parse_pdf(data)
    if ext == "doc":
        raise ParseError("旧版 .doc 不支持，请另存为 .docx 或导出 PDF 后上传")
    raise ParseError(f"不支持的文件类型：.{ext}（支持 txt / md / docx / pdf）")


def _parse_text(data: bytes) -> str:
    for enc in ("utf-8", "utf-8-sig", "gb18030", "big5"):
        try:
            return data.decode(enc)
        except (UnicodeDecodeError, ValueError):
            continue
    raise ParseError("文本文件解码失败（非 UTF-8/GBK/Big5 编码）")


def _parse_docx(data: bytes) -> str:
    try:
        from docx import Document
    except ImportError as e:
        raise ParseError("python-docx 未安装：pip install python-docx") from e
    try:
        doc = Document(io.BytesIO(data))
        parts = [p.text for p in doc.paragraphs if p.text.strip()]
        for table in doc.tables:
            for row in table.rows:
                cells = [c.text.strip() for c in row.cells if c.text.strip()]
                if cells:
                    parts.append(" | ".join(cells))
        return "\n".join(parts)
    except ParseError:
        raise
    except Exception as e:
        raise ParseError(f"docx 解析失败：{str(e)[:150]}") from e


def _parse_pdf(data: bytes) -> str:
    try:
        from pypdf import PdfReader
    except ImportError as e:
        raise ParseError("pypdf 未安装：pip install pypdf") from e
    try:
        reader = PdfReader(io.BytesIO(data))
        parts = []
        for i, page in enumerate(reader.pages, 1):
            try:
                text = page.extract_text() or ""
            except Exception:
                text = ""
            if text.strip():
                parts.append(f"[第{i}页]\n{text.strip()}")
        if not parts:
            raise ParseError("PDF 中未提取到文本（可能是扫描件/纯图片，暂不支持 OCR 导入）")
        return "\n\n".join(parts)
    except ParseError:
        raise
    except Exception as e:
        raise ParseError(f"pdf 解析失败：{str(e)[:150]}") from e


def extract_url_content(url: str) -> dict:
    """URL 输入复用链接抽取管线（与链接收藏同源，保证一致的材料质量）。"""
    from ..link_collection import router
    from ..obsidian import obsidian_cli as obs

    sessdata = (obs.load_config().get("sessdata") or "")
    data = router.fetch(url, sessdata=sessdata)
    if data.get("needs_manual"):
        raise ParseError(f"链接内容抓取失败：{data.get('reason') or '需人工处理'}")
    # 拼装与 llm._article_material 同构的纯文本材料
    text_parts = [f"标题：{data.get('title') or ''}"]
    if data.get("author"):
        text_parts.append(f"作者：{data['author']}")
    if data.get("publish_date"):
        text_parts.append(f"发布：{data['publish_date']}")
    if data.get("description"):
        text_parts.append(f"摘要：{data['description']}")
    content = data.get("content") or data.get("transcript") or ""
    if content:
        text_parts.append(f"正文：\n{content}")
    images = data.get("images") or []
    if images:
        text_parts.append(f"（另有 {len(images)} 张配图未纳入归纳）")
    return {
        "text": "\n\n".join(text_parts),
        "title": data.get("title") or "",
        "url": data.get("url") or url,
    }
