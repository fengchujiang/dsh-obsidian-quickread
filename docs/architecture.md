# 新项目技术架构 — Personal Knowledge Workspace（个人知识工作台）

> Phase 1 交付物（2026-11-12）。全部关键机制经 DSH 0.2.2-rc.1 本机源码核实（asar 实现层；asar 中 lib/types/*.d.ts 被剥除，签名以实现 JS 为准）。旧项目资产处置见 `reusable-modules.md` 与 `dependency-design.md`。

## 1. 总体架构

```text
DeepSeek Harness (Electron, 0.2.2-rc.1, Cordis 4.1.0)
└─ Cordis 插件 personal-knowledge-workspace
   ├─ 宿主半边 lib/index.js（Node ESM）
   │   ├─ ctx.subprocess.spawn() ──► python-backend/.venv/Scripts/pythonw.exe -m pkw.server
   │   │    Windows Job Object 托管 / done Promise 检测退出 / terminate() 优雅击杀
   │   │    插件 dispose 与宿主进程退出双保险（subprocess 服务自身也会 dispose 托管进程）
   │   ├─ 健康检查轮询 GET /api/health → 状态机 stopped→starting→ready / crashed→restarting
   │   ├─ ctx.webServer.register({kind:'prefix', path:'/pkw'}) ──► 反代 127.0.0.1:8790
   │   │    自动附 Authorization: Bearer <token>（token 来自后端写盘的 runtime.json）
   │   │    SSE 流式透传（text/event-stream 原样 pipe）
   │   └─ static Config（schemastery zod schema）：pythonPath / backendPort / autoStart
   └─ 客户端半边 lib/client.js（React lazy-CJS bundle，esbuild banner=__ModuleLoader__）
       ├─ slot 'conversation.view'：注册 1 个主区 Tab「知识工作台」，内部自带 Fluent 2
       │   左侧导航壳（首页/链接收藏/知识归纳/Dataview 查询/番茄时钟/设置 六页）
       ├─ slot 'conversation.session.header.actions'：会话标题旁入口按钮
       ├─ 同源 fetch('/pkw/api/v1/…') + SSE 消费；后端离线时全局状态横幅
       └─ Fluent 2 令牌组件体系（亮色默认 + 深色，继承旧项目 design.md token）

Python FastAPI 后端（只绑 127.0.0.1:8790，Bearer Token 鉴权）
├─ api/v1: system / links / knowledge / dataview / pomodoro / weather / settings (+ tasks SSE)
├─ services: link_collection(六渠道 extractors) / knowledge_summary / dataview /
│            pomodoro / weather / ai(provider 注册表) / obsidian(CLI 唯一写通道)
├─ database: SQLite（WAL + PRAGMA user_version 迁移，9 表，敏感值 DPAPI 加密）
└─ 抖音旁路：backend 子进程拉起 vendor TikTokDownloader APIServer(127.0.0.1:5560)，
   以 ctypes Job Object 挂入后端进程（后端死则旁路必死，杜绝旧项目 5555 僵尸问题）
```

核心原则：**浏览器与 Python 后端零直连**（一律走同源 webServer 反代）；**业务逻辑 100% 在 Python**；客户端纯展示与交互。

## 2. 目录结构

```text
personal-knowledge-workspace/
├── cordis-plugin/                 # Cordis 插件（npm 包，file: 安装）
│   ├── package.json               # dsh.bundle.patch + dsh.client{platform:web} + exports["./client"]
│   ├── cordis.patch.yml           # 仅 insert 行（安装由 dsh.cmd plugin add 自动并入 profile，勿手改）
│   ├── tsconfig.json
│   ├── src/
│   │   ├── host/index.ts          # 宿主半边：subprocess 托管 + runtime.json Token 交换 + webServer 反代 + health 轮询
│   │   ├── client/index.tsx       # 客户端入口：conversation.view 主 Tab + header 入口按钮
│   │   ├── client/api.ts          # 同源 fetch 封装（超时/重试/错误包络解析/后端状态）
│   │   ├── client/shell/          # 左侧导航壳 + 全局状态横幅（ready/offline/crashed）
│   │   ├── client/pages/          # home / links / knowledge / dataview / pomodoro / settings
│   │   ├── client/components/     # Fluent 2 组件库（Button/Modal/Toast/Pill/条件构建器/图表…）
│   │   ├── client/stores/         # createSnapshotStore 全局状态（后端状态/当前页/配置缓存）
│   │   └── styles/tokens.css      # Fluent 2 令牌（亮+暗；继承旧 design.md 并扩展亮色表）
│   ├── scripts/build.mjs          # esbuild：client（__ModuleLoader banner + CSS 内联 <style>）；tsc：host
│   └── lib/                       # 构建产物 index.js + client.js（安装对象）
├── python-backend/
│   ├── app/
│   │   ├── main.py                # FastAPI 工厂 + lifespan + /api/health + runtime.json 写盘
│   │   ├── api/v1/                # 按模块分路由（system/links/knowledge/dataview/pomodoro/weather/settings）
│   │   ├── core/                  # config（分层读取）、security（Token+DPAPI）、logging、errors（错误码）、Obsidian CLI 路径
│   │   ├── models/                # Pydantic v2 请求/响应模型（契约单一事实源）
│   │   ├── database/              # 连接管理（WAL）、迁移器（user_version）、9 表 DDL
│   │   ├── services/
│   │   │   ├── link_collection/   # queue.py（线程池+状态机）、extractors/（六渠道）、dedup.py、pipeline.py
│   │   │   ├── knowledge_summary/ # 输入解析(pdf/docx/md/txt)、AI 结构化、模板渲染
│   │   │   ├── dataview/          # indexer.py（vault 只读索引）、condition_tree.py、dql_gen.py、validate.py
│   │   │   ├── pomodoro/          # timer.py（时间戳基准）、stats.py
│   │   │   ├── weather/           # open-meteo 客户端 + geocoding + 缓存
│   │   │   ├── ai/                # provider.py（注册表）、deepseek.py（首个实现；httpx 超时/重试）
│   │   │   └── obsidian/          # obsidian_cli.py（抽取适配）+ vault_paths.py + attachments.py
│   │   └── utils/                 # http（重试/UA）、lunar（cnlunar 封装）、win32（DPAPI/Job Object）
│   ├── tests/                     # pytest：抽取器 mock / DQL 黄金样本 / 状态机 / CLI 分块回归
│   ├── vendor/                    # TikTokDownloader（重新克隆上游，记录 commit，GPL-3.0 声明）
│   ├── data/                      # 运行时数据：pkw.db / runtime.json(0600) / tmp/ / logs/
│   ├── requirements.txt           # 锁 av==15.1.0；faster-whisper/rapidocr/playwright/yt-dlp/…
│   └── pyproject.toml
├── shared/api-contracts/          # openapi.json（FastAPI 导出）+ api.md（人读端点表）+ 契约校验脚本
├── scripts/                       # install.ps1 / start.ps1 / stop.ps1 / doctor.ps1 / import-legacy-config.ps1
├── docs/                          # 本 Phase 1 六份文档 + changelog.md
└── README.md
```

## 3. 前后端职责划分

| 层 | 职责 | 明确不做 |
|---|---|---|
| 插件宿主半边 | 子进程托管与生命周期状态机、webServer 反代（附 Token）、SSE 透传、插件级 Config、宿主日志 | 业务逻辑、数据存储 |
| 插件客户端半边 | 六页 UI、导航、表单与状态、SSE/轮询消费、加载/空/错/成功四态、主题跟随 | 任何业务计算；不直连后端端口；不接触 Token |
| Python 后端 | 全部业务：AI 调用、六渠道抽取、队列与状态、Dataview 索引与 DQL、番茄钟、天气/农历、Obsidian 写入、SQLite、配置持久化 | 不监听非回环地址；不在日志/笔记写凭证 |

## 4. HTTP API 设计（/api/v1，版本化）

- 统一包络：`{ok:true, data:…}` | `{ok:false, error:{code:"PKW-xxxx", message, details?}}`；错误码分段（PKW-1xxx 系统 / 2xxx 链接 / 3xxx 归纳 / 4xxx Dataview / 5xxx 番茄 / 6xxx 天气 / 7xxx 设置）。
- 鉴权：后端首启生成随机 Token 写 `data/runtime.json`（0600 ACL，含 port/pid/started_at）；`/api/health` 免鉴权（仅返回 {status,version}），其余全部要求 `Authorization: Bearer`；宿主反代自动附 Token，**浏览器永远接触不到**。
- CORS：仅允许 DSH 同源（同源反代下本不触发，仍显式收紧）；所有外部请求 httpx 超时 + 指数重试（沿用旧项目策略）。
- 耗时任务（链接处理/知识归纳/AI 调用）：提交即返回 task_id，执行走线程池；状态经 SSE `GET /api/v1/tasks/stream`（task_id 可选过滤）推送，前端同时保留 2s 轮询兜底。

| 分组 | 代表性端点 |
|---|---|
| system | GET /api/health；GET /api/v1/system/status（七项配置状态：obsidian_cli/ai_key/sessdata/douyin/xhs/vault/归档目录，各含 level: ok/warn/error/unset） |
| links | POST /api/v1/links/submit {raw_text}（分享文案自动提取）；GET /api/v1/links/tasks?state=&page=；GET /api/v1/links/tasks/{id}（含日志尾）；POST …/{id}/retry；DELETE …/{id}；POST /links/clear{scope}；POST /links/reprocess{ids[]}；GET /links/summary（首页统计：成功/处理中/失败/最近任务） |
| knowledge | POST /knowledge/extract（text|file|url → 原文缓存）；POST /knowledge/organize {task_id, options} → 结构化预览（不落盘）；POST /knowledge/write {task_id, folder, title} → 写入并返回笔记路径 |
| dataview | POST /dataview/index/refresh；GET /dataview/meta（标签/文件夹/类型/来源/状态词表，供构建器下拉）；POST /dataview/preview {condition_tree} → 匹配结果（标题/标签/时间/路径/来源/计数）；POST /dataview/dql {condition_tree, view} → DQL + 校验结果；CRUD /dataview/templates |
| pomodoro | GET/PUT /pomodoro/config；POST /pomodoro/sessions {mode,planned}；POST /pomodoro/sessions/{id}/finish{interrupted}；GET /pomodoro/state（重开恢复）；GET /pomodoro/stats?period=day|week|month |
| weather | GET /weather/forecast?location=（五天，带缓存龄与降级标记）；GET /weather/geo?q=（Open-Meteo geocoding 搜索） |
| settings | GET/PUT /settings/{section}（敏感字段只写不回显，返回 set/unset 掩码）；POST /settings/test/{obsidian|ai|weather|link_platforms}；POST /settings/export|import（配置备份/恢复，敏感值加密随档）；GET /settings/logs/tail?file= |

完整契约在 Phase 2 落地为 `shared/api-contracts/openapi.json`（FastAPI 导出）+ 契约一致性校验脚本。

## 5. 数据库设计（SQLite，WAL，PRAGMA user_version 迁移）

| 表 | 关键列 | 说明 |
|---|---|---|
| app_settings | key PK, value, sensitive 0/1, updated_at | 全局设置 KV；sensitive=1 的值经 DPAPI 加密存储 |
| ai_providers | id PK, name, base_url, api_key_enc, model, temperature, max_tokens, is_default, module_overrides JSON | AI Provider 注册表；module_overrides 支持按模块覆盖模型 |
| link_tasks | id PK(ULID), raw_input, url, url_norm UNIQUE, platform, state, stage, progress, title, note_path, error, retry_count, manual, created_at, updated_at, finished_at | 状态机持久化；url_norm 唯一约束=数据库级防重 |
| link_cache | url_norm PK, payload JSON, fetched_at, ttl | 解析缓存 |
| knowledge_tasks | id PK, source_type, source_ref, raw_path, result_md, status, folder, created_at, updated_at | 归纳任务 |
| query_templates | id PK, name UNIQUE, condition_tree JSON, dql, view, created_at, updated_at | Dataview 查询模板 |
| pomodoro_sessions | id PK, mode, started_at, ended_at, planned_seconds, actual_seconds, interrupted, linked_task | 计时记录（时间戳基准） |
| task_logs | id PK, task_type, task_id, level, ts, message | 任务日志（IDX task_id）；严禁记录凭证 |
| weather_cache | location_key PK, payload JSON, fetched_at | 天气缓存（失败回读上次缓存） |

迁移机制：`PRAGMA user_version` 递增 + 有序迁移脚本（启动时执行，**绝不重建/清空**）；异常退出安全（WAL 自动恢复）；连接用单写多读（`check_same_thread=False` + 写锁），业务并发走线程池。

## 6. 模块调用关系（后端内部）

```text
api/v1 路由 ─► services
link_collection.pipeline ─► extractors(registry) ─► ai.provider ─► obsidian.cli
        │                        │(图片)─► ocr ─► asr(抖音/YT)
        └─► dedup(link_tasks.url_norm + vault search 双保险) ─► obsidian.attachments
knowledge_summary ─► ai.provider ─► templates ─► obsidian.cli
dataview.indexer ─(只读)─► vault 文件系统扫描(frontmatter/正文/字数/链接)
                 └─► condition_tree ─► dql_gen ─► validate ─► obsidian.cli(写查询笔记)
pomodoro.timer ─► app_settings(kv) + pomodoro_sessions；weather ─► open-meteo ─► weather_cache
settings ─► app_settings / ai_providers（DPAPI 加解密在 core.security）
```

**关键决策（Dataview 性能）**：索引器**直读 vault 文件系统（只读）**解析 frontmatter/正文/链接/字数，比 CLI 逐条 read 快几个量级；**一切写操作仍 100% 走官方 Obsidian CLI**（沿用旧项目铁律，附件二进制直写 06_Attachments 例外）。

## 7. 关键技术决策（ADR）

- **D1 UI 承载面**：slot `conversation.view` 注册 1 个主区 Tab「知识工作台」，内部实现自己的 Fluent 2 左侧导航壳（六页）——满足总指令 §4.2 左侧导航与 16:9 布局；memory-evolve 已验证该 slot 承载 8 个整页 Tab 的先例。右栏快速面板（sidebarRightTabs）作可选增强；header 入口按钮沿用模板模式。
- **D2 前后端通信**：浏览器 → 同源 `/pkw/api/v1/*`（webServer prefix 路由）→ 宿主反代 → `127.0.0.1:8790`。不直连后端端口（规避 CORS/Origin fence/未来 Electron 加固三类风险）。SSE 由宿主 handler 直接 `text/event-stream` 透传。
- **D3 Token 交换（关键坑）**：DSH subprocess 会**剥离名字含 KEY/PASSWORD/SECRET/TOKEN 的环境变量**（源码证实），故 Token 绝不经 env 传递——后端写 `data/runtime.json`（0600），宿主读之附 Bearer 头；同理 AI API Key 等一律走文件/SQLite，不走 env 名传值。
- **D4 子进程托管**：`ctx.subprocess.spawn({argv:[…pythonw.exe绝对路径,…], cwd, graceMs, stdio:{stdout:{maxBytes,spill},…}})`；退出事实用 `handle.done`；日志尾用 `collected.stdout.readFrom(offset)`；`ctx.effect(() => () => handle.terminate())` 与 subprocess 服务自身 dispose 双保险。用 **pythonw.exe** 规避控制台闪窗（旧项目 CREATE_NO_WINDOW 教训）。
- **D5 构建与热更**：client.js 用 esbuild 产出（banner `window.__ModuleLoader__.load({id:<包名>,factory})`，CSS 内联 `<style>` 注入——memory-evolve 模式）；host 用 tsc。浏览器半边改动刷新页面即生效；宿主半边改动需重启 GUI。安装只走 `dsh.cmd plugin --profile desktop add file:<cordis-plugin 路径>`，**绝不手改 profile cordis.patch.yml**（重复 id 会崩 loader）。
- **D6 配置分层**：插件 Config（pythonPath/backendPort/autoStart，`static Config = z.object({…})`，持久化到 profile cordis.patch.yml）｜业务配置 → SQLite app_settings｜凭证 → SQLite + DPAPI 加密（ctypes CryptProtectData，零第三方依赖）。客户端不能直接读 Config，经宿主路由暴露非敏感部分。API Key 不进 YAML（虽然 llm-pi-ai 有 apiKeyEnv 先例，但后端直调 API，SQLite+DPAPI 更合适）。
- **D7 客户端依赖边界**：bundle 的 require 限平台静态表（react / react/jsx-runtime / react-dom / react-dom/client / cordis / dsh-client-ui-slots / dsh-client-web-react / dsh-client-ui-primitives / dsh-client-schema-form / dsh-client-runtime/client；另实证可用 dsh-client-store、dsh-client-ui-dockkit、zod）；其余依赖全部内联进 bundle。UI 组件策略：primitives 实证可用的（Button/Input/Modal/Toast/Pill/StateDot 等）直接用，缺的自绘（design.md token 齐备，自绘成本低）。
- **D8 状态管理**：`@deepseek-ai/dsh-client-store` 的 createSnapshotStore（useSyncExternalStore 兼容）做全局状态；不引入额外状态库。
- **D9 日志**：宿主用 ctx.logger；后端滚动文件日志（python-backend/data/logs/，脱敏过滤器）；前端错误统一进 task_logs。
- **D10 时区/农历/天气**：zoneinfo（stdlib）+ 用户可配地区；农历 cnlunar；天气 Open-Meteo（免 Key，geocoding 手动城市；TUN 代理下 IP 定位不可靠——沿用 11-10 调研结论）。
- **D11 抖音旁路**：backend 以 ctypes Windows Job Object（KILL_ON_JOB_CLOSE）托管 vendor APIServer（127.0.0.1:5560），后端任何形式退出旁路必死。

## 8. 旧项目功能迁移映射（详表见 reusable-modules.md）

| 旧资产 | 新位置 | 处置 |
|---|---|---|
| obsidian_cli.py | app/services/obsidian/obsidian_cli.py | 直接抽取适配 |
| extractors/common.py、weixin.py | app/services/link_collection/extractors/ | 直接抽取适配 |
| cache.py、扫码登录×2、测试三件套 | app/utils/ 与 scripts/ | 直接抽取适配 |
| llm.py、server.py 编排、bilibili/xhs/YouTube/douyin | app/services/link_collection/ 与 ai/ | 参照重写（async 化 + SQLite 化） |
| design.md token + web/index.html 交互 | client/styles/tokens.css + components/ | 规范整体继承，亮色扩展 |
| config.json 16 键 | app_settings + ai_providers（DPAPI） | import-legacy-config.ps1 一次性导入 |

## 9. 风险与缓解

| 风险 | 缓解 |
|---|---|
| primitives 导出清单仅为实证子集 | 组件层做薄封装，优先自绘（token 齐备）；只用实证过的 API |
| conversation.view 程序化全屏未确认 | 主区 Tab 方案不依赖全屏；右栏仅作可选增强 |
| DSH 版本升级可能变动 slot/静态表 | 只依赖平台表 + 两个稳定 slot（conversation.view / header.actions）；适配层隔离 |
| asar 类型缺失 | 以实现 JS 为准，宿主侧集成点写冒烟脚本先行验证 |
| vendor/GPL 与重依赖安装（faster-whisper 等） | requirements.txt 锁版本；install.ps1 分步可重试；重依赖标记可选安装（Phase 4 前装齐即可） |
| 新旧项目并存 | 端口隔离（8790/5560）+ dependency-design.md §6 检查表每 Phase 核验 |
