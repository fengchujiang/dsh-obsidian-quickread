# -*- coding: utf-8 -*-
"""知识归纳改版单测：source 解析 / 文章装配 / 思维导图 / 关联回填 / 任务流转。"""
from __future__ import annotations

import json
import os
from pathlib import Path

import pytest

from app.services.knowledge import linker, source_resolver as sr, synthesis


# ---------------- source 解析 ----------------

def test_parse_source_string_url():
    refs = sr.parse_source_field("https://mp.weixin.qq.com/s/abc")
    assert len(refs) == 1
    assert refs[0].kind == "web"


def test_parse_source_placeholder_ignored():
    for val in ("", "手动输入", "无", None, "  "):
        assert sr.parse_source_field(val) == []


def test_parse_source_array_and_dict():
    refs = sr.parse_source_field([
        "https://a.com/x",
        {"url": "https://b.com/y", "title": "B"},
        "Sources/Agent Research.pdf",
    ])
    kinds = [r.kind for r in refs]
    assert kinds == ["web", "web", "vault_file"]


def test_parse_source_text_note():
    refs = sr.parse_source_field("《人类简史》纸质书第 3 章")
    assert len(refs) == 1 and refs[0].kind == "text"


def test_has_source():
    assert sr.has_source({"source": "https://a.com"})
    assert not sr.has_source({"source": "手动输入"})
    assert not sr.has_source({})
    assert not sr.has_source(None)


def test_vault_file_read_md(tmp_path):
    vault = tmp_path / "vault"
    (vault / "Sources").mkdir(parents=True)
    (vault / "Sources" / "a.md").write_text("---\ntitle: x\n---\n正文原文内容", encoding="utf-8")
    mat = sr.resolve_source(sr.SourceRef("vault_file", "Sources/a.md"), str(vault))
    assert mat.ok
    assert "正文原文内容" in mat.text
    assert "title: x" not in mat.text        # frontmatter 已剥离


def test_vault_file_missing(tmp_path):
    vault = tmp_path / "vault"
    vault.mkdir()
    mat = sr.resolve_source(sr.SourceRef("vault_file", "nope.md"), str(vault))
    assert not mat.ok and "不存在" in mat.error


def test_vault_file_path_escape_rejected(tmp_path):
    vault = tmp_path / "vault"
    vault.mkdir()
    outside = tmp_path / "secret.txt"
    outside.write_text("secret", encoding="utf-8")
    mat = sr.resolve_source(sr.SourceRef("vault_file", "../secret.txt"), str(vault))
    assert not mat.ok and "超出 Vault 范围" in mat.error


def test_text_source_material():
    mat = sr.resolve_source(sr.SourceRef("text", "某本书第3章"), "")
    assert mat.ok and "第3章" in mat.text


def test_material_cache_reuse(tmp_path):
    vault = tmp_path / "v"
    vault.mkdir()
    (vault / "a.md").write_text("内容", encoding="utf-8")
    cache: dict = {}
    ref = sr.SourceRef("vault_file", "a.md")
    m1 = sr.resolve_source(ref, str(vault), cache)
    m2 = sr.resolve_source(ref, str(vault), cache)
    assert m1 is m2


def test_describe_materials():
    ms = [sr.Material("web", "u1", "ok", text="a" * 10, ok=True),
          sr.Material("web", "u2", ok=False, error="失败")]
    d = sr.describe_materials(ms)
    assert d["total"] == 2 and d["ok"] == 1 and d["failed"] == 1


# ---------------- 文章装配 ----------------

def _note(path="00_Inbox/A.md", title="笔记A", tags=None, content="笔记正文"):
    return {"path": path, "title": title, "tags": tags or ["#领域/AI"],
            "content": content, "fm": {"source": "https://a.com/x"}}


def test_build_article_links_sources_without_body():
    """0.14.0：原始资料只保留链接引用，不再搬入原文正文。"""
    raw = "这是用户粘贴的原文，必须逐字保留。\n第二段内容。"
    mat = sr.Material("web", "https://a.com/x", "网页A", text="网页正文材料", ok=True)
    md = synthesis.build_article("知识专题_测试", raw, [(_note(), [mat])],
                                 "# 二、知识专题\n\n内容", ["相关笔记1"])
    # 原文正文不应出现在文章里
    assert "网页正文材料" not in md
    assert "第二段内容" not in md
    # 但来源链接与结构必须在
    assert "# 八、原始资料与来源" in md
    assert "https://a.com/x" in md
    assert "[[笔记A]]" in md
    assert "[[相关笔记1]]" in md
    assert "source_notes:" in md
    assert "## 相关知识" in md


def test_build_article_marks_note_without_source():
    md = synthesis.build_article("T", "", [(_note(), [])], "# 二、知识专题\n内容", [])
    assert "无外部来源" in md


def test_build_article_records_failed_source():
    bad = sr.Material("web", "https://bad.com", ok=False, error="抓取失败：超时")
    md = synthesis.build_article("T", "", [(_note(), [bad])], "x", [])
    assert "未能读取" in md and "抓取失败：超时" in md


def test_clean_sections_restores_missing_headings():
    raw = "# 二、核心知识体系\n内容A\n# 四、跨领域知识关联\n内容B"
    md = synthesis._clean_sections(raw)
    for h in (synthesis.SEC_OVERVIEW, synthesis.SEC_SYSTEM, synthesis.SEC_EXPAND,
              synthesis.SEC_CROSS, synthesis.SEC_OPPORTUNITY, synthesis.SEC_OPEN,
              synthesis.SEC_NEXT):
        assert h in md
    assert "本次分析未能生成该章节" in md


def test_clean_sections_incremental_adds_delta_section():
    md = synthesis._clean_sections("# 一、专题概述\n内容", mode="incremental")
    assert synthesis.SEC_DELTA in md


def test_clean_sections_strips_code_fence():
    md = synthesis._clean_sections("```markdown\n# 二、知识专题\nx\n```")
    assert not md.startswith("```")


# ---------------- 思维导图 ----------------

def test_mindmap_outline_structure():
    sections = ("# 二、核心知识体系\n\n## 专题1：AI Agent\n1. 核心概念解释\n2. 关键技术要点\n\n"
                "## 专题2：记忆机制\n- 短期记忆\n- 长期记忆\n\n"
                "# 三、深度分析与知识扩展\n## 理论基础\n## 相关工具\n"
                "# 四、跨领域知识关联\n## 自动化\n"
                "# 五、潜在机会与研究方向\n## 机会一\n"
                "# 六、待解决问题\n## 问题一\n"
                "# 七、后续学习与研究建议\n## 待补充\n")
    md = synthesis.build_mindmap_outline("测试专题", sections)
    # Advanced Mindmap 通过 ```markmap 代码块渲染（实测插件注册的处理器）
    assert "```markmap" in md
    assert "# 测试专题" in md
    assert "## AI Agent" in md and "## 记忆机制" in md
    assert "## 知识扩展方向" in md and "## 跨领域关联" in md
    assert "## 潜在机会" in md and "## 后续研究" in md


def test_mindmap_outline_empty():
    md = synthesis.build_mindmap_outline("空专题", "")
    assert "空专题" in md and "未从正文提炼出分支" in md


# ---------------- 关联检索与回填 ----------------

def test_find_related_by_tag_and_title():
    vault_notes = [
        {"path": "a.md", "title": "AI Agent 架构", "tags": ["#领域/AI"]},
        {"path": "b.md", "title": "无关笔记", "tags": ["#领域/营销"]},
        {"path": "c.md", "title": "Agent 记忆机制", "tags": ["#领域/AI"]},
    ]
    selected = [{"path": "s.md", "title": "AI Agent 研究", "tags": ["#领域/AI"]}]
    rel = linker.find_related(vault_notes, selected, {"s.md"}, limit=5)
    paths = [r["path"] for r in rel]
    assert "a.md" in paths and "c.md" in paths
    assert "b.md" not in paths


def test_backlink_added_then_idempotent(tmp_path, monkeypatch):
    # 模拟 Obsidian CLI 可用（生产环境走 CLI 写入，避免文件被 Obsidian 占用）
    from app.services.obsidian import obsidian_cli as obs

    def fake_create(path, content):
        full = tmp_path / "v" / path.replace("/", os.sep)
        full.parent.mkdir(parents=True, exist_ok=True)
        full.write_text(content, encoding="utf-8")

    monkeypatch.setattr(obs, "create_note", fake_create)

    vault = tmp_path / "v"
    vault.mkdir()
    note = vault / "a.md"
    note.write_text("---\ntitle: A\n---\n\n正文\n", encoding="utf-8")
    backups = tmp_path / "bk"

    r1 = linker.add_backlink(str(vault), "a.md", "新专题", str(backups))
    assert r1["ok"] and r1["action"] == "added"
    text = note.read_text(encoding="utf-8")
    assert "## 相关知识" in text and "[[新专题]]" in text
    assert "title: A" in text                      # 原 frontmatter 未被破坏
    assert (backups / "a.md.bak").is_file()        # 有备份

    r2 = linker.add_backlink(str(vault), "a.md", "新专题", str(backups))
    assert r2["action"] == "already"               # 不重复添加
    assert note.read_text(encoding="utf-8").count("[[新专题]]") == 1


def test_backlink_into_existing_section(tmp_path, monkeypatch):
    from app.services.obsidian import obsidian_cli as obs

    def fake_create(path, content):
        full = tmp_path / "v" / path.replace("/", os.sep)
        full.parent.mkdir(parents=True, exist_ok=True)
        full.write_text(content, encoding="utf-8")

    monkeypatch.setattr(obs, "create_note", fake_create)

    vault = tmp_path / "v"
    vault.mkdir()
    note = vault / "a.md"
    note.write_text("正文\n\n## 相关知识\n\n- [[旧笔记]]\n\n## 其他\n内容\n",
                    encoding="utf-8")
    linker.add_backlink(str(vault), "a.md", "新专题", str(tmp_path / "bk"))
    text = note.read_text(encoding="utf-8")
    assert "[[旧笔记]]" in text and "[[新专题]]" in text
    assert text.index("[[新专题]]") < text.index("## 其他")   # 插入到区块内


def test_backlink_missing_note(tmp_path):
    vault = tmp_path / "v"
    vault.mkdir()
    r = linker.add_backlink(str(vault), "nope.md", "T", str(tmp_path / "bk"))
    assert not r["ok"] and r["action"] == "missing"


# ---------------- 任务流转（mock AI 与 CLI） ----------------

@pytest.fixture()
def job_env(client, tmp_path, monkeypatch):
    """构造带 vault 的任务环境：mock LLM 输出与 Obsidian 写入。"""
    from app.services import legacy_bridge
    from app.services.knowledge import jobs as jobs_mod
    from app.services.obsidian import obsidian_cli as obs

    vault = tmp_path / "vault"
    (vault / "00_Inbox").mkdir(parents=True)
    (vault / "00_Inbox" / "A.md").write_text(
        "---\ntitle: '笔记A'\nsource: 'https://a.com/x'\ntags: ['领域/AI']\n---\n正文A\n",
        encoding="utf-8")
    (vault / "00_Inbox" / "B.md").write_text(
        "---\ntitle: '笔记B'\ntags: ['领域/AI']\n---\n正文B（无 source）\n",
        encoding="utf-8")
    # 第三篇：未被选中，但与主题同标签 → 应获得回填链接
    (vault / "00_Inbox" / "C.md").write_text(
        "---\ntitle: '笔记C 相关'\ntags: ['领域/AI']\n---\n正文C\n",
        encoding="utf-8")

    legacy_bridge.set_db(client.app.state.db)
    client.app.state.db.execute(
        "INSERT INTO app_settings(key, value, sensitive, updated_at) "
        "VALUES('obsidian.vault_path',?,0,datetime('now')) "
        "ON CONFLICT(key) DO UPDATE SET value=excluded.value", (str(vault),))

    # mock 配置读取
    monkeypatch.setattr(obs, "load_config",
                        lambda: {"vault_path": str(vault), "raw_quotes": False,
                                 "summary_dir": "07_Summary"})
    created: list[tuple[str, str]] = []

    def fake_create(path, content):
        full = vault / path.replace("/", os.sep)
        full.parent.mkdir(parents=True, exist_ok=True)
        full.write_text(content, encoding="utf-8")
        created.append((path, content))

    monkeypatch.setattr(obs, "create_note", fake_create)

    # mock 原始资料读取（避免真联网）
    monkeypatch.setattr(sr, "_read_web",
                        lambda ref: sr.Material("web", ref, "网页A",
                                                text="网页原始正文材料", ok=True))
    # mock 交叉分析（不调用真实 AI）
    monkeypatch.setattr(synthesis, "cross_analyze",
                        lambda *a, **kw: (
                            "# 二、知识专题\n\n## 专题1：AI Agent\n1. 核心概念\n2. 关键技术\n\n"
                            "# 三、知识扩展\n## 理论基础\n"
                            "# 四、跨领域知识关联\n## 自动化\n"
                            "# 五、潜在机会与研究方向\n## 机会一\n"
                            "# 六、后续学习路径\n## 待补充\n"))
    # 插件检测：默认无插件
    monkeypatch.setattr(jobs_mod.KnowledgeJobQueue, "_detect_mindmap_plugin",
                        staticmethod(lambda vault: ""))
    return {"vault": vault, "created": created, "db": client.app.state.db,
            "queue": client.app.state.kjobs}


def test_job_runs_success(job_env):
    import time

    q = job_env["queue"]
    job = q.create("manual", "粘贴的原文内容", ["00_Inbox/A.md", "00_Inbox/B.md"])
    assert not job["duplicate"]
    job_id = job["job"]["id"]
    # create() 已入队，后台 worker 会执行；轮询等待完成（最多 20s）
    for _ in range(200):
        detail = q.get(job_id)
        if detail["status"] in ("success", "partial_success", "failed"):
            break
        time.sleep(0.1)

    detail = q.get(job_id)
    assert detail["status"] in ("success", "partial_success")
    kinds = {o["kind"]: o for o in detail["outputs"]}
    assert kinds["article"]["status"] == "success"
    # 命名规范：07_Summary/知识归纳-{≤25字标题}
    assert kinds["article"]["path"].startswith("07_Summary/知识归纳-")
    assert kinds["article"]["path"].endswith(".md")
    # 思维导图：07_Summary/知识脑图-{同一标题}
    assert kinds["mindmap"]["path"].startswith("07_Summary/知识脑图-")
    art_title = kinds["article"]["path"].split("/")[-1][:-3]   # 去掉 .md
    short = art_title.replace("知识归纳-", "")
    assert kinds["mindmap"]["path"].endswith(f"知识脑图-{short}.md")
    # 文章内容校验：只保留来源链接，不搬原文正文
    article_md = (job_env["vault"] / kinds["article"]["path"].replace("/", os.sep)).read_text(
        encoding="utf-8")
    assert "网页原始正文材料" not in article_md      # 原文正文不进文章
    assert "https://a.com/x" in article_md           # 来源链接保留
    assert "无外部来源" in article_md                # 无 source 笔记有标注
    assert "source_notes:" in article_md
    # 思维导图文件已生成
    assert kinds["mindmap"]["status"] == "success"
    assert (job_env["vault"] / kinds["mindmap"]["path"].replace("/", os.sep)).is_file()
    # 未选中的相关笔记被回填「相关知识」（选中的 A/B 不会被改动额外链接）
    c_text = (job_env["vault"] / "00_Inbox" / "C.md").read_text(encoding="utf-8")
    assert "## 相关知识" in c_text
    assert "知识归纳-" in c_text


def test_job_dedup(job_env):
    import time

    q = job_env["queue"]
    first = q.create("manual", "", ["00_Inbox/A.md"])
    # 等首个任务完成（后台 worker 执行）
    for _ in range(200):
        if q.get(first["job"]["id"])["status"] in ("success", "partial_success", "failed"):
            break
        time.sleep(0.1)
    second = q.create("manual", "", ["00_Inbox/A.md"])
    assert second["duplicate"] is True
    assert second["existing_id"] == first["job"]["id"]


def test_job_dedup_force(job_env):
    import time

    q = job_env["queue"]
    first = q.create("manual", "", ["00_Inbox/A.md"])
    for _ in range(200):
        if q.get(first["job"]["id"])["status"] in ("success", "partial_success", "failed"):
            break
        time.sleep(0.1)
    forced = q.create("manual", "", ["00_Inbox/A.md"], force=True)
    assert forced["duplicate"] is False


def test_job_cancel_and_retry(job_env):
    import time

    q = job_env["queue"]
    j = q.create("manual", "x", ["00_Inbox/A.md"])["job"]
    ok, _msg = q.cancel(j["id"])
    assert ok
    # 等待可能并发的 worker 收敛到终态（取消后可能被标记为 cancelled/failed）
    for _ in range(40):
        if q.get(j["id"])["status"] in ("cancelled", "failed", "success", "partial_success"):
            break
        time.sleep(0.1)
    assert q.get(j["id"])["status"] == "cancelled"
    res = q.retry(j["id"])
    assert res["ok"] and res["job"]["retry_of"] == j["id"]


def test_job_missing_vault_fails(client, monkeypatch):
    from app.services.obsidian import obsidian_cli as obs

    monkeypatch.setattr(obs, "load_config", lambda: {"vault_path": ""})
    q = client.app.state.kjobs
    j = q.create("manual", "只有原文", [])["job"]
    q._run(j["id"])
    detail = q.get(j["id"])
    assert detail["status"] == "failed"
    assert "Vault" in (detail["error"] or "")


def test_job_rejects_empty_input(client):
    q = client.app.state.kjobs
    res = q.create("manual", "  ", [])
    assert res.get("duplicate") is False   # 空输入不产生有效签名
    j = q.get(res["job"]["id"])
    assert j is not None


def test_note_index_api(client, auth_headers, tmp_path, monkeypatch):
    from app.services import legacy_bridge
    from app.services.obsidian import obsidian_cli as obs

    vault = tmp_path / "v2"
    (vault / "00_Inbox").mkdir(parents=True)
    (vault / "00_Inbox" / "x.md").write_text(
        "---\ntitle: '有来源'\nsource: 'https://a.com'\ntags: ['领域/测试']\n---\n正文\n",
        encoding="utf-8")
    (vault / "00_Inbox" / "y.md").write_text("---\ntitle: '无来源'\n---\n正文\n",
                                             encoding="utf-8")
    legacy_bridge.set_db(client.app.state.db)
    client.app.state.db.execute(
        "INSERT INTO app_settings(key, value, sensitive, updated_at) "
        "VALUES('obsidian.vault_path',?,0,datetime('now')) "
        "ON CONFLICT(key) DO UPDATE SET value=excluded.value", (str(vault),))
    monkeypatch.setattr(obs, "load_config", lambda: {"vault_path": str(vault)})
    client.app.state.kj_index = None

    res = client.get("/api/v1/knowledge/notes", headers=auth_headers)
    assert res.status_code == 200
    data = res.json()["data"]
    assert data["total"] == 2
    by_title = {n["title"]: n for n in data["notes"]}
    assert by_title["有来源"]["has_source"] is True
    assert by_title["无来源"]["has_source"] is False
    assert data["with_source"] == 1


def test_quick_range_today(client, auth_headers, tmp_path, monkeypatch):
    import datetime

    from app.services import legacy_bridge
    from app.services.obsidian import obsidian_cli as obs

    vault = tmp_path / "v3"
    (vault / "00_Inbox").mkdir(parents=True)
    today = datetime.date.today().isoformat()
    old = (datetime.date.today() - datetime.timedelta(days=40)).isoformat()
    (vault / "00_Inbox" / "t.md").write_text(
        f"---\ntitle: '今天的'\ncreated: '{today}'\n---\n正文\n", encoding="utf-8")
    (vault / "00_Inbox" / "o.md").write_text(
        f"---\ntitle: '40天前'\ncreated: '{old}'\n---\n正文\n", encoding="utf-8")
    legacy_bridge.set_db(client.app.state.db)
    client.app.state.db.execute(
        "INSERT INTO app_settings(key, value, sensitive, updated_at) "
        "VALUES('obsidian.vault_path',?,0,datetime('now')) "
        "ON CONFLICT(key) DO UPDATE SET value=excluded.value", (str(vault),))
    monkeypatch.setattr(obs, "load_config", lambda: {"vault_path": str(vault)})
    client.app.state.kj_index = None

    res = client.get("/api/v1/knowledge/quick-range?range=today", headers=auth_headers)
    assert res.status_code == 200
    titles = [n["title"] for n in res.json()["data"]["notes"]]
    assert "今天的" in titles and "40天前" not in titles

    res30 = client.get("/api/v1/knowledge/quick-range?range=30d", headers=auth_headers)
    titles30 = [n["title"] for n in res30.json()["data"]["notes"]]
    assert "40天前" not in titles30


def test_mindmap_outline_includes_height_frontmatter():
    """回归（0.17.2）：脑图代码块必须内嵌 markmap.height，否则插件用默认 150px（占位太小）。"""
    sections = ("# 二、核心知识体系\n\n## 专题1：A\n1. 要点\n\n"
                "# 三、深度分析与知识扩展\n## 方向\n")
    md = synthesis.build_mindmap_outline("测试专题", sections)
    assert "```markmap" in md
    # frontmatter 必须在代码块内、紧跟开标记
    assert "```markmap\n---\nmarkmap:" in md
    assert f"height: {synthesis.MINDMAP_HEIGHT}" in md
    assert synthesis.MINDMAP_HEIGHT == 300          # 默认 150 的两倍
    assert "高度 300px" in md