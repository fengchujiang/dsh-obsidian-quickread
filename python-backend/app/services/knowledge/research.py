# -*- coding: utf-8 -*-
"""外部知识检索（`external_enhanced` 发散深度专用）。

**设计原则（对应规范 §6 模式 B）**
- 只在用户选择「外部知识补充」时启用；
- 必须**真实执行**检索：成功则记录来源链接与获取时间；失败或未执行则
  **如实标注**，绝不假装搜过（规范明令禁止）；
- 优先可靠来源：官方文档 / GitHub 项目页 / 技术文档 / 论文。

**实现说明**
不依赖付费搜索 API。用 DuckDuckGo HTML 端点（无需 Key）抓取结果列表，
再用现有网页抽取器取正文摘要。任何环节失败都降级为「未获取」并记录原因。
"""
from __future__ import annotations

import html
import logging
import re
import urllib.parse
import urllib.request

logger = logging.getLogger("pkw.knowledge.research")

_UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
       "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36")
_DDG = "https://html.duckduckgo.com/html/"
_TIMEOUT = 15
_MAX_RESULTS = 5
_SNIPPET_CHARS = 400

# 明显无关/低质域名，直接跳过
_SKIP_HOSTS = (
    "duckduckgo.com", "bing.com", "google.com", "baidu.com",
    "facebook.com", "twitter.com", "x.com", "instagram.com",
    "pinterest.com", "tiktok.com", "zhihu.com/question",
)


class ResearchItem:
    """一条外部检索结果。"""

    __slots__ = ("title", "url", "snippet", "fetched_at", "ok", "error")

    def __init__(self, title: str = "", url: str = "", snippet: str = "",
                 fetched_at: str = "", ok: bool = True, error: str = ""):
        self.title = title
        self.url = url
        self.snippet = snippet
        self.fetched_at = fetched_at
        self.ok = ok
        self.error = error

    def to_dict(self) -> dict:
        return {"title": self.title, "url": self.url, "snippet": self.snippet,
                "fetched_at": self.fetched_at, "ok": self.ok, "error": self.error}


def _now() -> str:
    import datetime

    return datetime.datetime.now().strftime("%Y-%m-%d %H:%M")


def _strip_tags(s: str) -> str:
    s = re.sub(r"<[^>]+>", "", s or "")
    return html.unescape(s).strip()


def _http_get(url: str) -> str:
    req = urllib.request.Request(url, headers={
        "User-Agent": _UA,
        "Accept": "text/html,application/xhtml+xml",
        "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
    })
    with urllib.request.urlopen(req, timeout=_TIMEOUT) as r:
        raw = r.read()
    for enc in ("utf-8", "gb18030", "latin-1"):
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            continue
    return raw.decode("utf-8", "replace")


def _parse_ddg(page: str) -> list[tuple[str, str, str]]:
    """从 DuckDuckGo HTML 结果页解析 (title, url, snippet)。

    实测结构（2026-11）：
      <div class="links_main links_deep result__body">
        <h2 class="result__title">
          <a rel="nofollow" class="result__a" href="//duckduckgo.com/l/?uddg=<URLENCODED>&rut=...">标题</a>
        </h2>
        <a class="result__snippet" href="...">摘要</a>

    注意：本函数**已内置低质域名过滤**（社交/搜索引擎自身），
    保证调用方拿到的都是可用结果。
    """
    out: list[tuple[str, str, str]] = []
    blocks = re.split(r'result__body', page)
    for blk in blocks[1:]:
        m_url = re.search(
            r'<a[^>]*class="[^"]*result__a[^"]*"[^>]*href="([^"]+)"[^>]*>(.*?)</a>',
            blk, re.S)
        if not m_url:
            m_url = re.search(
                r'<a[^>]*href="([^"]+)"[^>]*class="[^"]*result__a[^"]*"[^>]*>(.*?)</a>',
                blk, re.S)
        if not m_url:
            continue
        href = html.unescape(m_url.group(1))
        title = _strip_tags(m_url.group(2))
        if "uddg=" in href:
            try:
                qs = urllib.parse.parse_qs(urllib.parse.urlparse(href).query)
                if qs.get("uddg"):
                    href = qs["uddg"][0]
            except (ValueError, KeyError):
                pass
        if href.startswith("//"):
            href = "https:" + href
        m_snip = re.search(
            r'<a[^>]*class="[^"]*result__snippet[^"]*"[^>]*>(.*?)</a>', blk, re.S)
        snippet = _strip_tags(m_snip.group(1)) if m_snip else ""
        # 只保留 http(s) 且非低质域名的结果
        if href.startswith("http") and title and _host_ok(href):
            out.append((title, href, snippet))
    return out


def _host_ok(url: str) -> bool:
    try:
        host = urllib.parse.urlparse(url).netloc.lower()
    except ValueError:
        return False
    return not any(s in url.lower() for s in _SKIP_HOSTS) and bool(host)


def search_web(query: str, limit: int = _MAX_RESULTS) -> list[ResearchItem]:
    """执行一次真实网页检索。失败返回空列表（调用方须如实标注「未获取」）。"""
    q = (query or "").strip()
    if not q:
        return []
    url = _DDG + "?" + urllib.parse.urlencode({"q": q, "kl": "wt-wt"})
    try:
        page = _http_get(url)
    except Exception as exc:
        logger.info("外部检索失败（%s）：%s", q[:30], str(exc)[:120])
        return []

    items: list[ResearchItem] = []
    now = _now()
    for title, href, snippet in _parse_ddg(page):
        if not _host_ok(href):
            continue
        items.append(ResearchItem(
            title=title[:120], url=href, snippet=snippet[:_SNIPPET_CHARS],
            fetched_at=now, ok=True))
        if len(items) >= limit:
            break
    logger.info("外部检索「%s」命中 %d 条", q[:30], len(items))
    return items


def research(topic: str, keywords: list[str] | None = None,
             max_queries: int = 3) -> dict:
    """围绕**核心主题**做多角度外部检索（不是围绕偶然关键词）。

    返回：
    {
      "executed": bool,          # 是否真的执行过
      "queries": [...],          # 实际使用的检索词
      "items": [ResearchItem…],
      "error": str,              # executed=False 时的原因
    }
    """
    base = (topic or "").strip()
    if not base:
        return {"executed": False, "queries": [], "items": [],
                "error": "缺少核心主题，无法构造检索词"}

    queries = [base]
    for kw in (keywords or [])[: max(0, max_queries - 1)]:
        kw = str(kw).strip()
        if kw and kw not in base and len(kw) >= 2:
            queries.append(f"{base} {kw}")
    queries = queries[:max_queries]

    all_items: list[ResearchItem] = []
    seen: set[str] = set()
    for q in queries:
        for it in search_web(q):
            if it.url in seen:
                continue
            seen.add(it.url)
            all_items.append(it)
        if len(all_items) >= _MAX_RESULTS * 2:
            break

    if not all_items:
        return {"executed": False, "queries": queries, "items": [],
                "error": "外部检索未返回可用结果（网络不可达或全部被过滤）"}
    return {"executed": True, "queries": queries, "items": all_items[: _MAX_RESULTS * 2],
            "error": ""}


def _item_field(it, name: str, default=""):
    """统一读取检索结果字段（兼容 ResearchItem 对象与 dict）。"""
    if isinstance(it, dict):
        v = it.get(name, default)
    else:
        v = getattr(it, name, default)
    return default if v is None else v


def build_research_block(result: dict, max_items: int = 8) -> str:
    """把检索结果装配成给模型的材料块；未执行时明确声明。"""
    if not result.get("executed"):
        return (
            "【外部检索结果】\n"
            f"**本次未执行外部检索**（原因：{result.get('error') or '未启用'}）。\n"
            "因此不得在文章中出现「据网络资料」「最新研究显示」等表述；"
            "如需外部知识，只能标注为「（外部通识·未联网核实）」。"
        )
    lines = ["【外部检索结果】（真实检索，可用于外部知识补充）",
             f"检索词：{'；'.join(result.get('queries') or [])}",
             f"获取时间：{_now()}",
             "使用规则：引用时必须给出编号与链接；不得把摘要当全文结论；"
             "时间敏感数据需注明获取时间。", ""]
    for i, it in enumerate((result.get("items") or [])[:max_items], 1):
        if not _item_field(it, "ok", False):
            continue
        lines.append(f"[外{i}] {_item_field(it, 'title')}")
        lines.append(f"  链接：{_item_field(it, 'url')}")
        snip = _item_field(it, "snippet")
        if snip:
            lines.append(f"  摘要：{snip}")
        lines.append("")
    return "\n".join(lines).strip()
