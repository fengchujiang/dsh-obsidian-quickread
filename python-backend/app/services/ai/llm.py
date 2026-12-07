# -*- coding: utf-8 -*-
"""DeepSeek API 封装：精华笔记生成（JSON 模式）+ 受控标签 + 内链校验 + 长文 map-reduce。"""
import json
import os
import re
import time
import urllib.error
import urllib.request

_DIR = os.path.dirname(os.path.abspath(__file__))
API_URL = "https://api.deepseek.com/chat/completions"

# ---- 受控标签词表（用户定案）。价值/* 由用户手动添加，AI 严禁使用 ----
DOMAIN_VOCAB = ["领域/AI", "领域/产品设计", "领域/产品运营", "领域/商业", "领域/营销",
                "领域/外贸", "领域/软件技术", "领域/行业研究", "领域/竞品", "领域/英语表达",
                "领域/网络推广", "领域/网站搭建", "领域/视频制作", "领域/PPT", "领域/审美与设计"]
TYPE_VOCAB = ["类型/知识", "类型/行业资讯", "类型/新产品", "类型/新工具", "类型/客户案例",
              "类型/商业案例", "类型/教程", "类型/研究报告", "类型/观点", "类型/灵感"]
APP_VOCAB = ["应用/市场拓展", "应用/客户开发", "应用/产品研发", "应用/产品运营",
             "应用/品牌建设", "应用/内容创作", "应用/自动化", "应用/商业决策"]
FORBIDDEN_PREFIX = "价值/"
ALL_VOCAB = set(DOMAIN_VOCAB + TYPE_VOCAB + APP_VOCAB)


class LLMError(RuntimeError):
    pass


def _load_cfg():
    from ..legacy_bridge import load_config

    return load_config()


def _api_url():
    """API 地址：settings 的 ai.base_url（兼容 OpenAI 风格 /v1 前缀与完整端点）。"""
    cfg = _load_cfg()
    base = (cfg.get("base_url") or "https://api.deepseek.com").strip().rstrip("/")
    if base.endswith("/chat/completions"):
        return base
    return base + "/chat/completions"


def chat(messages, json_mode=False, max_tokens=6000, temperature=1.1, timeout=180):
    cfg = _load_cfg()
    key = (cfg.get("api_key") or "").strip()
    if not key:
        raise LLMError("未配置 DeepSeek API Key：请在网页「设置」中填写（platform.deepseek.com 获取）")
    body = {
        "model": cfg.get("model") or "deepseek-chat",
        "messages": messages,
        "temperature": temperature,
        "max_tokens": max_tokens,
        "stream": False,
    }
    if json_mode:
        body["response_format"] = {"type": "json_object"}
    for attempt in range(3):
        try:
            req = urllib.request.Request(
                _api_url(), data=json.dumps(body).encode("utf-8"),
                headers={"Content-Type": "application/json",
                         "Authorization": "Bearer " + key},
                method="POST")
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                d = json.loads(resp.read().decode("utf-8"))
            if isinstance(d, dict) and d.get("error"):
                raise LLMError(str(d["error"].get("message") or d["error"])[:300])
            return d["choices"][0]["message"]["content"]
        except urllib.error.HTTPError as e:
            if e.code in (429, 500, 502, 503) and attempt < 2:
                time.sleep(3 * (attempt + 1))
                continue
            detail = ""
            try:
                detail = e.read().decode("utf-8", "replace")[:200]
            except Exception:
                pass
            raise LLMError(f"DeepSeek API HTTP {e.code}: {detail}")
        except (urllib.error.URLError, TimeoutError, OSError) as e:
            if attempt < 2:
                time.sleep(3)
                continue
            raise LLMError(f"网络错误: {e}")


_CONDENSE_SYS = ("你是压缩助手。将给你的长文压缩为要点式中文摘要，"
                 "保留关键事实、数字与结论，直接输出摘要本身，不要客套。")


def condense(text, budget=24000, chunk=12000):
    """map-reduce：超预算长文分段压缩。"""
    if not text or len(text) <= budget:
        return text
    parts = [text[i:i + chunk] for i in range(0, len(text), chunk)]
    out = []
    for p in parts:
        out.append(chat([{"role": "user",
                          "content": _CONDENSE_SYS + "\n\n" + p}],
                        max_tokens=1200, temperature=1.0))
    return "\n\n".join(out)


def _bilibili_material(data):
    lines = [
        f"【类型】B站视频",
        f"【标题】{data.get('title')}",
        f"【UP主】{data.get('author')}   【发布】{data.get('publish_date')}   【时长】{data.get('duration_sec')}秒",
        f"【多P】第{data.get('page_no')}/{data.get('page_total')}P" + (f"（{data.get('part')}）" if data.get("part") else ""),
    ]
    stats = data.get("stats") or {}
    lines.append(f"【数据】播放{stats.get('view')} 赞{stats.get('like')} 藏{stats.get('favorite')}")
    if data.get("tags"):
        lines.append(f"【视频标签】{'、'.join(data['tags'])}")
    if data.get("desc"):
        lines.append(f"【简介】\n{data['desc']}")
    if data.get("chapters"):
        lines.append("【章节看点】\n" + "\n".join(data["chapters"]))
    if data.get("ai_summary"):
        s = data["ai_summary"]
        outline = "\n".join(
            f"- {o.get('title')}: {(o.get('part_outline') or '')}"[:200]
            for o in s.get("outline", [])[:15])
        lines.append(f"【B站官方AI总结】\n{s.get('summary')}\n{outline}".strip())
    if data.get("transcript"):
        lines.append(f"【字幕全文】\n{condense(data['transcript'])}")
    dm = data.get("danmaku") or {}
    if dm.get("total"):
        lines.append(f"【弹幕热度】共{dm['total']}条，高频词：{'、'.join((dm.get('top_words') or [])[:15])}")
        if dm.get("stream"):
            lines.append(f"【弹幕按分钟抽样】\n{dm['stream']}")
    if data.get("comments"):
        cs_lines = []
        for c in data["comments"]:
            tag = "置顶" if c.get("pinned") else f"赞{c.get('likes')}"
            cs_lines.append(f"- [{tag}] {c.get('user')}：{c.get('text')}")
        lines.append("【热门评论】\n" + "\n".join(cs_lines))
    return "\n\n".join(lines)


def _douyin_material(data):
    lines = [
        "【类型】抖音视频",
        f"【标题】{data.get('title')}",
        f"【作者】{data.get('author')}   【发布】{data.get('publish_date')}",
    ]
    if data.get("desc") and data.get("desc") != data.get("title"):
        lines.append(f"【简介】\n{data['desc']}")
    stats = data.get("stats") or {}
    if stats.get("play"):
        lines.append(f"【数据】播放{stats.get('play')} 赞{stats.get('like')}")
    tr = data.get("transcript") or ""
    lang = data.get("transcript_lang") or ""
    if tr:
        lines.append(f"【字幕全文（语言={lang or '自动检测'}）】\n{condense(tr)}")
    else:
        lines.append("【字幕全文】未能获取（音频转写失败或视频无口播）——请基于标题与简介总结，"
                     "并在摘要中注明内容信息有限")
    return "\n\n".join(lines)


def _images_section(data):
    """配图清单 + OCR 文字 → 材料段。无图返回空串。"""
    imgs = data.get("images") or []
    if not imgs:
        return ""
    lines = [f"【配图】共 {len(imgs)} 张（已按顺序嵌入笔记正文）"]
    for i, img in enumerate(imgs, 1):
        ocr = (img.get("ocr") or "").strip()
        if ocr:
            lines.append(f"图{i:02d} OCR文字：\n{ocr[:1200]}")
        else:
            lines.append(f"图{i:02d}：无文字（纯图/海报/截图）")
    return "\n".join(lines)


def _youtube_material(data):
    lines = [
        "【类型】YouTube 视频",
        f"【标题】{data.get('title')}",
        f"【频道】{data.get('author')}   【发布】{data.get('publish_date')}"
        f"   【时长】{data.get('duration_sec')}秒",
        f"【字幕来源】{data.get('transcript_source') or '无'}   【字幕语言】{data.get('transcript_lang') or '-'}",
    ]
    if data.get("desc"):
        lines.append(f"【简介】\n{data['desc']}")
    stats = data.get("stats") or {}
    if stats.get("views"):
        lines.append(f"【数据】播放{stats.get('views')} 赞{stats.get('likes')}")
    tr = data.get("transcript") or ""
    if tr:
        lines.append(f"【字幕全文（语言={data.get('transcript_lang') or '自动'}）】\n{condense(tr)}")
    else:
        lines.append("【字幕全文】未能获取——基于标题与简介总结，并在摘要中注明信息有限")
    return "\n\n".join(lines)


def _article_material(data):
    lines = [
        f"【类型】{'微信公众号文章' if data.get('url_type') == 'weixin' else '网页文章'}",
        f"【标题】{data.get('title')}",
        f"【作者】{data.get('author') or '未知'}   【发布】{data.get('publish_date') or '未知'}",
    ]
    if data.get("description"):
        lines.append(f"【摘要描述】{data['description']}")
    if data.get("content"):
        lines.append(f"【正文】\n{condense(data['content'])}")
    imgsec = _images_section(data)
    if imgsec:
        lines.append(imgsec)
    return "\n\n".join(lines)


_SYSTEM = """你是知识管理助手，为 Obsidian 知识库生成精华笔记。严格输出一个 JSON 对象（不要 markdown 代码块包裹），字段：
{
 "title": "≤40字的文章标题（保留关键信息，可精简原标题）",
 "summary": "3-5句精华摘要，高度提炼内容价值",
 "key_points": ["3-6条关键要点，每条一句话，信息密度高"],
 "tags": {"domain": ["从领域词表选1-2个"], "type": ["从类型词表选恰好1个"], "application": ["从应用词表选0-2个"]},
 "related": [{"title": "已有笔记标题原文", "reason": "一句话关联理由"}],
 "expressions": [{"expr": "英文表达原文", "meaning": "中文释义", "quote": "视频中的英文原句", "time": "出现秒数如 37"}],
 "body": "完整 markdown 正文"
}

【标签铁律】
- 只能从给出的词表中选择标签，禁止创造新标签
- 严禁使用任何「价值/」前缀的标签（价值标签由用户手动添加）
- type 必须恰好 1 个；domain 1-2 个；application 0-2 个

【内链铁律】
- 正文中提到的概念/工具/课程若与「已有笔记清单」中的标题对应，用 [[标题|别名]] 织入正文（保持句子通顺）
- 只能链接清单中存在的标题，严禁链接清单外的标题（不得产生幽灵链接）
- 宁缺毋滥：不相关就不加，全文 0-8 个内链
- related 列 0-6 篇真正相关的已有笔记；若清单为空则 related=[]

【正文结构（body，不含 frontmatter，不写一级标题）】
## 精华摘要
（summary 的扩写，2-4 段，相关处织入[[内链]]）
## 关键要点
（每条一个 - 列表项，可加粗关键概念）
## 原文
[标题](链接)

【图片推文规则】若抓取材料含【配图】且正文文字极少（图片推文/图集），
精华摘要须基于各图的 OCR 文字概括图片内容，并在摘要末尾注明「本文为图片内容，
完整信息以笔记中的配图为准」。

【字幕规则】英文视频的完整字幕稿会由程序自动追加为正文「## 英文完整字幕」一节，
body 中严禁重复输出字幕全文（摘要/要点中提炼即可）。

视频内容额外包含：
## 章节时间轴
（若有章节看点：每条 `- mm:ss 标题`）
## 热评视角
（若有评论：精选 2-5 条，`> 用户名：内容`）

除上述 JSON 字段外，若抓取材料含【字幕全文】且其中出现英语表达（英文短语/句型/俚语/习语），
输出 expressions 列表；否则 expressions=[]。

【英语表达铁律】
- 仅当字幕中确实出现英文表达时才输出，纯中文视频 expressions=[]
- 只提取有学习价值的表达（俚语/习语/地道短语/常用句型），单个专有名词不算
- quote 必须来自字幕原文，time 用该句的时间标记（秒）

若 related 非空，正文最后加：
## 相关笔记
- [[标题|别名]] — 关联理由"""


def _parse_llm_json(raw):
    """四级解析链：直接 loads → 正则截取 → strict=False → json_repair。
    返回 (obj, None) 或 (None, 错误)。"""
    candidates = [raw]
    m = re.search(r"\{.*\}", raw, re.S)
    if m and m.group(0) != raw:
        candidates.append(m.group(0))
    last_err = "无 JSON 内容"
    for text in candidates:
        for strict in (True, False):
            try:
                return json.loads(text, strict=strict), None
            except json.JSONDecodeError as e:
                last_err = e
        try:  # 终极修复：json_repair 处理未转义引号/截断/尾逗号等 LLM 常见病
            from json_repair import repair_json
            return json.loads(repair_json(text)), None
        except Exception as e:
            last_err = last_err or e
    return None, last_err


# ---------- 公共后校验（链接收藏与知识归纳共用；代码强制，不信任模型输出） ----------

def sanitize_tags(tag_obj) -> list:
    """标签白名单过滤：domain≤2 / type=1（缺省补知识）/ application≤2；剥离价值/前缀。"""
    def pick(seq, vocab_list, cap):
        out = []
        for t in (seq or []):
            t = str(t).strip().lstrip("#")
            if t in vocab_list and t not in out:
                out.append(t)
        return out[:cap]

    tg = tag_obj or {}
    tags = (pick(tg.get("domain"), DOMAIN_VOCAB, 2)
            + pick(tg.get("type"), TYPE_VOCAB, 1)
            + pick(tg.get("application"), APP_VOCAB, 2))
    if not any(t.startswith("类型/") for t in tags):
        tags.append("类型/知识")
    return [t for t in tags if not t.startswith(FORBIDDEN_PREFIX)]


def sanitize_links(body: str, titles_set: set) -> str:
    """内链校验：清单外 [[链接]] 降级纯文本（幽灵链接零容忍）。"""
    def _valid_link(mo):
        target, alias = mo.group(1).strip(), (mo.group(2) or "").strip()
        if target.startswith("#") or target in titles_set:
            return mo.group(0)
        return alias or target

    return re.sub(r"\[\[([^\]|]+)(?:\|([^\]]+))?\]\]", _valid_link, body)


def filter_related(related_raw, titles_set: set) -> list:
    """related 仅保留清单内标题，去重。"""
    out = []
    for r in (related_raw or []):
        rt = str((r or {}).get("title") or "").strip()
        if rt in titles_set and rt not in [x["title"] for x in out]:
            out.append({"title": rt, "reason": str((r or {}).get("reason") or "")[:100]})
    return out


def build_note(data, link_titles, tag_counts):
    """生成笔记。返回 {title, tags, body}。失败抛 LLMError。"""
    if (data.get("url_type") or "") == "bilibili":
        material = _bilibili_material(data)
    elif (data.get("url_type") or "") == "douyin":
        material = _douyin_material(data)
    elif (data.get("url_type") or "") == "youtube":
        material = _youtube_material(data)
    elif (data.get("url_type") or "") == "xiaohongshu":
        material = _article_material(data)  # 结构同公众号（正文+配图OCR段）
    else:
        material = _article_material(data)
    titles = sorted(set(link_titles))
    vocab = (f"【领域词表】{'、'.join(DOMAIN_VOCAB)}\n"
             f"【类型词表】{'、'.join(TYPE_VOCAB)}\n"
             f"【应用词表】{'、'.join(APP_VOCAB)}\n"
             f"【库中已有标签】{json.dumps(tag_counts or {}, ensure_ascii=False)}")
    user = (f"{vocab}\n\n【已有笔记标题清单（内链只能从中选）】\n"
            + ("\n".join(titles) if titles else "（空——不使用任何内链，related=[]）")
            + f"\n\n【原始链接】{data.get('url')}\n\n【抓取材料】\n{material}")
    raw, obj, last_err = "", None, None
    for attempt in range(3):  # JSON 偶发损坏时降温度重试（材料含大量引号/命令行时易发生）
        raw = chat([{"role": "system", "content": _SYSTEM},
                    {"role": "user", "content": user}],
                   json_mode=True, temperature=1.1 if attempt == 0 else 0.8)
        obj, last_err = _parse_llm_json(raw)
        if obj is not None:
            break
    if obj is None:
        raise LLMError(f"JSON 解析失败（已重试3次）: {last_err} :: {raw[:200]}")

    # ---- 白名单后校验（公共函数，与知识归纳共用） ----
    tags = sanitize_tags(obj.get("tags"))

    title = re.sub(r"\s+", " ", str(obj.get("title") or data.get("title") or "未命名")).strip()[:60]
    body = str(obj.get("body") or "").strip()

    # ---- 内链校验：清单外链接降级为纯文本，杜绝幽灵链接 ----
    titles_set = set(titles)
    body = sanitize_links(body, titles_set)
    related = filter_related(obj.get("related"), titles_set)

    # 英语表达：确定性渲染（仅当模型提取到且字幕存在）
    expressions = []
    for e in (obj.get("expressions") or []):
        e = e or {}
        expr = str(e.get("expr") or "").strip()
        meaning = str(e.get("meaning") or "").strip()
        if expr and meaning and len(expressions) < 10:
            quote = str(e.get("quote") or "").strip()[:120]
            t = str(e.get("time") or "").strip()
            expressions.append({"expr": expr, "meaning": meaning,
                                "quote": quote, "time": t})

    # related 确保正文含 相关笔记 节
    if related and "## 相关笔记" not in body:
        body += "\n\n## 相关笔记\n" + "\n".join(
            f"- [[{r['title']}]] — {r['reason']}" for r in related)

    # 英语表达节：插在 ## 原文 之前（若正文已由模型渲染则跳过）
    if expressions and "## 英语表达" not in body:
        sec = "\n\n## 英语表达\n" + "\n".join(
            f"- **{e['expr']}** — {e['meaning']}" +
            (f"（原句[{e['time']}s]：{e['quote']}）" if e['quote'] else "")
            for e in expressions)
        if "## 原文" in body:
            body = body.replace("## 原文", sec.strip() + "\n\n## 原文", 1)
        else:
            body += sec

    # 英文视频：完整字幕稿由程序追加（学习原文表达，逐字准确零 token 消耗）
    tr = data.get("transcript") or ""
    tl = (data.get("transcript_lang") or "").strip().lower()
    if tr and tl.startswith("en"):
        sec = "\n\n## 英文完整字幕\n\n" + tr.strip() + "\n"
        if "## 原文" in body:
            body = body.replace("## 原文", sec.strip() + "\n\n## 原文", 1)
        else:
            body += sec

    if "## 原文" not in body:
        body += f"\n\n## 原文\n[{data.get('title') or '原文'}]({data.get('url')})"

    return {"title": title, "tags": tags, "body": body,
            "summary": str(obj.get("summary") or "")[:800],
            "related": related, "expressions": expressions}
