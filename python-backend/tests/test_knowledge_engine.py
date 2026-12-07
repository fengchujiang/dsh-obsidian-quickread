# -*- coding: utf-8 -*-
"""《Andy AI Knowledge Synthesis Engine》规范符合性测试。

覆盖：主题理解 / 发散深度分支 / 整理模式分支 / 质量自检 / 外部检索装配 / 八节结构。
"""
from __future__ import annotations

import pytest

from app.services.knowledge import research as rs
from app.services.knowledge import synthesis as sy


# ---------------- 阶段 1：主题理解 ----------------

def test_understand_topics_fallback_on_ai_failure(monkeypatch):
    """AI 失败时必须降级（用标题兜底），不能抛异常阻断任务。"""
    def boom(*a, **kw):
        raise RuntimeError("AI down")

    monkeypatch.setattr(sy.llm, "chat", boom)
    note = {"path": "a.md", "title": "笔记A", "content": "正文", "tags": ["#领域/AI"]}
    out = sy.understand_topics([(note, [])])
    assert out["items"] == []
    assert "笔记A" in out["overall_subject"]
    assert "主题理解失败" in out["notes"]


def test_understand_topics_parses_json(monkeypatch):
    payload = ('{"items":[{"ref":"资料1","title":"T","core_subject":"开源 AI 工具评测",'
               '"domain":"AI","core_objects":["工具X"],"core_knowledge":["功能强"],'
               '"auxiliary":["GitHub 获取渠道"],"leads":["同类工具Y"]}],'
               '"overall_subject":"开源 AI 工具","multi_topic":false,"notes":""}')
    monkeypatch.setattr(sy.llm, "chat", lambda *a, **kw: payload)
    monkeypatch.setattr(sy.llm, "_parse_llm_json",
                        lambda s: (__import__("json").loads(s), None))
    note = {"path": "a.md", "title": "笔记A", "content": "正文", "tags": []}
    out = sy.understand_topics([(note, [])])
    assert out["overall_subject"] == "开源 AI 工具"
    assert out["items"][0]["core_subject"] == "开源 AI 工具评测"
    assert "GitHub 获取渠道" in out["items"][0]["auxiliary"]


def test_understanding_block_flags_multi_topic():
    u = {"items": [{"ref": "资料1", "title": "T", "core_subject": "主题A"}],
         "overall_subject": "A 与 B", "multi_topic": True, "notes": ""}
    blk = sy._understanding_block(u)
    assert "多个相对独立的主题" in blk
    assert "主题A" in blk


def test_understanding_block_empty_is_safe():
    blk = sy._understanding_block({})
    assert "未能完成结构化理解" in blk


# ---------------- 发散深度分支 ----------------

def test_depth_rules_source_based_forbids_external():
    rules = sy._DEPTH_RULES["source_based"]
    assert "所有主要结论必须能追溯到原始资料" in rules
    assert "不允许" in rules


def test_depth_rules_external_requires_real_research():
    rules = sy._DEPTH_RULES["external_enhanced"]
    assert "若未提供外部检索结果" in rules
    assert "不得声称已联网调研" in rules


def test_system_prompt_contains_depth_and_mode():
    p1 = sy._build_system("source_based", "fresh")
    assert "以原资料为主" in p1 and "全新整理" in p1
    p2 = sy._build_system("external_enhanced", "incremental")
    assert "外部知识补充" in p2 and "增量整理" in p2


# ---------------- 八节结构 ----------------

def test_core_sections_order():
    assert sy.CORE_SECTIONS == [
        sy.SEC_OVERVIEW, sy.SEC_SYSTEM, sy.SEC_EXPAND, sy.SEC_CROSS,
        sy.SEC_OPPORTUNITY, sy.SEC_OPEN, sy.SEC_NEXT,
    ]
    assert sy.SEC_SOURCES.startswith("# 八、")
    assert sy.SEC_DELTA.startswith("# 九、")


# ---------------- 质量自检 ----------------

def test_self_check_flags_missing_sections():
    res = sy.self_check("# 一、专题概述\n很短", mode="fresh")
    assert not res["ok"]
    assert any("缺少章节" in i for i in res["issues"])


def test_self_check_flags_fake_web_claim_without_research():
    body = "\n".join([sy.SEC_OVERVIEW, sy.SEC_SYSTEM, sy.SEC_EXPAND, sy.SEC_CROSS,
                      sy.SEC_OPPORTUNITY, sy.SEC_OPEN, sy.SEC_NEXT]) + \
        "\n据网络资料显示，该技术已被广泛采用。" + "填充" * 800
    res = sy.self_check(body, mode="fresh", research_result=None)
    assert any("未执行外部检索却出现联网表述" in i for i in res["issues"])


def test_self_check_allows_web_claim_when_researched():
    body = "\n".join([sy.SEC_OVERVIEW, sy.SEC_SYSTEM, sy.SEC_EXPAND, sy.SEC_CROSS,
                      sy.SEC_OPPORTUNITY, sy.SEC_OPEN, sy.SEC_NEXT]) + \
        "\n据网络资料显示，该技术已被广泛采用。" + "填充" * 800
    res = sy.self_check(body, mode="fresh",
                        research_result={"executed": True, "items": []})
    assert not any("未执行外部检索" in i for i in res["issues"])


def test_self_check_incremental_requires_delta_content():
    """增量记录为空/无「新增·更新·修正」要素时必须报问题。"""
    body = "\n".join([sy.SEC_OVERVIEW, sy.SEC_SYSTEM, sy.SEC_EXPAND, sy.SEC_CROSS,
                      sy.SEC_OPPORTUNITY, sy.SEC_OPEN, sy.SEC_NEXT, sy.SEC_DELTA]) + \
        "\n" + "填充" * 800
    res = sy.self_check(body, mode="incremental")
    assert any("增量更新记录内容过少" in i for i in res["issues"])


def test_self_check_incremental_accepts_real_delta():
    delta = (sy.SEC_DELTA + "\n\n- 新增知识：工具X 支持插件热加载\n"
             "- 更新内容：专题2 的性能结论按新资料修正\n- 尚未解决的问题：跨平台兼容性")
    body = "\n".join([sy.SEC_OVERVIEW, sy.SEC_SYSTEM, sy.SEC_EXPAND, sy.SEC_CROSS,
                      sy.SEC_OPPORTUNITY, sy.SEC_OPEN, sy.SEC_NEXT, delta]) + \
        "\n" + "填充" * 800
    res = sy.self_check(body, mode="incremental")
    assert not any("增量更新记录" in i for i in res["issues"])


def test_self_check_passes_on_complete_article():
    parts = [sy.SEC_OVERVIEW, "概述内容"]
    for sec in sy.SEC_SYSTEM, sy.SEC_EXPAND, sy.SEC_CROSS, sy.SEC_OPPORTUNITY, \
            sy.SEC_OPEN, sy.SEC_NEXT:
        parts += [sec, "内容" * 200]
    res = sy.self_check("\n\n".join(parts), mode="fresh")
    assert res["ok"], res["issues"]


# ---------------- 外部检索 ----------------

def test_research_returns_not_executed_without_topic():
    r = rs.research("")
    assert r["executed"] is False
    assert "核心主题" in r["error"]


def test_research_block_declares_not_executed():
    blk = rs.build_research_block({"executed": False, "error": "网络不可达"})
    assert "本次未执行外部检索" in blk
    assert "网络不可达" in blk
    assert "不得在文章中出现" in blk


def test_research_block_lists_items_with_links():
    blk = rs.build_research_block({
        "executed": True, "queries": ["q1"],
        "items": [{"title": "标题A", "url": "https://a.com/x",
                   "snippet": "摘要A", "ok": True}],
    })
    assert "[外1]" in blk and "https://a.com/x" in blk
    assert "摘要A" in blk
    assert "获取时间" in blk


def test_parse_ddg_extracts_results():
    page = (
        '<div class="links_main links_deep result__body">'
        '<h2 class="result__title">'
        '<a rel="nofollow" class="result__a" '
        'href="//duckduckgo.com/l/?uddg=https%3A%2F%2Fexample.com%2Fa&amp;rut=x">标题一</a>'
        '</h2>'
        '<a class="result__snippet" href="#">摘要一</a>'
        '</div>'
    )
    out = rs._parse_ddg(page)
    assert len(out) == 1
    title, url, snippet = out[0]
    assert title == "标题一"
    assert url == "https://example.com/a"
    assert snippet == "摘要一"


def test_parse_ddg_skips_social_hosts():
    page = (
        '<div class="result__body">'
        '<a class="result__a" href="https://twitter.com/x">t</a></div>'
        '<div class="result__body">'
        '<a class="result__a" href="https://good.com/a">g</a></div>'
    )
    out = rs._parse_ddg(page)
    urls = [u for _, u, _ in out]
    assert "https://good.com/a" in urls
    assert all("twitter.com" not in u for u in urls)


# ---------------- 增量模式文章 ----------------

def test_build_article_incremental_records_mode_and_flags():
    note = {"path": "a.md", "title": "笔记A", "content": "正文",
            "tags": ["#领域/AI"], "fm": {"source": "https://a.com/x"}}
    mat = sy.__dict__  # 仅为占位，使用真实 Material
    from app.services.knowledge.source_resolver import Material

    m = Material("web", "https://a.com/x", "网页A", text="原始内容", ok=True)
    body = "\n".join([sy.SEC_OVERVIEW, "概述"]) + "\n" + "填充" * 300
    md = sy.build_article(
        "T", "", [(note, [m])], body, [],
        mode="incremental",
        understanding={"overall_subject": "AI 工具"},
        research_result=None,
        check={"ok": False, "issues": ["缺少章节：X"]},
    )
    assert "organization_mode: 'incremental'" in md
    assert "core_subject: 'AI 工具'" in md
    assert "quality_flags:" in md
    assert sy.SEC_SOURCES in md
    assert "https://a.com/x" in md


def test_build_article_records_external_sources():
    from app.services.knowledge.source_resolver import Material

    note = {"path": "a.md", "title": "笔记A", "content": "正文", "tags": [], "fm": {}}
    m = Material("web", "https://a.com/x", "网页A", text="t", ok=True)
    body = sy.SEC_OVERVIEW + "\n内容\n" + "填充" * 300
    md = sy.build_article(
        "T", "", [(note, [m])], body, [],
        mode="fresh", understanding={},
        research_result={"executed": True,
                         "items": [{"ok": True, "url": "https://ext.com/1"}]},
    )
    assert "external_sources:" in md
    assert "https://ext.com/1" in md


def test_build_research_block_accepts_research_item_objects():
    """回归：items 是 ResearchItem 对象时必须可用（曾因当 dict 用而崩溃）。"""
    item = rs.ResearchItem(title="T", url="https://x.com/1", snippet="S", ok=True)
    blk = rs.build_research_block({"executed": True, "queries": ["q"], "items": [item]})
    assert "[外1]" in blk
    assert "https://x.com/1" in blk
    assert "摘要：S" in blk


def test_build_article_accepts_research_item_objects():
    """回归：build_article 处理 external_sources 时也要兼容对象。"""
    from app.services.knowledge.source_resolver import Material

    note = {"path": "a.md", "title": "A", "content": "x", "tags": [], "fm": {}}
    m = Material("web", "https://a.com/x", "网页A", text="t", ok=True)
    item = rs.ResearchItem(title="T", url="https://ext.com/1", ok=True)
    md = sy.build_article(
        "T", "", [(note, [m])], sy.SEC_OVERVIEW + "\n内容\n" + "填充" * 300, [],
        mode="fresh", understanding={},
        research_result={"executed": True, "items": [item]},
    )
    assert "external_sources:" in md
    assert "https://ext.com/1" in md


def test_understand_topics_handles_parse_tuple(monkeypatch):
    """回归：_parse_llm_json 返回 (obj, err) 元组，不能当裸对象用。"""
    monkeypatch.setattr(sy.llm, "chat", lambda *a, **kw: "{}")
    monkeypatch.setattr(sy.llm, "_parse_llm_json",
                        lambda s: ({"items": [{"ref": "资料1", "core_subject": "X"}],
                                    "overall_subject": "主题X", "multi_topic": False,
                                    "notes": ""}, None))
    note = {"path": "a.md", "title": "A", "content": "x", "tags": []}
    out = sy.understand_topics([(note, [])])
    assert out["overall_subject"] == "主题X"
    assert out["items"][0]["core_subject"] == "X"


def test_understand_topics_raises_when_parse_fails(monkeypatch):
    """解析返回 None 时必须降级而非静默产出空主题。"""
    monkeypatch.setattr(sy.llm, "chat", lambda *a, **kw: "not json")
    monkeypatch.setattr(sy.llm, "_parse_llm_json", lambda s: (None, "bad json"))
    note = {"path": "a.md", "title": "标题A", "content": "x", "tags": []}
    out = sy.understand_topics([(note, [])])
    assert out["items"] == []
    assert "标题A" in out["overall_subject"]
    assert "主题理解失败" in out["notes"]