# -*- coding: utf-8 -*-
"""知识归纳 AI 生成层：原始内容 → 结构化笔记（预览态，不写盘）。

复用 llm.py 的：DeepSeek 调用 / 长文 condense / 四级 JSON 修复链 /
标签白名单 / 内链校验 / 内链候选清单。
"""
from __future__ import annotations

import json

from ..ai import llm

_SYSTEM = """你是知识管理助手，为 Obsidian 知识库生成「知识归纳」笔记。严格输出一个 JSON 对象（不要 markdown 代码块包裹），字段：
{
 "title": "≤40字的笔记标题（概括内容主题，可精简原标题）",
 "summary": "3-5句核心摘要，高度提炼内容价值",
 "key_points": ["3-6条核心知识点，每条一句话，信息密度高"],
 "key_concepts": ["2-6个关键概念词（名词）"],
 "related": [{"title": "已有笔记标题原文", "reason": "一句话关联理由"}],
 "tags": {"domain": ["从领域词表选1-2个"], "type": ["从类型词表选恰好1个"], "application": ["从应用词表选0-2个"]},
 "body": "完整 markdown 正文"
}

【标签铁律】
- 只能从给出的词表中选择标签，禁止创造新标签
- 严禁使用任何「价值/」前缀的标签（价值标签由用户手动添加）
- type 必须恰好 1 个；domain 1-2 个；application 0-2 个

【内链铁律】
- 正文中提到的概念/工具/方法若与「已有笔记清单」中的标题对应，用 [[标题|别名]] 织入正文
- 只能链接清单中存在的标题，严禁链接清单外的标题（不得产生幽灵链接）
- 宁缺毋滥：不相关就不加；若清单为空则 related=[] 且不使用任何内链

【正文结构（body，不含 frontmatter，不写一级标题）】
## 核心摘要
（summary 的扩写，2-3 段，相关处织入[[内链]]）
## 核心知识点
（每条一个 - 列表项，可加粗关键概念）
## 关键概念
（每个概念一行：**概念** — 一句话解释）
## 详细内容
（对原始内容的结构化重述：保留重要细节、数据与论证脉络，按逻辑分小节；信息量大时宁可精炼不可遗漏关键事实）
## 实践应用
（内容对实际工作的可操作启示，2-4 条；确无则写一句"暂无明确实践建议"）
## 原始来源
（有链接给 [来源标题](链接)；无链接写"手动输入内容"）

【知识归纳铁律】
- 忠于原始内容，禁止编造事实；材料信息不足时在摘要中注明"信息有限"
- 原始内容为空或极短时：title 写"空内容笔记"，body 给出引导语，不硬造知识"""


def summarize(raw_text: str, source_url: str = "",
              link_titles=None, tag_counts=None) -> dict:
    """生成知识归纳笔记。返回 {title, tags, body, summary, key_points, key_concepts, related}。

    失败抛 llm.LLMError。本函数不写盘（预览态；写入由 write_note 完成）。
    """
    titles = sorted(set(link_titles or []))
    vocab = (f"【领域词表】{'、'.join(llm.DOMAIN_VOCAB)}\n"
             f"【类型词表】{'、'.join(llm.TYPE_VOCAB)}\n"
             f"【应用词表】{'、'.join(llm.APP_VOCAB)}\n"
             f"【库中已有标签】{json.dumps(tag_counts or {}, ensure_ascii=False)}")
    source_line = f"\n\n【原始链接】{source_url}" if source_url else ""
    user = (f"{vocab}\n\n【已有笔记标题清单（内链只能从中选）】\n"
            + ("\n".join(titles) if titles else "（空——不使用任何内链，related=[]）")
            + source_line
            + "\n\n【原始内容】\n" + llm.condense(raw_text or ""))

    raw, obj, last_err = "", None, None
    for attempt in range(3):  # JSON 偶发损坏时降温度重试
        raw = llm.chat([{"role": "system", "content": _SYSTEM},
                        {"role": "user", "content": user}],
                       json_mode=True, temperature=1.1 if attempt == 0 else 0.8)
        obj, last_err = llm._parse_llm_json(raw)
        if obj is not None:
            break
    if obj is None:
        raise llm.LLMError(f"JSON 解析失败（已重试3次）: {last_err} :: {raw[:200]}")

    # ---- 公共后校验（代码强制，不信任模型输出） ----
    import re as _re

    tags = llm.sanitize_tags(obj.get("tags"))
    title = _re.sub(r"\s+", " ", str(obj.get("title") or "未命名笔记")).strip()[:60]
    body = str(obj.get("body") or "").strip()
    titles_set = set(titles)
    body = llm.sanitize_links(body, titles_set)
    related = llm.filter_related(obj.get("related"), titles_set)

    # related 非空时确保正文含「相关知识」节
    if related and "## 相关知识" not in body:
        body += "\n\n## 相关知识\n" + "\n".join(
            f"- [[{r['title']}]] — {r['reason']}" for r in related)
    if "## 原始来源" not in body:
        body += (f"\n\n## 原始来源\n[{source_url}]({source_url})" if source_url
                 else "\n\n## 原始来源\n手动输入内容")

    return {
        "title": title,
        "tags": tags,
        "body": body,
        "summary": str(obj.get("summary") or "")[:800],
        "key_points": [str(k)[:200] for k in (obj.get("key_points") or [])][:6],
        "key_concepts": [str(k)[:60] for k in (obj.get("key_concepts") or [])][:6],
        "related": related,
    }


def build_knowledge_note(note: dict, source_url: str = "") -> str:
    """组装完整笔记 Markdown（默认 YAML 模板：type: knowledge / status: organized）。"""
    import datetime

    def q(v):
        return "'" + str(v).replace("'", "''") + "'"

    def _now():
        return datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    frontmatter = "\n".join([
        "---",
        f"title: {q(note.get('title') or '')}",
        f"created: {q(datetime.date.today().isoformat())}",
        "tags: [" + ", ".join(q(t) for t in note.get("tags", [])) + "]",
        f"source: {q(source_url or '手动输入')}",
        "type: 'knowledge'",
        "status: 'organized'",
        "---", "",
    ])
    meta = ""
    kp = note.get("key_points") or []
    if note.get("summary") or kp:
        meta += f"\n> [!info] 归纳于 {_now()}\n"
        if note.get("summary"):
            meta += f"> {note['summary']}\n"
    return frontmatter + meta + "\n" + (note.get("body") or "").strip() + "\n"
