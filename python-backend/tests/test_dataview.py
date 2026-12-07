"""Dataview 模块单测：条件树求值 / DQL 黄金样本 / 转义 / 索引器 / 模板 CRUD。"""
from __future__ import annotations

import json
import os
import textwrap

from app.services.dataview import conditions, dql
from app.services.dataview.indexer import VaultIndex

NOTE = {
    "path": "00_Inbox/📥 测试.md",
    "title": "测试笔记",
    "folder": "00_Inbox",
    "tags": ["#领域/AI", "#类型/知识"],
    "status": "未读",
    "type": "weixin",
    "author": "",
    "ctime": "2026-11-13T10:00:00",
    "mtime": "2026-11-13T12:00:00",
    "size": 100,
    "words": 50,
    "content": "正文提到 知识管理 与 Obsidian快读。",
}


# ---------- 条件树求值 ----------

def test_tag_include_exclude():
    assert conditions.evaluate({"type": "tag", "values": ["领域/AI"]}, NOTE)
    assert conditions.evaluate({"type": "tag", "values": ["领域"]}, NOTE)  # 层级：父匹配子
    assert not conditions.evaluate({"type": "tag", "values": ["产品"]}, NOTE)
    assert not conditions.evaluate({"type": "tag", "values": ["领域/AI"], "mode": "exclude"}, NOTE)


def test_keyword_fields():
    assert conditions.evaluate({"type": "keyword", "field": "title", "value": "测试"}, NOTE)
    assert conditions.evaluate({"type": "keyword", "field": "content", "value": "知识管理"}, NOTE)
    assert conditions.evaluate({"type": "keyword", "field": "filename", "value": "测试"}, NOTE)
    assert not conditions.evaluate({"type": "keyword", "field": "title", "value": "不存在"}, NOTE)


def test_folder_recursive():
    assert conditions.evaluate({"type": "folder", "values": ["00_Inbox"]}, NOTE)
    assert conditions.evaluate({"type": "folder", "values": ["00_Inbox/子"]}, NOTE) is False
    assert conditions.evaluate({"type": "folder", "values": ["00_Inbox"], "mode": "exclude"}, NOTE) is False


def test_status():
    assert conditions.evaluate({"type": "status", "value": "未读"}, NOTE)
    assert not conditions.evaluate({"type": "status", "value": "已读"}, NOTE)
    assert conditions.evaluate({"type": "status", "value": "已读", "mode": "exclude"}, NOTE)


def test_time_ranges():
    note_today = {**NOTE, "mtime": "2026-11-13T23:00:00"}
    # 相对 today 的范围依赖运行日期——用 custom 精确验证
    assert conditions.evaluate({"type": "time", "field": "mtime", "range": "custom",
                                "start": "2026-11-13", "end": "2026-11-13"}, NOTE)
    assert not conditions.evaluate({"type": "time", "field": "mtime", "range": "custom",
                                    "start": "2026-01-01", "end": "2026-02-01"}, NOTE)


def test_and_or_not_groups():
    and_tree = {"op": "AND", "children": [
        {"type": "tag", "values": ["领域/AI"]},
        {"type": "keyword", "field": "content", "value": "知识管理"},
    ]}
    assert conditions.evaluate(and_tree, NOTE)

    or_tree = {"op": "OR", "children": [
        {"type": "tag", "values": ["不存在"]},
        {"type": "keyword", "field": "title", "value": "测试"},
    ]}
    assert conditions.evaluate(or_tree, NOTE)

    not_tree = {"op": "NOT", "children": [{"type": "tag", "values": ["领域/AI"]}]}
    assert conditions.evaluate(not_tree, NOTE) is False  # 笔记有该标签 → NOT 后 False

    # 嵌套分组
    nested = {"op": "AND", "children": [
        {"type": "folder", "values": ["00_Inbox"]},
        {"op": "OR", "children": [
            {"type": "tag", "values": ["产品"]},
            {"type": "keyword", "field": "content", "value": "Obsidian快读"},
        ]},
    ]}
    assert conditions.evaluate(nested, NOTE)

    assert conditions.evaluate(None, NOTE)  # 空树 = 全匹配


def test_field_condition_evaluates():
    note = {**NOTE, "fm": {"project": "Obsidian快读", "优先级": ["高", "中"], "备注": None}}
    assert conditions.evaluate({"type": "field", "name": "project", "op": "contains",
                                "value": "工作台"}, note)
    assert conditions.evaluate({"type": "field", "name": "优先级", "op": "equals",
                                "value": "高"}, note)
    assert conditions.evaluate({"type": "field", "name": "备注", "op": "exists"}, note) is False
    assert conditions.evaluate({"type": "field", "name": "project", "op": "contains",
                                "value": "不存在"}, note) is False


def test_dql_condition_summary_from_note_name():
    tree = {"op": "AND", "children": [
        {"type": "tag", "values": ["领域/AI"]},
        {"type": "filename", "value": "工作台", "op": "contains"},
    ]}
    d = dql.generate_dql(tree)
    assert 'contains(file.tags, "#领域/AI")' in d
    assert 'contains(file.name, "工作台")' in d


def test_collect_meta():
    meta = conditions.collect_meta([NOTE, {**NOTE, "tags": ["#类型/知识"], "folder": "01_Notes",
                                            "status": "已读", "fm": {"项目": "X"}}])
    assert meta["total"] == 2
    assert meta["tag_counts"]["#类型/知识"] == 2
    assert "00_Inbox" in meta["folders"] and "01_Notes" in meta["folders"]
    assert "未读" in meta["statuses"] and "已读" in meta["statuses"]
    assert "项目" in meta["fields"]  # frontmatter 字段自动识别


# ---------- DQL 黄金样本 ----------

def test_dql_tag_golden():
    assert 'contains(file.tags, "#AI")' in dql.generate_dql({"type": "tag", "values": ["AI"]})
    # 层级：查「领域」用 contains 子串匹配子标签
    assert 'contains(file.tags, "#领域")' in dql.generate_dql({"type": "tag", "values": ["领域"]})


def test_dql_keyword_and_folder():
    tree = {"op": "AND", "children": [
        {"type": "keyword", "field": "content", "value": "知识管理"},
        {"type": "folder", "values": ["知识库"]},
    ]}
    d = dql.generate_dql(tree)
    assert 'WHERE (contains(file.content, "知识管理") AND startswith(file.folder, "知识库"))' in d


def test_dql_escapes_quotes_and_backslash():
    tree = {"type": "keyword", "field": "title", "value": '引号"与\\反斜杠'}
    d = dql.generate_dql(tree)
    assert 'contains(file.title, "引号\\"与\\\\反斜杠")' in d


def test_dql_not_and_or_group():
    assert dql.generate_dql({"type": "tag", "values": ["产品"]}) == \
        'TABLE WITHOUT ID file.link AS "笔记", file.mtime AS "修改时间", ' \
        'status AS "状态", tags AS "标签"\nWHERE contains(file.tags, "#产品")\n' \
        'SORT file.mtime DESC'

    tree = {"op": "OR", "children": [
        {"type": "tag", "values": ["AI"]},
        {"type": "tag", "values": ["产品"]},
    ]}
    d = dql.generate_dql(tree)
    assert '(contains(file.tags, "#AI") OR contains(file.tags, "#产品"))' in d


def test_dql_time_and_sort_limit():
    tree = {"type": "time", "field": "ctime", "range": "month"}
    d = dql.generate_dql(tree, sort_field="ctime", sort_dir="ASC", limit=10)
    assert "file.ctime >= date(" in d
    assert "SORT file.ctime ASC" in d
    assert "LIMIT 10" in d


def test_dql_filename_and_field():
    # 文件名三种模式
    d = dql.generate_dql({"type": "filename", "value": "测试", "op": "contains"})
    assert 'contains(file.name, "测试")' in d
    d = dql.generate_dql({"type": "filename", "value": "测试", "op": "notcontains"})
    assert "!(contains(file.name" in d
    d = dql.generate_dql({"type": "filename", "value": "测试", "op": "equals"})
    assert 'file.name = "测试"' in d
    # 自定义字段：identifiable 直接引用 / 中文键 row[...]
    d = dql.generate_dql({"type": "field", "name": "project", "op": "contains", "value": "工作台"})
    assert 'contains(project, "工作台")' in d
    d = dql.generate_dql({"type": "field", "name": "自定义状态", "op": "equals", "value": "未读"})
    assert 'row["自定义状态"] = "未读"' in d
    d = dql.generate_dql({"type": "field", "name": "优先级", "op": "exists"})
    assert 'row["优先级"] != null' in d


def test_dql_d90_range():
    d = dql.generate_dql({"type": "time", "field": "mtime", "range": "d90"})
    assert "file.mtime >= date(" in d


def test_dql_full_note_block():
    tree = {"op": "AND", "children": [
        {"type": "folder", "values": ["00_Inbox"]},
        {"type": "status", "value": "未读"},
        {"type": "tag", "values": ["领域/AI"]},
    ]}
    md = dql.build_query_note("测试查询", "说明文字", "文件夹 = 00_Inbox", dql.generate_dql(tree))
    assert md.startswith("---\ntitle: '测试查询'")
    assert "type: 'query'" in md
    assert "```dataview" in md
    assert 'contains(file.tags, "#领域/AI")' in md
    assert 'econtains(status, "未读")' in md


def test_dql_condition_summary_from_note_name():
    tree = {"op": "AND", "children": [
        {"type": "tag", "values": ["领域/AI"]},
        {"type": "filename", "value": "工作台", "op": "contains"},
    ]}
    d = dql.generate_dql(tree)
    assert 'contains(file.tags, "#领域/AI")' in d
    assert 'contains(file.name, "工作台")' in d


# ---------- 索引器 ----------

def _mk_vault(tmp_path):
    (tmp_path / "00_Inbox").mkdir(parents=True)
    (tmp_path / "01_Notes").mkdir()
    (tmp_path / ".obsidian").mkdir()
    (tmp_path / "00_Inbox" / "📥 带标签.md").write_text(textwrap.dedent("""\
        ---
        tags: [领域/AI, 类型/知识]
        status: 未读
        type: weixin
        ---
        正文内容 提到 #网络推广 内联标签。
    """), encoding="utf-8")
    (tmp_path / "01_Notes" / "旧笔记.md").write_text("没有 frontmatter 的旧笔记。\n#类型/知识\n",
                                                     encoding="utf-8")
    return tmp_path


def test_indexer_parses_and_skips(tmp_path):
    root = _mk_vault(tmp_path)
    idx = VaultIndex(str(root))
    info = idx.refresh()
    assert info["total"] == 2  # .obsidian 与非 md 跳过
    notes = {n["path"]: n for n in idx.all_notes()}
    a = notes["00_Inbox/📥 带标签.md"]
    assert a["folder"] == "00_Inbox"
    assert "#领域/AI" in a["tags"] and "#类型/知识" in a["tags"] and "#网络推广" in a["tags"]
    assert a["status"] == "未读" and a["type"] == "weixin"
    b = notes["01_Notes/旧笔记.md"]
    assert b["status"] == ""
    assert "#类型/知识" in b["tags"]  # 内联标签
    assert idx.refresh()["changed"] == 0  # 未变化不重解析

    # 条件树对索引求值
    assert conditions.evaluate({"type": "tag", "values": ["类型/知识"]}, b)


# ---------- 模板 CRUD（API 层） ----------

def test_templates_crud(client, auth_headers):
    tree = {"op": "AND", "children": [
        {"type": "tag", "values": ["AI"]},
        {"type": "folder", "values": ["00_Inbox"]},
    ]}
    res = client.post("/api/v1/dataview/templates", headers=auth_headers,
                      json={"name": "AI收件箱", "tree": tree, "description": "AI 标签的收件箱"})
    assert res.status_code == 200
    tid = res.json()["data"]["id"]
    assert 'contains(file.tags, "#AI")' in res.json()["data"]["dql"]

    lst = client.get("/api/v1/dataview/templates", headers=auth_headers).json()["data"]["templates"]
    assert any(t["id"] == tid for t in lst)

    # 更新同名
    res = client.post("/api/v1/dataview/templates", headers=auth_headers,
                      json={"name": "AI收件箱", "tree": {"type": "tag", "values": ["产品"]}})
    assert res.status_code == 200
    lst = client.get("/api/v1/dataview/templates", headers=auth_headers).json()["data"]["templates"]
    assert sum(1 for t in lst if t["name"] == "AI收件箱") == 1

    res = client.delete(f"/api/v1/dataview/templates/{tid}", headers=auth_headers)
    assert res.status_code == 200
    res = client.delete(f"/api/v1/dataview/templates/{tid}", headers=auth_headers)
    assert res.status_code == 404


def test_preview_endpoint(client, auth_headers, tmp_path, monkeypatch):
    # 先配置 vault 路径并放入测试笔记（_ensure_index 检测路径变化会重建索引）
    import json as _json
    vault = tmp_path / "vault"
    (vault / "00_Inbox").mkdir(parents=True)
    (vault / "00_Inbox" / "a.md").write_text("---\ntags: [AI]\nstatus: 未读\n---\n内容一 #类型/知识\n", encoding="utf-8")
    (vault / "01_Notes").mkdir()
    (vault / "01_Notes" / "b.md").write_text("---\ntags: [产品]\nstatus: 已读\n---\n内容二\n", encoding="utf-8")
    monkeypatch.setenv("PKW_VAULT_PATH", str(vault))

    # 通过设置写入 vault 路径（lifespan 已过 → 走 _ensure_index 的路径切换逻辑）
    res = client.post("/api/v1/knowledge/../settings".replace("/knowledge/../", "/"),
                      headers=auth_headers)  # 占位，真实写入用 PUT
    from app.services import legacy_bridge
    legacy_bridge.set_db(client.app.state.db)
    client.app.state.db.execute(
        "INSERT INTO app_settings(key, value, sensitive, updated_at) VALUES('obsidian.vault_path',?,0,datetime('now')) "
        "ON CONFLICT(key) DO UPDATE SET value=excluded.value",
        (str(vault),))

    res = client.post("/api/v1/dataview/preview", headers=auth_headers, json={"tree": None})
    assert res.status_code == 200
    body = res.json()["data"]
    assert body["count"] == 2
    # 标签 AND 文件夹过滤
    tree = {"op": "AND", "children": [
        {"type": "tag", "values": ["AI"]},
        {"type": "folder", "values": ["00_Inbox"]},
    ]}
    res = client.post("/api/v1/dataview/preview", headers=auth_headers, json={"tree": tree})
    assert res.json()["data"]["count"] == 1
    # DQL 生成
    res = client.post("/api/v1/dataview/dql", headers=auth_headers, json={"tree": tree})
    d = res.json()["data"]["dql"]
    assert 'contains(file.tags, "#AI")' in d and 'startswith(file.folder, "00_Inbox")' in d
