# 可复用功能清单 — 旧项目资产分级

> 分级定义：**直接抽取** = 复制源文件进新项目后做架构适配（文件头注明出处，旧文件不动）；**参照重写** = 以旧实现为行为规格在新架构下重写；**仅保留知识** = 不搬代码，只继承经验与决策。

## 1. 模块分级表

| 模块/文件 | 成熟度 | 方式 | 预估工时 | 说明 |
|---|---|---|---|---|
| obsidian_cli.py | 高 | 直接抽取 | 6h | CLI 十坑全有解（分块/同名副本/search 冒号/闪窗/自动拉起），新项目唯一 vault 写通道 |
| extractors/common.py | 高 | 直接抽取 | 2h | http_get 重试、图片 magic bytes + sha1 命名 |
| extractors/weixin.py | 高 | 直接抽取 | 2h | 位置切分法 + 图片提取 |
| llm.py（提示词+校验+容错） | 高 | 参照重写 | 10h | 白名单/内链校验/四级 JSON 修复设计可靠；请求层换 httpx async |
| extractors/bilibili.py | 中 | 参照重写 | 8h | wbi 算法直接抄；端点易变 |
| extractors/xiaohongshu.py | 中 | 参照重写 | 6h | 水合等待逻辑可保留 |
| extractors/youtube.py | 中 | 参照重写 | 4h | 顺带补真三级降级（yt-dlp 字幕层） |
| extractors/douyin.py + douyin_server.py | 中 | 仅保留知识 | 6h | 旁路服务模式保留；vendor 需新克隆 + 端口参数化 |
| xhs_login.py / douyin_login.py | 高 | 直接抽取 | 3h | 扫码三件套采集 |
| asr.py + ocr.py | 中 | 参照重写 | 4h | 加模型全局缓存与进程隔离 |
| server.py 编排/状态机 | 中 | 参照重写 | 12h | 状态机/去重/降级卡片语义保留，实现换 FastAPI+SQLite |
| web/index.html + design.md | 高 | 直接抽取 | 4h | Fluent 2 token 与组件规范整套继承到 React UI |
| cache.py | 高 | 直接抽取 | 1h | 清理/保护清单 |
| init_vault.py | 中 | 直接抽取 | 3h | 初始化逻辑适配新配置源 |
| 测试三件套 | 中 | 直接抽取 | 2h | 分块/按钮链路/e2e |
| extractors/webpage.py | 低 | 仅保留知识 | — | 密度启发式作降级保留；主路径可选 trafilatura |

合计净开发估约 **73h**（不含新架构集成与新功能模块）。

## 2. 不可复用、必须放弃的部分

- ThreadingHTTPServer + jobs.json 持久化（换 FastAPI + SQLite + SSE）。
- 单页原生 JS 前端整体（换 Cordis React 客户端；仅 design.md 规范与交互设计继承）。
- config.json 单文件配置（换 SQLite 配置表 + 一次性导入脚本）。
- 隐性依赖必须显性化：`av==15.1.0` 写入新 requirements.txt 锁定。

## 3. 必须显性化的「活知识」（旧项目踩坑结晶，随模块迁移）

- CLI >1500 字符丢参 → 1000 字符分块；RAW_QUOTES 往返探测；search 冒号处理；CREATE_NO_WINDOW；tasklist 预检防拉起。
- HF 端点选择策略（TUN 直连优先 → hf-mirror 回退，必须在 import faster_whisper 前生效）。
- 小红书 xsec_token 必须保留；UA 一致性是 Cookie 方案生命线；SSR 数据为空壳属正常，Playwright 兜底是必需路径。
- LLM JSON 四级修复链 + 降温度重试；标签三维词表 + `#价值/` 禁自动。
- 收件箱生命周期约定（📥 前缀 / status / 00_Inbox→01_Notes）。
