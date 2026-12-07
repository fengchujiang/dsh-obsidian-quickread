# Andy工作台（个人知识工作台）

> **文档性质**：这是插件最早的产品/技术规格原文（开发期记录），保留下来方便理解设计取舍。
> 文中的本地路径（Obsidian vault、旧项目位置）都是原开发机上的位置，不是本仓库的一部分；
> 安装说明请看仓库根目录的 [README.md](../README.md)。

> **一句话**：在 DeepSeek Harness 中运行的 Cordis 插件 —— 一页式个人知识工作台，
> 把「链接收藏（六平台抓取 → AI 整理 → Obsidian）」与「知识归纳（多资料交叉分析 → 知识专题 + 思维导图）」
> 整合为单一 dashboard，并附带 Dataview 查询、番茄时钟、时间天气。
>
> 插件包名 `andy-workspace` · 界面名 **Andy工作台** · 当前版本 **0.21.0**

---

## 一、产品定位与需求边界

### 1.1 用户与场景

用户是外贸/营销方向的知识工作者，日常从各平台收集内容做个人知识管理。
本项目是旧项目 `link_to_obsidian`（链接收藏夹）的**全新重写**（非升级），
旧项目 `link_to_obsidian/` **只读零改动**（可参照抽取，绝不修改）；2026-12-02 起已迁出 DSH 工作区，位于 `C:\Users\Andy\Documents\link_to_obsidian`。

### 1.2 五条核心需求

| # | 需求 | 落地形态 |
|---|---|---|
| 1 | 链接进来即变成**精华笔记** | 受控标签 + 双链 + 未读→已读生命周期，写入 Obsidian `00_Inbox` |
| 2 | 任意文本/文件/链接 → **AI 结构化知识专题** | 多资料交叉分析 → 八节专题 + 思维导图 + 知识关联，写入 `07_Summary` |
| 3 | **单页 dashboard 平铺** | 无侧栏、无分页；所有功能随时可见可操作 |
| 4 | **设置集中、入口唯一** | 顶栏右上角齿轮 → 右侧抽屉（七栏目） |
| 5 | **数据真实、不造假** | 数据未接入必须明确占位；AI 推断必须标注 |

### 1.3 明确不做（用户拍板）

- ❌ 左侧菜单栏 / 模块分页导航
- ❌ 独立 AI 提问卡片（AI 能力嵌入链接收藏与知识归纳流程）
- ❌ 假数据占位、伪造生成文件名、声称未执行的外部调研

---

## 二、系统架构

```text
DeepSeek Harness GUI（Electron 桌面窗口）
└─ Cordis 插件 andy-workspace
   ├─ 宿主半边  lib/index.js
   │   ├─ ctx.subprocess 托管 pythonw 后端子进程（DSH Job Object，插件卸载自动杀）
   │   ├─ /api/health 轮询状态机（stopped / starting / ready / down）
   │   ├─ runtime.json Token 文件交换
   │   │   （DSH subprocess 剥离含 KEY/TOKEN 字样的环境变量 → 必须走文件）
   │   └─ ctx.webServer /pkw prefix 反代（SSE 流式透传，浏览器永不接触 Token）
   └─ 客户端半边 lib/client.js（React）
       ├─ conversation.view 主区整页 Tab「Andy工作台」
       ├─ sidebar.panellist 左栏入口行 + main 面板
       └─ sidebarRightTabs 右栏快捷面板
           └─ 同源 fetch('/pkw/api/v1/…')

Python FastAPI 后端  127.0.0.1:8790
   SQLite WAL + PRAGMA user_version 迁移链 v1–v5（单连接 + RLock）
   ├─ 链接收藏：队列服务 + 六渠道抽取器 + LLM + Obsidian CLI
   ├─ 知识归纳：九阶段引擎（主题理解 → 交叉分析 → 知识拓展）
   ├─ Dataview / 番茄钟 / 天气
   └─ 设置中心：app_settings（敏感值 DPAPI 加密）

CLI 桥  127.0.0.1:8795（系统 pythonw scripts/bridge_cli.py，看门狗开机自启）
抖音旁路 127.0.0.1:5560（系统 pythonw scripts/douyin_server.py，开机自启）

Obsidian Vault「AI」= D:\Temp\New Obsidian\AI
```

### 2.1 三处服务与端口

| 服务 | 端口 | 启动方式 | 说明 |
|---|---|---|---|
| Python 后端 | **8790** | 插件宿主 `ctx.subprocess` 托管 | 插件卸载即杀 |
| CLI 桥 | **8795** | 看门狗（Startup 开机自启，树外） | **必须在 DSH 进程树外**，否则连不上 Obsidian CLI |
| 抖音解析 | **5560** | 开机自启 / 手动 bat | TikTokDownloader vendor |

> 旧项目占用 8765 / 5555，本项目**不得占用**。

### 2.2 CLI 桥的硬约束（20+ 组实测定论）

DSH 用 Job Object 限制其进程树。**限制是传递性的**：从后端派生的任何子进程都访问不到
Obsidian 的 `\\.\pipe\obsidian-cli-Andy` 命名管道，CLI 必然报
`The CLI is unable to find Obsidian`。已逐项排除：`subprocess.Popen`、`DETACHED_PROCESS`、
`CREATE_BREAKAWAY_FROM_JOB`、`cmd start`、**`ShellExecuteW`（等价双击）**、`schtasks`、
环境变量、PATH、cwd、解释器。

**结论**：只有**由 DSH 进程树之外的进程**启动的桥才可用。因此方案是「让它一直可用」：
- **主方案**：`scripts/bridge_watchdog.py` 由 Startup 开机自启（树外），每 10s 探测；
  端口没开就启动；端口开但 CLI 不可用就杀掉重启（**最多 3 次**，防止看门狗自身也在树内时无限杀桥）。
- **手动保底**：`启动CLI桥.bat`（纯 ASCII）——先 taskkill 占用 8795 的旧进程、检测并拉起
  Obsidian、启动桥后轮询端口 + 实测 CLI，用绿/红文字给结论。
- **后端诊断**：`service_launcher.probe_bridge()` 三态 + `repair_hint()` 生成可照做步骤。

---

## 三、功能清单（当前实际状态）

### 3.1 链接收藏

| 能力 | 实现 |
|---|---|
| 六平台抓取 | B站（wbi 签名）/ 公众号（SSR 切分）/ 小红书（SSR→Playwright 兜底）/ 抖音（本地 5560）/ YouTube（yt-dlp + transcript→whisper）/ 网页（文本密度启发式） |
| 去重 | **以 vault 为准**：扫描 `.md` 的 frontmatter `source`；文件在=已收藏，删了=允许重收 |
| 配图策略 | 普通公众号**不下载**；图片型公众号/小红书**下载全部**（≤60 张）→ rapidocr OCR |
| 写入 | **先移动图片再写笔记**（wikilink 带 `06_Attachments/` 前缀）；CLI 分块 ≤1000 字符 |
| 任务列表 | 默认 2 条、展开最多 9 条 |
| 手动启动 | 一键拉起 Obsidian + CLI 桥 + 抖音解析，并实测验证 |

### 3.2 知识归纳（九阶段引擎）

严格对应《Andy AI Knowledge Synthesis Engine》规范：

```text
[1-4] collect → frontmatter → parse_source → fetch_materials
      资料优先级：source 原始资料 > 粘贴原文 > 笔记正文 > Vault 其他 > 外部资料
[5]   extract：主题理解 understand_topics()
      → core_subject / core_objects / core_knowledge / auxiliary / leads /
        overall_subject / multi_topic
      **先理解再总结**，禁止按标题/词频定主题；多主题不得强行合并
[6]   external_research：仅 external_enhanced → research.py 真实检索
      （DuckDuckGo HTML，围绕 core_objects 构词；未获取则明确声明不假装联网）
[7]   vault_search：linker.find_related（标签重合 + 标题相似度）
[8-12] cross_domain → topics → expand → compose
      → 八节正文
[13]  self_check：质量自检（主题错位 / 推断当事实 / 未联网却声称联网 /
      缺章节 / 增量不真实 / 正文过短）
[14]  mindmap：知识脑图-{同标题}.md（markmap 代码块，height: 300）
[15]  link：回填旧笔记「相关知识」（CLI 优先，最多 6 篇）
[16]  verify → done
```

**输出**：`07_Summary/知识归纳-{≤25字标题}.md` + `07_Summary/知识脑图-{同标题}.md`

**八节结构**：一、专题概述 / 二、核心知识体系 / 三、深度分析与知识扩展 /
四、跨领域知识关联 / 五、潜在机会与研究方向 / 六、待解决问题 /
七、后续学习与研究建议 / 八、原始资料与来源（+ 增量模式第九节：本次增量更新记录）

**两个行为分支**：

| 设置 | 取值 | 行为 |
|---|---|---|
| `knowledge.mode` | `incremental`（默认） | 对比已有知识体系，输出「新增/更新/修正/新增专题/尚未解决」；无新增须说明「新增价值有限」 |
| | `fresh` | 独立建立完整体系 |
| `knowledge.depth` | `source_based`（默认） | 硬约束：结论必须可追溯，禁引无关外部知识 |
| | `external_enhanced` | 真实检索后围绕核心对象扩展，保留链接与获取时间 |

### 3.3 Dataview 查询

只读索引器（跳过 `.obsidian`/`.trash`，mtime 增量）+ 条件树引擎（六类条件行、AND/OR）
+ DQL 生成器 + 模板库。**求值引擎与 DQL 生成器双引擎同语义**。

### 3.4 番茄钟

时间戳基准计时（剩余 = planned − (now − started − paused_accum)）+ focus/short/long 循环
+ SVG 圆形进度环 + 前端 1s 插值（5s 服务端校正）+ 日/周/月统计。

### 3.5 时间与天气

- 时间：秒级走时 + 农历查表法（1900–2100 含闰月）+ 城市模糊查找联动天气
- 天气（**0.19.0 稳定性重构**）：
  - **主源 Open-Meteo → 失败自动降级 wttr.in**（免 Key，产出结构完全一致）
  - 网络层：**`requests.Session` 连接池复用**（避免反复 TLS 握手）+ `(5,12)s` 超时
    + 指数退避重试 2 次；requests 缺失自动回退 urllib
  - **6 天预报**（今天 + 未来 5 天），TTL 缓存 + 失败降级 stale
  - 实测：缓存命中 **0ms**、强制刷新 **~220ms**、连续 30 次 **30/30** 成功
- **纯 CSS 天气动画**：按今天 icon 渲染太阳+光芒 / 云 / 雨丝 / 雪花 / 雾带 / 闪电

---

## 四、目录结构

```text
cordis-plugin/          Cordis 插件
├─ src/host/index.ts    宿主半边（子进程 + 健康轮询 + Token + /pkw 反代）
├─ src/client/          客户端半边（React，styles.css 为唯一样式源）
├─ scripts/build.ps1    构建唯一入口（esbuild CLI 直调）
├─ scripts/smoke.cjs    离线端到端 8 项
└─ lib/                 构建产物（client.js + index.js）

python-backend/         FastAPI 后端
├─ app/api/v1/          7 个路由模块（system/settings/links/knowledge/dataview/pomodoro/weather）
├─ app/services/        业务服务（knowledge / link_collection / dataview / pomodoro / weather /
│                       obsidian / ai / service_launcher / settings_* / state_store）
├─ app/database/        SQLite + 迁移链
├─ tests/               14 个测试文件，pytest 156 项
└─ data/                运行时数据（pkw.db / runtime.json / tmp / backups）

scripts/                运维脚本（install / doctor / 桥 / 看门狗 / 自启 / E2E / 稳定性 / 审计）
docs/                   规范与记录（architecture / changelog / ui-spec / phase-plan 等）
AGENTS.md               项目导航（AI 接手必读）
design.md               Fluent 2 设计规范（强制）
```

---

## 五、快速上手

```powershell
# 1. 后端虚拟环境（首次）
powershell -File scripts\install.ps1

# 2. 构建插件产物
powershell -File cordis-plugin\scripts\build.ps1

# 3. 辅助服务（已配开机自启，可重装：scripts\enable_autostart.ps1）
#    启动CLI桥看门狗.bat -> 保证 8795 常驻可用（推荐，开机自启）
#    启动CLI桥.bat       -> 手动保底启动 8795
#    启动抖音服务.bat     -> 5560（TikTokDownloader Web API）

# 4. 环境体检
powershell -File scripts\doctor.ps1

# 5. 测试
cd python-backend; .venv\Scripts\python -m pytest -q; cd ..
cd cordis-plugin;  node scripts\smoke.cjs;            cd ..

# 6. 安装插件（应用内插件页填 file: 路径，或 CLI）
& "$env:LOCALAPPDATA\Programs\DeepSeek Harness\resources\runtime\cli\bin\dsh.cmd" `
  plugin --profile desktop add `
  "file:C:\Users\Andy\Documents\deepseek-harness\default-workspace\personal-knowledge-workspace\cordis-plugin"
```

安装后在会话顶部标签栏出现「Andy工作台」标签；宿主半边改动需重启桌面端（不走热更）。

---

## 六、插件配置（cordis.patch.yml）

| 键 | 默认 | 说明 |
|---|---|---|
| `backendDir` | `<workspace>\python-backend` | 后端目录 |
| `backendPort` | 8790 | 后端端口 |
| `pythonExecutable` | `null` | 覆盖解释器（null → `.venv\Scripts\pythonw.exe`） |
| `autoStart` | `true` | 插件加载即启动后端 |
| `startTimeoutMs` | 60000 | 健康轮询超时 |
| `healthIntervalMs` | 5000 | 就绪后巡检间隔 |
| `graceMs` | 8000 | terminate 宽限 |

---

## 七、UI 标准（强制）

全部界面开发必须严格遵循 **[docs/ui-spec.md](docs/ui-spec.md)**（结构）与
**[design.md](design.md)**（令牌与组件规格）：

- **无左侧菜单栏**：整个界面 = 单一 dashboard
- 顶栏（太阳图标 + Andy工作台 / **⚡手动启动** / 状态 / 搜索 / 铃铛 / 主题 / **设置齿轮** / 头像）
- **开机默认不启动任何服务**：点顶栏「手动启动」一键静默拉起 Obsidian + CLI 桥 + 抖音解析（无任何确认弹窗）
- 时间·天气 hero（**固定 84px 高**）
- 四卡平铺：链接收藏 / 知识归纳 / Dataview查询 / 番茄时钟
- **设置唯一入口 = 顶栏右上角齿轮** → 右侧抽屉（Portal 到 body，避让窗口标题栏）
- 禁止侧栏/分页；禁止改卡片骨架；数据未接入必须明确占位

---

## 八、验收基线

| 检查 | 命令 | 当前结果 |
|---|---|---|
| 后端 pytest | `cd python-backend; .venv\Scripts\python -m pytest -q` | **156 / 156** |
| 插件 smoke | `cd cordis-plugin; node scripts\smoke.cjs` | **8 / 8** |
| 环境体检 | `powershell -File scripts\doctor.ps1` | **12 / 12** |
| 稳定性 | `python ..\scripts\stability_test.py --gui <PORT>` | **28 / 28** |
| 安全审计 | `python ..\scripts\audit_resources.py` | **12 / 12** |

---

## 九、阶段状态

- [x] **Phase 1** 调研与架构
- [x] **Phase 2** 基础框架（插件壳 + 后端骨架 + 四条验收门）
- [x] **Phase 3** UI 框架（dashboard 平铺、亮暗双主题、四态组件、设置七栏目）
- [x] **Phase 4a** 链接收藏核心管线（六渠道 + 队列 + 去重 + SSE + CLI 桥）
- [x] **Phase 4b** 重依赖平台（playwright / rapidocr / faster-whisper / 抖音旁路 / 开机自启）
- [x] **Phase 5** 知识归纳（初版：四类输入 → AI 结构化 → 写入）
- [x] **Phase 6** Dataview 查询
- [x] **Phase 7** 番茄时钟
- [x] **Phase 8** 时间与天气
- [x] **Phase 9** 稳定性与安全
- [x] **Phase 10** 知识归纳引擎重构（0.17.x）：九阶段引擎 / 八节结构 / 真实外部检索 / 质量自检 / 增量记录 / 脑图高度
- [x] **Phase 11** UI 一致性与可用性治理（0.18.x）：按钮四层级 / 图标统一 SVG / 设置入口归一 / 浮层 Portal 与窗口标题栏避让
- [x] **Phase 12** 天气获取稳定性重构（0.19.0）：requests 连接池 + 指数退避重试 + wttr.in 自动降级
- [x] **Phase 13** 纯手动启动模式（0.20.x）：**默认不开机自启** / 顶栏「手动启动」一键静默拉起 / 全部 bat 去 `pause` / **宿主半边拉 CLI 桥**（唯一能绕过 Python 受限 Job 的方式）
- [x] **Phase 14** 微信图文类型判别重写（0.21.0）：**服务端字段判型**（替代内容启发式）/ JS 数组取图 / 杀软写入降级（桥 `/write-file`）/ 空页守卫 / 占位图过滤 / 默认值单源统一

版本变更详见 **[CHANGELOG.md](../CHANGELOG.md)**。
