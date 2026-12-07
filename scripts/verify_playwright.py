# -*- coding: utf-8 -*-
"""Chromium 渲染验证：headless 打开 data URL 拿标题（零网络）。"""
import sys

try:
    from playwright.sync_api import sync_playwright

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page()
        page.goto("data:text/html,<title>PKW-Playwright-OK</title><h1>Obsidian快读</h1>")
        title = page.title()
        h1 = page.inner_text("h1")
        browser.close()
    print("title:", title)
    print("h1:", h1)
    assert title == "PKW-Playwright-OK", "标题不符"
    print("PLAYWRIGHT VERIFY PASS")
except Exception as e:
    print("PLAYWRIGHT VERIFY FAIL:", str(e)[:300])
    sys.exit(1)
