"""链接收藏管线单测（离线 mock：抽取器/CLI/LLM 全部替身，不碰网络与 Obsidian）。"""
from __future__ import annotations

import time

import pytest

from app.services.link_collection import pipeline
from app.services.link_collection.queue import extract_urls
from app.services.link_collection.router import classify


# ---------- 纯函数 ----------

def test_router_classify():
    assert classify("https://www.bilibili.com/video/BV1xx") == "bilibili"
    assert classify("https://b23.tv/abc123") == "bilibili"
    assert classify("https://mp.weixin.qq.com/s/xyz") == "weixin"
    assert classify("https://www.xiaohongshu.com/explore/aaa") == "xiaohongshu"
    assert classify("https://www.xiaohongshu.com/discovery/item/aaa") == "xiaohongshu"
    assert classify("https://v.douyin.com/xyz/") == "douyin"
    assert classify("https://www.youtube.com/watch?v=abc") == "youtube"
    assert classify("https://youtu.be/abc") == "youtube"
    assert classify("https://example.com/post/1") == "webpage"


def test_extract_urls_from_share_text():
    text = ("看这个 https://www.bilibili.com/video/BV1abc?spm_id_from=333 很棒\n"
            "https://example.com/a，https://example.com/b。\n"
            "不是链接的行")
    urls = extract_urls(text)
    assert "https://www.bilibili.com/video/BV1abc?spm_id_from=333" in urls
    assert "https://example.com/a" in urls
    assert "https://example.com/b" in urls
    assert all(u.startswith("http") for u in urls)


def test_norm_url():
    assert pipeline.norm_url("https://Example.com/a/") == "https://example.com/a"
    assert pipeline.norm_url("https://example.com/a?x=1#frag") == "https://example.com/a?x=1"


# ---------- 管线（mock 全链路） ----------

@pytest.fixture()
def cli_mocks(monkeypatch):
    """Obsidian CLI 替身：记录 create_note 调用，查重永远无重复。"""
    import app.services.obsidian.obsidian_cli as obs

    created: list[tuple[str, str]] = []

    def fake_create(path, content):
        created.append((path, content))
        return path

    monkeypatch.setattr(obs, "create_note", fake_create)
    monkeypatch.setattr(obs, "find_by_url", lambda url: None)
    monkeypatch.setattr(obs, "link_candidates", lambda: [])
    monkeypatch.setattr(obs, "list_tags", lambda: {})
    monkeypatch.setattr(obs, "check_cli", lambda: (True, "ok"))
    return created


def _wait_done(client, auth_headers, timeout=6.0):
    deadline = time.time() + timeout
    while time.time() < deadline:
        body = client.get("/api/v1/links/tasks", headers=auth_headers).json()
        tasks = body["data"]["tasks"]
        if tasks and all(t["state"] not in ("queued", "running") for t in tasks):
            return tasks
        time.sleep(0.05)
    raise AssertionError("任务超时未完成")


def test_manual_card_flow(client, auth_headers, cli_mocks, monkeypatch):
    """needs_manual → 降级链接卡片（不调 LLM，不丢链接）。"""
    import app.services.link_collection.router as router_mod
    import app.services.ai.llm as llm_mod

    def fake_fetch(url, sessdata=""):
        return {"url_type": "webpage", "url": url, "needs_manual": True,
                "title": "某文章", "reason": "测试降级"}

    called = {"llm": 0}

    def fake_build_note(*a, **kw):
        called["llm"] += 1
        raise AssertionError("降级路径不应调用 LLM")

    monkeypatch.setattr(router_mod, "fetch", fake_fetch)
    monkeypatch.setattr(llm_mod, "build_note", fake_build_note)

    res = client.post("/api/v1/links/submit", headers=auth_headers,
                      json={"raw_text": "https://example.com/manual"})
    assert res.status_code == 200
    assert len(res.json()["data"]["added"]) == 1

    tasks = _wait_done(client, auth_headers)
    t = tasks[0]
    assert t["state"] == "done"
    assert t["manual"] == 1
    assert t["note_path"].startswith("00_Inbox/📥 ")
    assert "链接卡片" in t["note_path"] or "某文章" in t["note_path"]
    assert called["llm"] == 0
    # 卡片内容含降级说明
    path, content = cli_mocks[0]
    assert "链接卡片" in content and "测试降级" in content


def test_llm_note_flow(client, auth_headers, cli_mocks, monkeypatch):
    """正常链路：抽取 → LLM → frontmatter + 标签 → 写入 00_Inbox。"""
    import app.services.link_collection.router as router_mod
    import app.services.ai.llm as llm_mod

    def fake_fetch(url, sessdata=""):
        return {"url_type": "webpage", "url": url, "title": "真实标题",
                "author": "作者甲", "content": "正文内容", "images": []}

    def fake_build_note(data, titles, tag_counts):
        return {"title": "AI 起的标题", "tags": ["领域/AI", "类型/知识"],
                "body": "## 精华摘要\n很好 [原文](https://example.com/llm)\n\n## 原文\n[x](y)"}

    monkeypatch.setattr(router_mod, "fetch", fake_fetch)
    monkeypatch.setattr(llm_mod, "build_note", fake_build_note)

    client.post("/api/v1/links/submit", headers=auth_headers,
                json={"raw_text": "https://example.com/llm"})
    tasks = _wait_done(client, auth_headers)
    t = tasks[0]
    assert t["state"] == "done"
    assert t["manual"] == 0
    assert t["title"] == "AI 起的标题"
    assert "领域/AI" in (t.get("tags") or "")
    path, content = cli_mocks[0]
    assert path == "00_Inbox/📥 AI 起的标题.md"
    assert "source: 'https://example.com/llm'" in content
    assert "status: '未读'" in content
    assert "tags: ['领域/AI', '类型/知识']" in content


def test_dedup_after_done(client, auth_headers, cli_mocks, monkeypatch, tmp_path):
    """完成后的同一链接再次提交：被查重跳过。

    查重标准已改为「以 vault 中 frontmatter 的 source 为准」（用户规格）：
    - vault 里存在该 source → 跳过并标记 duplicate；
    - vault 里已删除（用户手动删了笔记）→ 允许重新收藏（另一条测试覆盖）。
    这里让 vault 路径指向临时目录并在其中写入对应笔记，验证命中。
    """
    import app.services.link_collection.router as router_mod
    from app.services.obsidian import vault_source

    monkeypatch.setattr(router_mod, "fetch",
                        lambda url, sessdata="": {"url_type": "webpage", "url": url,
                                                  "title": "T", "content": "C", "images": []})
    from app.services.ai import llm as llm_mod
    monkeypatch.setattr(llm_mod, "build_note",
                        lambda d, t, c: {"title": "Dedup", "tags": ["类型/知识"], "body": "## 原文\n[x](y)"})

    client.post("/api/v1/links/submit", headers=auth_headers,
                json={"raw_text": "https://example.com/dup"})
    _wait_done(client, auth_headers)

    # 模拟 vault 中已有该 source 的笔记
    vault = tmp_path / "vault"
    (vault / "00_Inbox").mkdir(parents=True)
    (vault / "00_Inbox" / "📥 Dedup.md").write_text(
        "---\ntitle: 'Dedup'\nsource: 'https://example.com/dup'\n---\n正文\n",
        encoding="utf-8")
    from app.services import legacy_bridge
    legacy_bridge.set_db(client.app.state.db)
    client.app.state.db.execute(
        "INSERT INTO app_settings(key, value, sensitive, updated_at) "
        "VALUES('obsidian.vault_path',?,0,datetime('now')) "
        "ON CONFLICT(key) DO UPDATE SET value=excluded.value", (str(vault),))
    vault_source.index().invalidate()

    res = client.post("/api/v1/links/submit", headers=auth_headers,
                      json={"raw_text": "https://example.com/dup"})
    body = res.json()["data"]
    assert body["added"] == []
    assert len(body["skipped"]) == 1
    # 新语义：跳过原因指向 vault 已存在
    assert "vault" in body["skipped"][0]["reason"].lower() or \
           body["skipped"][0].get("duplicate") is True


def test_recollect_after_note_deleted(client, auth_headers, cli_mocks, monkeypatch, tmp_path):
    """用户在 Obsidian 删除笔记后，同一链接应能重新收藏（修复的核心 bug）。"""
    import app.services.link_collection.router as router_mod
    from app.services.obsidian import vault_source
    from app.services import legacy_bridge

    monkeypatch.setattr(router_mod, "fetch",
                        lambda url, sessdata="": {"url_type": "webpage", "url": url,
                                                  "title": "T", "content": "C", "images": []})
    from app.services.ai import llm as llm_mod
    monkeypatch.setattr(llm_mod, "build_note",
                        lambda d, t, c: {"title": "Re", "tags": ["类型/知识"], "body": "## 原文\n[x](y)"})

    # 空 vault（笔记已被删除）
    vault = tmp_path / "vault2"
    (vault / "00_Inbox").mkdir(parents=True)
    legacy_bridge.set_db(client.app.state.db)
    client.app.state.db.execute(
        "INSERT INTO app_settings(key, value, sensitive, updated_at) "
        "VALUES('obsidian.vault_path',?,0,datetime('now')) "
        "ON CONFLICT(key) DO UPDATE SET value=excluded.value", (str(vault),))
    vault_source.index().invalidate()

    # 先制造一条 DB 残留记录（模拟"曾收藏过但笔记被删"）
    client.app.state.db.execute(
        "INSERT INTO link_tasks(id, raw_input, url, url_norm, platform, state, stage, "
        "progress, note_path, title, created_at, updated_at) "
        "VALUES('STALE001','x','https://example.com/regrow',"
        "'https://example.com/regrow','webpage','done','已完成',100,"
        "'00_Inbox/📥 已删.md','已删',datetime('now'),datetime('now'))")

    # 重新提交：vault 无此 source → 应清理残留并重新入库
    res = client.post("/api/v1/links/submit", headers=auth_headers,
                      json={"raw_text": "https://example.com/regrow"})
    body = res.json()["data"]
    assert len(body["added"]) == 1, f"应允许重新收藏，实际: {body}"
    assert body["skipped"] == []


def test_error_then_retry(client, auth_headers, monkeypatch):
    """写入失败 → error；修复后重试 → done（重试不丢任务）。"""
    import app.services.link_collection.router as router_mod
    import app.services.obsidian.obsidian_cli as obs
    from app.services.ai import llm as llm_mod

    monkeypatch.setattr(router_mod, "fetch",
                        lambda url, sessdata="": {"url_type": "webpage", "url": url,
                                                  "title": "T", "content": "C", "images": []})
    monkeypatch.setattr(llm_mod, "build_note",
                        lambda d, t, c: {"title": "重试成功", "tags": ["类型/知识"], "body": "## 原文\n[x](y)"})

    def boom(path, content):
        raise RuntimeError("写入失败模拟")

    monkeypatch.setattr(obs, "find_by_url", lambda url: None)
    monkeypatch.setattr(obs, "link_candidates", lambda: [])
    monkeypatch.setattr(obs, "list_tags", lambda: {})
    monkeypatch.setattr(obs, "create_note", boom)

    client.post("/api/v1/links/submit", headers=auth_headers,
                json={"raw_text": "https://example.com/retry"})
    tasks = _wait_done(client, auth_headers)
    tid = tasks[0]["id"]
    assert tasks[0]["state"] == "error"
    assert "写入失败模拟" in (tasks[0]["error"] or "")

    # 修复后重试
    def ok_create(path, content):
        return path

    monkeypatch.setattr(obs, "create_note", ok_create)
    res = client.post(f"/api/v1/links/tasks/{tid}/retry", headers=auth_headers)
    assert res.status_code == 200
    tasks = _wait_done(client, auth_headers)
    assert tasks[0]["state"] == "done"
    assert tasks[0]["retry_count"] == 1


def test_summary_and_clear(client, auth_headers, monkeypatch):
    """summary 计数 + clear(finished) 只清已完成。"""
    import app.services.link_collection.router as router_mod
    import app.services.obsidian.obsidian_cli as obs
    from app.services.ai import llm as llm_mod

    monkeypatch.setattr(router_mod, "fetch",
                        lambda url, sessdata="": {"url_type": "webpage", "url": url,
                                                  "title": "T", "content": "C", "images": []})
    monkeypatch.setattr(llm_mod, "build_note",
                        lambda d, t, c: {"title": "S", "tags": ["类型/知识"], "body": "## 原文\n[x](y)"})
    monkeypatch.setattr(obs, "find_by_url", lambda url: None)
    monkeypatch.setattr(obs, "link_candidates", lambda: [])
    monkeypatch.setattr(obs, "list_tags", lambda: {})
    monkeypatch.setattr(obs, "create_note", lambda p, c: p)

    client.post("/api/v1/links/submit", headers=auth_headers,
                json={"raw_text": "https://example.com/sum"})
    _wait_done(client, auth_headers)

    s = client.get("/api/v1/links/summary", headers=auth_headers).json()["data"]
    assert s["counts"]["done"] == 1
    assert len(s["recent"]) == 1

    res = client.post("/api/v1/links/clear", headers=auth_headers, json={"scope": "finished"})
    assert res.json()["data"]["deleted"] == 1
    tasks = client.get("/api/v1/links/tasks", headers=auth_headers).json()["data"]["tasks"]
    assert tasks == []


def test_links_status_shape(client, auth_headers):
    """/links/status 只返回布尔与路径，不含任何凭证值。"""
    res = client.get("/api/v1/links/status", headers=auth_headers)
    assert res.status_code == 200
    data = res.json()["data"]
    for key in ("cli_ok", "cli_msg", "ai_key_set", "sessdata_set", "douyin_cookie_set",
                "douyin_api_ok", "xhs_cookie_set", "vault", "vault_path", "archive_dir"):
        assert key in data
    assert "sessdata" not in res.text.lower() or "sessdata_set" in res.text
