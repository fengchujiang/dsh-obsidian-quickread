# -*- coding: utf-8 -*-
"""Obsidian快读 · 抖音解析服务启动器（基于 TikTokDownloader 的 Web API 模式）。

与旧项目 link_to_obsidian/douyin_server.py 的差异：
- vendor 为本仓库独立克隆（python-backend/vendor/TikTokDownloader，GPL-3.0，完整 git 历史保留）；
- 端口 5560（与 Obsidian快读 的 links.douyin_api_url 默认值对齐，避开旧项目 5555）；
- 日志写入 python-backend/data/logs/douyin_server.log。

无人值守：绕过交互菜单/免责声明（首次运行程序化接受 Disclaimer=1）。
Cookie 由后端 extractors/douyin.py 按请求传入，本服务不存储凭证。

用法（系统 Python，TikTokDownloader 依赖所在环境）：
    pythonw scripts/douyin_server.py            # 或双击「启动抖音服务.bat」
"""
import asyncio
import os
import sys

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))  # personal-knowledge-workspace
BACKEND = os.path.join(_ROOT, "python-backend")
VENDOR = os.path.join(BACKEND, "vendor", "TikTokDownloader")
PORT = int(os.environ.get("PKW_DOUYIN_PORT", "5560"))

os.chdir(VENDOR)                      # 项目模块使用相对路径读写配置/数据库
sys.path.insert(0, VENDOR)

# pythonw 模式下 sys.stdout/stderr 为 None，任何 print 都会崩溃——重定向到日志文件
if sys.stdout is None or sys.stderr is None:
    _log_dir = os.path.join(BACKEND, "data", "logs")
    os.makedirs(_log_dir, exist_ok=True)
    _log = open(os.path.join(_log_dir, "douyin_server.log"), "a",
                buffering=1, encoding="utf-8", errors="replace")
    sys.stdout = sys.stderr = _log

from src.application.TikTokDownloader import TikTokDownloader  # noqa: E402
from src.application.main_server import APIServer              # noqa: E402


async def main():
    async with TikTokDownloader() as app:
        app.check_config()
        await app.check_settings(False)
        if not app.config.get("Disclaimer"):
            # 首次运行：程序化接受免责声明，免交互
            await app.database.update_config_data("Disclaimer", 1)
            app.config["Disclaimer"] = 1
        print("Obsidian快读 抖音解析服务启动中: http://127.0.0.1:%s/docs" % PORT,
              flush=True)
        # 仅绑定本机回环，避免暴露到局域网
        await APIServer(app.parameter, app.database).run_server("127.0.0.1", PORT)


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        pass
