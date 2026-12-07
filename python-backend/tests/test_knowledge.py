"""知识归纳离线单测（mock LLM/CLI/URL 抽取，不碰网络）。"""
from __future__ import annotations

import io
import json

import pytest

from app.services.ai import llm as llm_mod
from app.services.knowledge import summarizer
from app.services.obsidian import obsidian_cli as obs


FAKE_LLM_JSON = json.dumps({
    "title": "深度工作法精要",
    "summary": "深度工作是高强度认知工作，需要免打扰的长时段。",
    "key_points": ["深度工作创造新价值", "注意力残留降低认知质量"],
    "key_concepts": ["深度工作", "注意力残留"],
    "related": [{"title": "腾讯产品经理实践", "reason": "同为效率方法"}],
    "tags": {"domain": ["领域/AI", "领域/不存在"], "type": ["类型/知识", "类型/教程"],
             "application": ["应用/自动化", "价值/高价值"]},
    "body": ("## 核心摘要\n深度工作很关键，见 [[腾讯产品经理实践|实践笔记]] 与 [[不存在的笔记]]。\n\n"
             "## 核心知识点\n- 创造新价值\n\n## 原始来源\n手动输入内容"),
}, ensure_ascii=False)


@pytest.fixture()
def llm_mocks(monkeypatch):
    monkeypatch.setattr(llm_mod, "chat", lambda messages, **kw: FAKE_LLM_JSON)
    monkeypatch.setattr(llm_mod, "condense", lambda text, **kw: text)
    monkeypatch.setattr(obs, "link_candidates", lambda: [("00_Inbox/x.md", "腾讯产品经理实践")])
    monkeypatch.setattr(obs, "list_tags", lambda: {"领域/AI": 3})


def _mk_text_task(client, auth_headers, content="深度工作（Deep Work）是指在无干扰的状态下专注进行职业活动，"
                                                "使认知能力达到极限。这种工作方式能够创造新价值、提升技能。"):
    res = client.post("/api/v1/knowledge/tasks/text", headers=auth_headers,
                      json={"content": content})
    assert res.status_code == 200
    return res.json()["data"]


def test_text_task_lifecycle(client, auth_headers, llm_mocks, monkeypatch):
    """draft → organize（预览不写盘）→ write（写入回显路径）。"""
    created = []
    monkeypatch.setattr(obs, "create_note", lambda path, content: created.append((path, content)) or path)

    task = _mk_text_task(client, auth_headers)
    assert task["status"] == "draft"
    assert "深度工作" in task["raw_content"]
    assert created == []  # 创建阶段绝不写盘

    res = client.post(f"/api/v1/knowledge/tasks/{task['id']}/organize", headers=auth_headers)
    assert res.status_code == 200
    preview = res.json()["data"]
    assert preview["status"] == "preview"
    md = preview["result_md"]
    assert "type: 'knowledge'" in md and "status: 'organized'" in md
    assert created == []  # AI 整理阶段绝不写盘
    # 后校验：白名单外标签被滤、价值/前缀被剥、type cap=1 取首个
    tags = json.loads(preview["tags"])
    assert tags == ["领域/AI", "类型/知识", "应用/自动化"]
    assert not any(t.startswith("价值/") for t in tags)
    # 内链校验：清单外 [[不存在的笔记]] 降级纯文本；清单内保留
    assert "[[腾讯产品经理实践|实践笔记]]" in md
    assert "[[不存在的笔记]]" not in md

    res = client.post(f"/api/v1/knowledge/tasks/{task['id']}/write", headers=auth_headers,
                      json={"folder": "", "title": ""})
    assert res.status_code == 200
    data = res.json()["data"]
    assert data["note_path"] == "00_Inbox/📥 深度工作法精要.md"
    assert len(created) == 1
    # written 状态
    final = client.get(f"/api/v1/knowledge/tasks/{task['id']}", headers=auth_headers).json()["data"]
    assert final["status"] == "written"


def test_write_before_preview_rejected(client, auth_headers):
    task = _mk_text_task(client, auth_headers)
    res = client.post(f"/api/v1/knowledge/tasks/{task['id']}/write", headers=auth_headers,
                      json={})
    assert res.status_code == 409
    assert res.json()["error"]["code"] == "PKW-1005"


def test_write_conflict_surfaces_error(client, auth_headers, llm_mocks, monkeypatch):
    def boom(path, content):
        raise RuntimeError("笔记已存在，拒绝覆盖")

    task = _mk_text_task(client, auth_headers)
    client.post(f"/api/v1/knowledge/tasks/{task['id']}/organize", headers=auth_headers)
    monkeypatch.setattr(obs, "create_note", boom)
    res = client.post(f"/api/v1/knowledge/tasks/{task['id']}/write", headers=auth_headers,
                      json={})
    assert res.status_code == 502
    assert "拒绝覆盖" in res.json()["error"]["message"]


def test_docx_and_txt_upload(client, auth_headers):
    from docx import Document

    buf = io.BytesIO()
    doc = Document()
    doc.add_paragraph("番茄工作法是一种时间管理方法，用计时器分割出专注与休息的间隔。")
    doc.save(buf)
    res = client.post("/api/v1/knowledge/tasks/file", headers=auth_headers,
                      files={"file": ("番茄工作法.docx", buf.getvalue(),
                                      "application/vnd.openxmlformats-officedocument.wordprocessingml.document")})
    assert res.status_code == 200
    task = res.json()["data"]
    assert task["source_type"] == "file"
    assert "番茄工作法" in task["raw_content"]

    res = client.post("/api/v1/knowledge/tasks/file", headers=auth_headers,
                      files={"file": ("笔记.md", "Markdown 笔记内容：知识管理是组织竞争力的核心。".encode("utf-8"),
                                      "text/markdown")})
    assert res.status_code == 200
    assert "知识管理" in res.json()["data"]["raw_content"]

    # 不支持的类型 → 参数错误包络（PKW-1004）
    res = client.post("/api/v1/knowledge/tasks/file", headers=auth_headers,
                      files={"file": ("a.exe", b"MZ...", "application/octet-stream")})
    assert res.status_code == 400
    body = res.json()
    assert body["ok"] is False
    assert body["error"]["code"] == "PKW-1004"
    assert "不支持" in body["error"]["message"]


def test_url_task_uses_extractor(client, auth_headers, monkeypatch):
    from app.services.link_collection import router as router_mod

    def fake_fetch(url, sessdata=""):
        return {"url_type": "weixin", "url": url, "title": "公众号文章",
                "author": "作者", "publish_date": "2026-11-13",
                "content": "这是一篇关于时间管理的长文内容，超过十个字符。",
                "images": []}

    monkeypatch.setattr(router_mod, "fetch", fake_fetch)
    res = client.post("/api/v1/knowledge/tasks/url", headers=auth_headers,
                      json={"url": "https://mp.weixin.qq.com/s/abc"})
    assert res.status_code == 200
    task = res.json()["data"]
    assert task["source_type"] == "url"
    assert "时间管理" in task["raw_content"]

    # 抽取失败 → 明确报错（不落任务）
    def bad_fetch(url, sessdata=""):
        return {"url_type": "webpage", "url": url, "needs_manual": True,
                "reason": "页面反爬"}

    monkeypatch.setattr(router_mod, "fetch", bad_fetch)
    res = client.post("/api/v1/knowledge/tasks/url", headers=auth_headers,
                      json={"url": "https://example.com/x"})
    assert res.status_code == 502
    assert "页面反爬" in res.json()["error"]["message"]


def test_summarize_unit_and_note_template(llm_mocks):
    note = summarizer.summarize("原始内容" * 100, source_url="https://example.com/a",
                                link_titles=["腾讯产品经理实践"],
                                tag_counts={"领域/AI": 3})
    assert note["title"] == "深度工作法精要"
    assert "类型/知识" in note["tags"]
    md = summarizer.build_knowledge_note(note, source_url="https://example.com/a")
    assert md.startswith("---\ntitle: '深度工作法精要'")
    assert "type: 'knowledge'" in md and "status: 'organized'" in md
    assert "https://example.com/a" in md


def test_ai_test_endpoint(client, auth_headers, monkeypatch):
    monkeypatch.setattr(llm_mod, "chat",
                        lambda messages, **kw: "正常")
    res = client.post("/api/v1/settings/test/ai", headers=auth_headers)
    assert res.status_code == 200
    data = res.json()["data"]
    assert data["ok"] is True and data["latency_ms"] >= 0

    def llm_error(messages, **kw):
        raise llm_mod.LLMError("未配置 DeepSeek API Key")

    monkeypatch.setattr(llm_mod, "chat", llm_error)
    res = client.post("/api/v1/settings/test/ai", headers=auth_headers)
    assert res.json()["data"]["ok"] is False
    assert "API Key" in res.json()["data"]["error"]
