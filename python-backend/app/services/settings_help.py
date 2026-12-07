# -*- coding: utf-8 -*-
"""设置项帮助文案（settings_spec 的 help 字段单一来源）。

每个键对应一句/多句「如何获取/如何填写」的教程，前端设置页在字段旁渲染 ⓘ 图标，
悬停（或点击）显示。文案要求：
- 说清楚「去哪里拿」「拿什么样子」「常见坑」；
- 涉及凭证的不回显真实值，只讲获取路径；
- 一句话能讲清就不啰嗦。
"""
from __future__ import annotations

HELP: dict[str, str] = {
    # ---------- 基础 ----------
    "general.theme":
        "界面配色。system = 跟随 Windows 深/浅色自动切换；light 固定浅色；dark 固定深色。",
    "general.language":
        "界面语言代码。当前仅内置中文（zh），留空等同 zh。",
    "general.time_format":
        "时钟显示制式。24h 显示 16:37；12h 显示 04:37 PM。",
    "general.region":
        "地区标识（自由文本，仅用于展示与日期习惯参考）。例：中国 / CN。",
    "general.timezone":
        "时区。留空 = 使用系统时区；也可填 IANA 名称，如 Asia/Shanghai。",

    # ---------- Obsidian ----------
    "obsidian.vault_path":
        "Obsidian 库的**绝对路径**。获取：打开 Obsidian → 左下角「打开其他库」→ "
        "在列表里看库名右侧的路径，或在文件资源管理器里进入该文件夹后复制地址栏。"
        "例：D:\\Obsidian\\MyVault",
    "obsidian.vault_name":
        "Obsidian 库名称（vault 文件夹的最后一级名字）。CLI 命令以 `vault=<名称>` 定位，"
        "必须与 .obsidian 所在文件夹同名。例：MyVault",
    "obsidian.cli_path":
        "Obsidian 命令行程序路径。获取：Obsidian 1.15+ 安装目录下的 Obsidian.com。"
        "默认位置：%LOCALAPPDATA%\\Programs\\Obsidian\\Obsidian.com（留空则自动探测）。",
    "obsidian.default_note_dir":
        "链接收藏生成的笔记存放目录（vault 内的相对路径）。例：00_Inbox。不存在会自动创建。",
    "obsidian.knowledge_dir":
        "知识归纳写入的默认目录（vault 内相对路径）。例：00_Inbox。",
    "obsidian.links_dir":
        "链接收藏专用目录（若与 default_note_dir 不同可单独设置）。例：00_Inbox。",
    "obsidian.dataview_dir":
        "Dataview 查询笔记的存放目录（vault 内相对路径）。例：05_Dashboards。",
    "obsidian.filename_rule":
        "笔记文件命名规则模板。可用占位符：{date} 日期、{title} 标题。"
        "例：{date}_{title} → 2026-11-14_我的笔记",
    "obsidian.raw_quotes":
        "开启后，AI 整理时保留原文关键句（更忠实原文，篇幅略长）；"
        "关闭则只输出归纳后的要点（更精炼）。",
    "obsidian.yaml_template":
        "自定义 frontmatter 模板（JSON 对象）。留空使用内置模板；"
        "例：{\"cssclass\": \"wide\", \"source\": \"andy\"}",

    # ---------- AI ----------
    "ai.base_url":
        "OpenAI 兼容的 API 地址。DeepSeek 官方：https://api.deepseek.com；"
        "也可填其它兼容端点（如自建代理、硅基流动等），末尾不要带 /v1/chat/completions。",
    "ai.api_key":
        "API 密钥。获取：登录 platform.deepseek.com → 左侧「API keys」→「创建 API key」→ "
        "复制形如 sk-xxxx 的字符串（**只显示一次**，请立刻保存）。"
        "本字段加密存储（DPAPI），保存后不再回显，留空表示不修改。",
    "ai.model":
        "当前使用的模型名。DeepSeek 常用：deepseek-chat（通用）/ deepseek-reasoner（推理）。",
    "ai.default_model":
        "未显式指定模型时的默认值。一般与 ai.model 相同即可。",
    "ai.temperature":
        "输出随机性，0–2。0 最稳定保守、1 较有变化；整理笔记建议 0.3–0.7。",
    "ai.max_tokens":
        "单次回复最大 token 数。默认 6000；长文摘要可调到 8000（受模型上限约束）。",

    # ---------- 链接收藏 ----------
    "links.sessdata":
        "B站登录态（可选）。获取：浏览器登录 bilibili.com → F12 → Application/应用 → "
        "Cookies → https://www.bilibili.com → 找到名为 SESSDATA 的项，复制其 Value。"
        "作用：开启后可拿到 AI 字幕与 AI 总结；不填也能抓普通视频信息。",
    "links.douyin_cookie":
        "抖音登录态 Cookie（可选）。获取：浏览器打开 douyin.com 并登录 → F12 → Network → "
        "刷新页面 → 任一请求的 Request Headers 里复制整条 Cookie。"
        "需与 links.douyin_ua 来自**同一个浏览器**，否则解析服务会拒绝。",
    "links.xhs_cookie":
        "小红书登录态 Cookie（可选）。获取：浏览器登录 xiaohongshu.com → F12 → "
        "Application/应用 → Cookies → 复制 a1 与 web_session 等键值，拼成 `a1=...; web_session=...`。"
        "不填时只能抓公开笔记，部分内容会要求登录。",
    "links.default_dir":
        "链接笔记默认存放目录（vault 内相对路径）。例：00_Inbox。",
    "links.auto_process":
        "提交链接后立即自动排队处理。关闭后只入库不处理，需手动点「开始处理」。",
    "links.douyin_ua":
        "抖音解析用的 User-Agent，必须与 links.douyin_cookie 来自同一浏览器。"
        "获取：F12 → Network → 任一 douyin.com 请求 → Request Headers → User-Agent 整行复制。",
    "links.douyin_api_url":
        "本地抖音解析服务地址。默认 http://127.0.0.1:5560（双击「启动抖音服务.bat」启动）。"
        "如改了端口，这里同步修改。",
    "links.xhs_ua":
        "小红书请求 User-Agent。建议与常用浏览器一致（Chrome/Edge 的 UA），"
        "获取方式同上：F12 → Network → Request Headers → User-Agent。",
    "links.youtube_proxy":
        "访问 YouTube 的代理地址（可选，本机直连可留空）。格式：http://127.0.0.1:7890 "
        "（Clash 等本地代理端口）。",
    "links.whisper_model":
        "语音转写模型（抖音/YouTube 无字幕时用）。可选 tiny/base/small/medium/large-v3；"
        "越大越准也越慢，中文建议 small 起步。首次使用会自动下载模型。",
    "links.ocr_enable":
        "对下载的图片做 OCR 文字识别，把图里的文字并入 AI 素材（公众号图文/小红书笔记很有用）。"
        "关闭可加快处理速度。",
    "links.max_images":
        "图片型公众号文章与小红书笔记最多下载多少张图（默认 60，覆盖绝大多数图文笔记）。"
        "普通公众号文章按策略**不下载**正文图片。",
    "links.cli_bridge_url":
        "本地 CLI 桥地址。默认 http://127.0.0.1:8795（双击「启动CLI桥.bat」启动）。"
        "桥负责把写笔记请求转给 Obsidian 命令行（DSH 进程内无法直连 Obsidian 管道）。",

    # ---------- 天气 ----------
    "weather.provider":
        "天气数据源。当前内置 open-meteo（免费、无需 Key），选它即可。",
    "weather.api_key":
        "天气服务密钥。open-meteo **不需要**密钥，留空即可；"
        "若将来接入需要 Key 的服务，再在此填写（加密存储）。",
    "weather.location":
        "天气地区（旧字段，兼容用）。若 weather.city 为空，则用这里的值。",
    "weather.city":
        "要显示天气的城市名（中文即可，如 北京 / 深圳 / 杭州）。留空默认北京。"
        "填写后会自动按城市名查经纬度。",
    "weather.unit":
        "温度单位。c = 摄氏度 ℃（国内常用）；f = 华氏度 ℉。",
    "weather.enabled":
        "是否显示天气。关闭后首页天气卡显示「功能已关闭」，不再请求网络。",
    "weather.update_interval_min":
        "前端自动刷新间隔（分钟）。默认 30；过小会频繁请求（免费接口有速率限制）。",
    "weather.cache_minutes":
        "后端缓存时长（分钟）。缓存期内重复打开页面不会重新请求；"
        "手动点刷新按钮会强制忽略缓存。",

    # ---------- 番茄钟 ----------
    "pomodoro.focus":
        "专注时长（分钟），默认 25。建议 25 或 50。",
    "pomodoro.short":
        "短休息时长（分钟），默认 5。每个专注结束后进入。",
    "pomodoro.long":
        "长休息时长（分钟），默认 15。完成 N 个专注后进入。",
    "pomodoro.long_interval":
        "多少个专注后进入长休息，默认 4（即 4×25 分钟专注 + 1 次 15 分钟长休息）。",
    "pomodoro.notify":
        "阶段结束时发送系统通知（首次会请求通知权限）。",
    "pomodoro.sound":
        "阶段结束时播放提示音（浏览器内合成，无需音频文件）。",
}


def help_for(key: str) -> str:
    return HELP.get(key, "")
