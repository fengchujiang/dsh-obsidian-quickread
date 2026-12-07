# -*- coding: utf-8 -*-
"""Frontmatter `source` 统一解析与原始资料读取（知识归纳改版的核心）。

**为什么必须做这一层**：Obsidian 笔记是「已浓缩过的摘要」，直接拿它做交叉分析会丢原始信息。
本模块把每篇笔记的 `source` 还原成**真实原始资料**（Vault 内文件 / 网页 / 文本说明），
供 AI 优先使用；笔记正文只作辅助理解。

`source` 在真实 Vault 里的形态（已核对本机 45 篇）：
- 字符串 URL：`source: 'https://mp.weixin.qq.com/s/xxx'`
- 文本说明：`source: '手动输入'`
- 数组（多来源）：`source: [url1, url2]` / `source:\n  - url1`
- 对象：`source: {url: ..., title: ...}`
- 空 / 缺失

读取失败一律记录原因，**绝不假装已读取**（对应总指令「不得假装已经读取网页」）。
"""
from __future__ import annotations

import logging
import os
import re
from urllib.parse import urlparse

logger = logging.getLogger("pkw.knowledge.source")

_URL_RE = re.compile(r"^https?://", re.I)
_MAX_FILE_BYTES = 20 * 1024 * 1024          # 单文件上限 20MB（与 parser 一致）
_MAX_MATERIAL_CHARS = 60000                 # 单份材料进 AI 前的上限（超出截断并标注）
_TEXT_LIKE_EXTS = {"txt", "md", "markdown", "docx", "pdf"}
_IMAGE_EXTS = {"png", "jpg", "jpeg", "gif", "webp", "svg", "bmp"}
# 这些 source 值表示「没有外部原始资料」
_PLACEHOLDERS = {"", "手动输入", "手动输入内容", "无", "none", "null", "n/a"}


class SourceRef:
    """一条 source 的解析结果（未读取内容）。"""

    __slots__ = ("kind", "ref", "label")

    def __init__(self, kind: str, ref: str, label: str = ""):
        self.kind = kind          # web | vault_file | external_path | text | empty
        self.ref = ref            # 原始值（URL / 路径 / 文本）
        self.label = label or ref

    def to_dict(self) -> dict:
        return {"kind": self.kind, "ref": self.ref, "label": self.label}

    def __repr__(self) -> str:
        return f"<SourceRef {self.kind} {self.ref[:40]!r}>"


class Material:
    """一份已尝试读取的原始资料。"""

    __slots__ = ("kind", "ref", "label", "text", "ok", "error", "chars", "truncated", "from_note")

    def __init__(self, kind: str, ref: str, label: str = "", text: str = "",
                 ok: bool = False, error: str = "", from_note: str = ""):
        self.kind = kind
        self.ref = ref
        self.label = label or ref
        self.text = text or ""
        self.ok = ok
        self.error = error
        self.chars = len(self.text)
        self.truncated = False
        self.from_note = from_note

    def to_dict(self) -> dict:
        return {
            "kind": self.kind, "ref": self.ref, "label": self.label,
            "ok": self.ok, "error": self.error, "chars": self.chars,
            "truncated": self.truncated, "from_note": self.from_note,
        }

    def __repr__(self) -> str:
        return f"<Material {self.kind} ok={self.ok} chars={self.chars}>"


# ---------- source 字段解析 ----------

def _iter_raw(value):
    """把 source 的任意形态摊平成字符串列表。"""
    if value is None:
        return
    if isinstance(value, str):
        yield value
        return
    if isinstance(value, (list, tuple, set)):
        for item in value:
            yield from _iter_raw(item)
        return
    if isinstance(value, dict):
        # 只取「来源定位」类键；title/name 是标签而非来源，不能当成 source 值
        yielded = False
        for key in ("url", "link", "href", "path", "file", "source", "sources", "ref"):
            if key in value:
                for item in _iter_raw(value[key]):
                    yielded = True
                    yield item
        if not yielded and "title" in value:
            # 只有标题没有定位 → 作为来源说明文本保留
            yield str(value["title"])
        return
    yield str(value)


def parse_source_field(value) -> list[SourceRef]:
    """Frontmatter `source` → SourceRef 列表（已分类，不读取内容）。"""
    out: list[SourceRef] = []
    seen: set[str] = set()
    for raw in _iter_raw(value):
        ref = str(raw or "").strip().strip("'\"")
        if not ref or ref.lower() in _PLACEHOLDERS:
            continue
        if ref in seen:
            continue
        seen.add(ref)
        if _URL_RE.match(ref):
            host = ""
            try:
                host = urlparse(ref).netloc
            except Exception:
                pass
            out.append(SourceRef("web", ref, f"{host} 网页" if host else "网页"))
            continue
        ext = ref.rsplit(".", 1)[-1].lower() if "." in ref else ""
        if ext in _IMAGE_EXTS:
            out.append(SourceRef("text", ref, "图片文件（不纳入文本分析）"))
            continue
        if ext in _TEXT_LIKE_EXTS or "/" in ref or "\\" in ref:
            out.append(SourceRef("vault_file", ref, os.path.basename(ref.replace("\\", "/"))))
            continue
        # 既不是 URL 也不是路径 → 视为来源说明文本
        out.append(SourceRef("text", ref, ref[:60]))
    return out


def has_source(note_fm: dict | None) -> bool:
    """该笔记是否配置了可用的原始资料来源（用于笔记选择列表标记）。"""
    if not note_fm:
        return False
    return bool(parse_source_field(note_fm.get("source")))


# ---------- 路径与读取 ----------

def _safe_join(vault: str, rel: str) -> str | None:
    """把 source 相对路径解析为 Vault 内绝对路径；越界返回 None（安全边界）。"""
    if not vault or not rel:
        return None
    cleaned = rel.strip().replace("\\", "/").lstrip("/")
    # 去掉可能的 vault 名前缀（如 "AI/00_Inbox/x.md"）
    vault_name = os.path.basename(os.path.normpath(vault))
    if vault_name and cleaned.startswith(vault_name + "/"):
        cleaned = cleaned[len(vault_name) + 1:]
    abs_path = os.path.normpath(os.path.join(vault, cleaned))
    vault_abs = os.path.normpath(vault)
    try:
        if os.path.commonpath([abs_path, vault_abs]) != vault_abs:
            return None
    except ValueError:
        return None
    return abs_path


def _read_vault_file(vault: str, ref: str) -> Material:
    abs_path = _safe_join(vault, ref)
    label = os.path.basename(ref.replace("\\", "/"))
    if abs_path is None:
        return Material("vault_file", ref, label, ok=False,
                        error="来源路径超出 Vault 范围，已拒绝读取（安全限制）")
    if not os.path.isfile(abs_path):
        return Material("vault_file", ref, label, ok=False, error="文件不存在")
    try:
        size = os.path.getsize(abs_path)
        if size > _MAX_FILE_BYTES:
            return Material("vault_file", ref, label, ok=False,
                            error=f"文件过大（{size // (1024 * 1024)}MB，上限 20MB）")
        with open(abs_path, "rb") as f:
            data = f.read()
    except OSError as exc:
        return Material("vault_file", ref, label, ok=False, error=f"读取失败：{exc}")

    ext = abs_path.rsplit(".", 1)[-1].lower() if "." in abs_path else ""
    if ext in ("md", "markdown", "txt"):
        # Markdown 读取原始正文（去 frontmatter），保留全文
        text = _decode(data)
        text = _strip_frontmatter(text)
    else:
        from .parser import ParseError, parse_bytes

        try:
            text = parse_bytes(os.path.basename(abs_path), data)
        except ParseError as exc:
            return Material("vault_file", ref, label, ok=False, error=str(exc)[:200])
    text = (text or "").strip()
    if not text:
        return Material("vault_file", ref, label, ok=False, error="文件中未提取到文本")
    mat = Material("vault_file", ref, label, text=text, ok=True)
    return _truncate(mat)


def _decode(data: bytes) -> str:
    for enc in ("utf-8", "utf-8-sig", "gb18030", "big5"):
        try:
            return data.decode(enc)
        except (UnicodeDecodeError, ValueError):
            continue
    return data.decode("utf-8", "replace")


_FM_RE = re.compile(r"\A---\r?\n.*?\r?\n---\r?\n?", re.S)


def _strip_frontmatter(text: str) -> str:
    return _FM_RE.sub("", text, count=1)


def _truncate(mat: Material) -> Material:
    if mat.chars > _MAX_MATERIAL_CHARS:
        mat.text = mat.text[:_MAX_MATERIAL_CHARS]
        mat.chars = len(mat.text)
        mat.truncated = True
    return mat


def _read_web(ref: str) -> Material:
    """网页 source：复用链接收藏的授权抓取能力；失败如实记录，不假装已读。"""
    from ..link_collection import router
    from ..obsidian import obsidian_cli as obs

    try:
        sessdata = obs.load_config().get("sessdata") or ""
    except Exception:
        sessdata = ""
    try:
        data = router.fetch(ref, sessdata=sessdata)
    except Exception as exc:
        return Material("web", ref, "网页", ok=False, error=f"抓取失败：{str(exc)[:180]}")
    if data.get("needs_manual"):
        return Material("web", ref, data.get("title") or "网页", ok=False,
                        error=f"抓取未完成：{str(data.get('reason') or '需人工处理')[:180]}")
    parts = []
    if data.get("title"):
        parts.append(f"标题：{data['title']}")
    if data.get("author"):
        parts.append(f"作者：{data['author']}")
    if data.get("publish_date"):
        parts.append(f"发布：{data['publish_date']}")
    body = data.get("content") or data.get("transcript") or data.get("description") or ""
    if body:
        parts.append(str(body))
    text = "\n\n".join(parts).strip()
    if not text:
        return Material("web", ref, data.get("title") or "网页", ok=False,
                        error="网页未提取到正文")
    return _truncate(Material("web", ref, data.get("title") or "网页", text=text, ok=True))


def resolve_source(ref: SourceRef, vault: str, cache: dict | None = None) -> Material:
    """读取一条 source 的实际内容（带 job 级缓存，避免同一来源重复抓取）。"""
    key = f"{ref.kind}|{ref.ref}"
    if cache is not None and key in cache:
        return cache[key]

    if ref.kind == "web":
        mat = _read_web(ref.ref)
    elif ref.kind == "vault_file":
        mat = _read_vault_file(vault, ref.ref)
    elif ref.kind == "text":
        mat = Material("text", ref.ref, ref.label,
                       text=ref.ref, ok=True)  # 来源说明本身即文本
    else:
        mat = Material(ref.kind, ref.ref, ref.label, ok=False,
                       error="无法识别的来源类型，已保留原始信息未解析")

    if cache is not None:
        cache[key] = mat
    return mat


def resolve_note_sources(note: dict, vault: str,
                         cache: dict | None = None) -> tuple[list[Material], list[SourceRef]]:
    """解析一篇笔记的全部 source。

    返回 (materials, refs)：materials 含成功与失败项（失败项 ok=False 带 error）。
    """
    fm = note.get("fm") or {}
    refs = parse_source_field(fm.get("source"))
    mats = [resolve_source(r, vault, cache) for r in refs]
    for m in mats:
        m.from_note = note.get("path") or ""
    return mats, refs


def describe_materials(materials: list[Material]) -> dict:
    """汇总统计（前端/文章里展示「N 份原始资料，M 份读取失败」）。"""
    ok = [m for m in materials if m.ok]
    bad = [m for m in materials if not m.ok]
    return {
        "total": len(materials),
        "ok": len(ok),
        "failed": len(bad),
        "chars": sum(m.chars for m in ok),
        "failed_items": [{"ref": m.ref, "error": m.error} for m in bad][:20],
    }
