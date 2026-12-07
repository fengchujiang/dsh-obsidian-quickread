# -*- coding: utf-8 -*-
"""vault source 查重单测（用户规格：以 vault 中 frontmatter 的 source 为查重标准）。"""
from __future__ import annotations

import os

import pytest

from app.services.obsidian import vault_source


@pytest.fixture()
def vault(tmp_path):
    """构造一个含多篇笔记的 vault。"""
    root = tmp_path / "vault"
    (root / "00_Inbox").mkdir(parents=True)
    (root / ".obsidian").mkdir()
    (root / ".trash").mkdir()
    (root / "05_Dashboards").mkdir()

    # 正常收藏笔记（含 source）
    (root / "00_Inbox" / "📥 文章A.md").write_text(
        "---\ntitle: '文章A'\nsource: 'https://mp.weixin.qq.com/s/AAA111'\n"
        "type: 'weixin'\n---\n\n正文\n", encoding="utf-8")
    # 带 query 的 source（追踪参数）
    (root / "00_Inbox" / "📥 文章B.md").write_text(
        "---\ntitle: '文章B'\nsource: 'https://www.xiaohongshu.com/explore/BBB222?xsec_token=xyz&scene=1'\n"
        "---\n\n正文\n", encoding="utf-8")
    # 无 source 的笔记（手工笔记，不参与查重）
    (root / "00_Inbox" / "手写笔记.md").write_text(
        "---\ntitle: '手写笔记'\n---\n\n没有 source\n", encoding="utf-8")
    # 仪表盘里的 source（应被跳过，不参与查重）
    (root / "05_Dashboards" / "看板.md").write_text(
        "---\nsource: 'https://example.com/dashboard'\n---\n", encoding="utf-8")
    # .trash 里的（应被跳过）
    (root / ".trash" / "已删除.md").write_text(
        "---\nsource: 'https://mp.weixin.qq.com/s/DELETED'\n---\n", encoding="utf-8")
    return str(root)


def test_index_counts_only_real_notes(vault):
    idx = vault_source.VaultSourceIndex()
    n = idx.refresh(vault, force=True)
    # 只应索引 2 条（文章A、文章B）；手写笔记无 source，仪表盘与 trash 被跳过
    assert n == 2, f"expected 2, got {n}"


def test_lookup_exact_match(vault):
    idx = vault_source.VaultSourceIndex()
    idx.refresh(vault, force=True)
    assert idx.lookup("https://mp.weixin.qq.com/s/AAA111", vault) == "00_Inbox/📥 文章A.md"
    assert idx.lookup("https://mp.weixin.qq.com/s/NOTEXIST", vault) is None


def test_lookup_ignores_query_and_www(vault):
    """同一篇文章的分享链接 query 不同，应判为重复（用户核心诉求）。"""
    idx = vault_source.VaultSourceIndex()
    idx.refresh(vault, force=True)
    # 原始带 query
    assert idx.lookup(
        "https://www.xiaohongshu.com/explore/BBB222?xsec_token=xyz&scene=1", vault)
    # 不同 query
    assert idx.lookup(
        "https://www.xiaohongshu.com/explore/BBB222?xsec_token=OTHER", vault)
    # 无 query
    assert idx.lookup("https://www.xiaohongshu.com/explore/BBB222", vault)
    # 无 www
    assert idx.lookup("https://xiaohongshu.com/explore/BBB222", vault)
    # 末尾斜杠
    assert idx.lookup("https://xiaohongshu.com/explore/BBB222/", vault)


def test_deleted_note_no_longer_duplicate(vault):
    """用户在 Obsidian 里删除笔记后，同一链接不应再判为重复（修复的核心 bug）。"""
    idx = vault_source.VaultSourceIndex()
    idx.refresh(vault, force=True)
    url = "https://mp.weixin.qq.com/s/AAA111"
    assert idx.lookup(url, vault) is not None

    # 模拟用户在 Obsidian 中删除该笔记
    os.remove(os.path.join(vault, "00_Inbox", "📥 文章A.md"))
    idx.invalidate()  # 删除后需刷新（生产环境由 invalidate 触发重扫）
    assert idx.lookup(url, vault) is None, "删除笔记后不应再判为重复"


def test_skip_folders_not_indexed(vault):
    idx = vault_source.VaultSourceIndex()
    idx.refresh(vault, force=True)
    # 仪表盘/回收站里的 source 不参与查重
    assert idx.lookup("https://example.com/dashboard", vault) is None
    assert idx.lookup("https://mp.weixin.qq.com/s/DELETED", vault) is None


def test_norm_url_variants():
    n = vault_source._norm_url
    a = n("https://mp.weixin.qq.com/s/ABC?chksm=1")
    b = n("http://mp.weixin.qq.com/s/ABC?chksm=2")
    c = n("https://www.mp.weixin.qq.com/s/ABC/")
    assert a == b == c == "mp.weixin.qq.com/s/abc"


def test_find_in_vault_helper(vault):
    vault_source.index().refresh(vault, force=True)
    assert vault_source.find_in_vault("https://mp.weixin.qq.com/s/AAA111", vault)
    assert vault_source.find_in_vault("https://nope.example/x", vault) is None


def test_empty_vault_path():
    idx = vault_source.VaultSourceIndex()
    assert idx.refresh("", force=True) == 0
    assert idx.lookup("https://a/b", "") is None


def test_nonexistent_vault():
    idx = vault_source.VaultSourceIndex()
    assert idx.refresh("Z:/definitely/not/exists", force=True) == 0
