# -*- coding: utf-8 -*-
"""真机验证：vault source 查重（用户报告的场景）。

场景：
1. 某链接已收藏且笔记存在 -> 再次提交应判「重复」，不生成笔记
2. 笔记被用户在 Obsidian 删除 -> 再次提交应能正常收藏（核心 bug 修复）
"""
from __future__ import annotations

import os
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                                "python-backend"))

if sys.stdout and (sys.stdout.encoding or "").lower() != "utf-8":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

from app.services.obsidian import vault_source  # noqa: E402

RESULTS = []


def check(name, ok, detail=""):
    RESULTS.append((name, ok, detail))
    print(f"  [{'PASS' if ok else 'FAIL'}] {name}" + (f" -- {detail}" if detail else ""))


def main():
    print("=" * 64)
    print("vault source 查重 —— 用户场景验证")
    print("=" * 64)

    vault = tempfile.mkdtemp(prefix="pkw_vault_")
    os.makedirs(os.path.join(vault, "00_Inbox"))
    url = "https://mp.weixin.qq.com/s/NaUSzwIueZAx_5MEFFLc_g"
    note = os.path.join(vault, "00_Inbox", "📥 8个奇奇怪怪的实用小网站.md")

    # 场景 1：笔记存在 -> 判重复
    with open(note, "w", encoding="utf-8") as f:
        f.write(f"---\ntitle: '8个奇奇怪怪的实用小网站'\nsource: '{url}'\n"
                f"type: 'weixin'\nstatus: '未读'\n---\n\n正文内容\n")
    idx = vault_source.index()
    idx.refresh(vault, force=True)
    found = idx.lookup(url, vault)
    check("笔记存在时，查重命中", found is not None, f"-> {found}")

    # 带追踪参数的变体链接也应命中（同一篇文章）
    variant = url + "?chksm=abc123&scene=21"
    check("带追踪参数的同一链接也命中", idx.lookup(variant, vault) is not None)

    # 场景 2：删除笔记 -> 不再判重复（核心修复）
    os.remove(note)
    idx.invalidate()
    idx.refresh(vault, force=True)
    found2 = idx.lookup(url, vault)
    check("笔记删除后，查重不再命中（可重新收藏）", found2 is None,
          "这是用户报告 bug 的修复点")

    # 场景 3：重新收藏后可再次命中
    with open(note, "w", encoding="utf-8") as f:
        f.write(f"---\ntitle: '重新收藏'\nsource: '{url}'\n---\n\n正文\n")
    idx.invalidate()
    idx.refresh(vault, force=True)
    check("重新收藏后再次命中", idx.lookup(url, vault) is not None)

    print("\n" + "=" * 64)
    passed = sum(1 for _, ok, _ in RESULTS if ok)
    print(f"RESULT: {passed}/{len(RESULTS)} passed")
    print("=" * 64)
    return 0 if passed == len(RESULTS) else 1


if __name__ == "__main__":
    raise SystemExit(main())
