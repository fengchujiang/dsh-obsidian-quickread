# Obsidian 快读 · Obsidian QuickRead

> **一句话**：DeepSeek Harness 里的**一页式个人知识工作台** —— 链接进来就变成 Obsidian 精华笔记，
> 多份资料变成结构化知识专题，顺带 Dataview 查询、番茄时钟、时间天气。

一个 DSH 插件（`obsidian-quickread`），界面名 **Obsidian快读**。没有左侧菜单、没有分页导航，
所有功能在一页里平铺；设置集中在顶栏齿轮里。宿主半边托管一个 Python FastAPI 后端子进程，
CLI 桥负责把内容真正写进你的 Obsidian 仓库。

> **English**: A one-page knowledge workbench for DeepSeek Harness. Links collected from six
> platforms are turned into AI-structured Obsidian notes; several sources are cross-analysed into a
> knowledge topic with a mind map. Dataview queries, a pomodoro timer and clock/weather live on the
> same page. Everything is local: SQLite on your disk, notes in your own vault, and the LLM endpoint
> is whatever OpenAI-compatible `base_url` you configure. **Windows only** (PowerShell 5.1 +
> `pythonw` subprocess supervision).

---

## 一、能做什么

| 能力 | 形态 |
|---|---|
| 链接收藏 | 微信 / 小红书 / B 站 / 抖音 / YouTube / 普通网页 → 抽取正文 → AI 整理成带标签、双链、未读→已读生命周期的精华笔记，落进 Obsidian `00_Inbox` |
| 知识归纳 | 多份资料交叉分析 → 八节知识专题 + 思维导图 + 知识关联，落进 `07_Summary` |
| Dataview 查询 | 可视化条件编排（文件夹 / 标签 / 日期 / 属性），在面板里直接看结果 |
| 番茄时钟 | 与当前会话绑定的专注计时 |
| 时间天气 | 顶栏时间 + 按地区/时区取的天气 |
| 设置中心 | 顶栏右上齿轮 → 右侧抽屉，六栏目：通用 / Obsidian / AI / 链接 / 天气 / 番茄 |

界面入口有三处：会话主区的整页 Tab、左栏的入口行、右栏的快捷面板，都是同一份数据。

## 二、环境要求

| 项 | 要求 | 说明 |
|---|---|---|
| 系统 | **Windows 10 / 11** | 依赖 PowerShell 5.1、`pythonw.exe`、Job Object 进程约束 |
| DeepSeek Harness | 支持占位槽 `conversation.view` / `sidebarRightTabs` 的版本 | 客户端半边使用这两个槽 |
| Python | **3.12**（64 位） | `scripts/install.ps1` 会建 `python-backend/.venv` 并装依赖 |
| Obsidian | 桌面版，且**已开启命令行接口** | 设置 → 通用 → 高级 → 命令行接口（CLI）打开，且 Obsidian 必须处于运行状态 |
| 模型 | 任一兼容 OpenAI 协议的 API | 在设置里填 `base_url` / `api_key` / `model`，默认指向 DeepSeek |

Python 依赖里有几个**重包**：`playwright`（小红书渲染兜底）、`rapidocr-onnxruntime`（图片 OCR）、
`faster-whisper` + `av`（音视频转写）。首次安装会下载数百 MB，装完不等号于能用 ——
`playwright` 还需要 `playwright install chromium` 才会有浏览器内核。

## 三、安装

1. **装插件**（与其它 DSH 插件同一入口）：

   ```text
   dsh plugin --profile desktop add file:<本仓库路径>
   # 或从 GitHub 直接装：
   dsh plugin --profile desktop add github:fengchujiang/dsh-obsidian-quickread
   ```

   安装器会把 `obsidian-quickread` 并进 profile 的 `cordis.patch.yml`。**不要手工往 profile 里塞
   第二个同名条目** —— 重复 id 会让 loader 崩掉。

2. **建后端环境**（只需一次，几分钟起）：

   ```powershell
   powershell -NoProfile -ExecutionPolicy Bypass -File scripts\install.ps1
   ```

   脚本自检：找不到可用 Python 会直接报错；`pip` 缺失时按 `get-pip.py` → 系统 pip 跨环境安装两条路兜底。

3. **准备 vault**：在 Obsidian 里打开（或新建）一个仓库，至少建这三个目录（名字可在设置里改）：

   ```text
   00_Inbox/        链接收藏落点
   06_Attachments/  正文图片附件
   07_Summary/      知识归纳专题
   ```

4. **首次打开插件**：重启 DSH → 主区「Obsidian快读」Tab → 顶栏齿轮 →
   「Obsidian」填 vault 路径与名称 → 「AI」填 `base_url` / `api_key` / `model` → 保存。
   后端会自动把配置导出成 `scripts/config.json` 供 CLI 桥读取。

5. **拉起 CLI 桥**（写 Obsidian 必需）：双击仓库根目录的 **`启动CLI桥.bat`**。

   > **为什么不能自动**：DSH 用 Job Object 限制它的整个进程树，限制是**传递性**的 —— 从 Python
   > 后端派生的任何子进程都连不上 Obsidian 的命名管道，CLI 必然报
   > `The CLI is unable to find Obsidian`。已实测过的失败路径包括 `Popen` 各种 creationflags、
   > `cmd start`、`DETACHED_PROCESS`、`CREATE_BREAKAWAY_FROM_JOB`、`ShellExecuteW`、`schtasks` 等；
   > 只有**从资源管理器派生**（双击 bat）或在 DSH 主进程里用 `node:child_process` 直接 spawn
   > 才能绕开。所以桥要么双击启动，要么走插件顶栏的「手动启动」按钮（后者由宿主侧拉起）。

6. 想开机自启：`powershell -File scripts\enable_autostart.ps1`，或运行
   `启动CLI桥看门狗.bat`（看门狗会守住 8795）。

## 四、配置项

插件本身的配置走 profile 的 `cordis.patch.yml`（一般不用改）：

| 键 | 默认 | 说明 |
|---|---|---|
| `backendDir` | `null` | Python 后端目录。`null` 表示**按仓库布局自动探测**（`<root>/python-backend` 或 `<root>/../python-backend`）；自定义安装位置时才需要写绝对路径 |
| `backendPort` | `8790` | 后端端口 |
| `pythonExecutable` | `null` | 覆盖解释器，`null` → `<backendDir>/.venv/Scripts/pythonw.exe` |
| `autoStart` | `true` | 随插件启动后端 |
| `startTimeoutMs` | `60000` | 健康轮询超时 |
| `healthIntervalMs` | `5000` | 就绪后巡检间隔 |
| `graceMs` | `8000` | 卸载时进程终止宽限 |

业务配置全在**设置抽屉**里，存在 SQLite 的 `app_settings`；敏感值（AI Key、各站 cookie、
天气 Key）用 Windows **DPAPI** 加密后落库。

### 端口占用

| 服务 | 端口 | 谁拉起 |
|---|---|---|
| Python 后端（FastAPI） | **8790** | 插件宿主 `ctx.subprocess`，插件卸载即杀 |
| CLI 桥 | **8795** | 看门狗 / 双击 bat，**必须在 DSH 进程树外** |
| 抖音解析旁路 | **5560** | 开机自启或手动 bat |

这三个端口若被别的程序占用，插件会起不来或桥连不上。

## 五、数据与隐私

- 所有数据都在本机：笔记写进**你自己的** vault，业务数据在 `python-backend/data/`（SQLite WAL），
  运行期 Token 在 `data/runtime.json`（后端生成，浏览器永不接触 —— 宿主反代时附 Bearer 头）。
- 插件**不上报任何遥测**，不向作者服务器发送内容。唯一的对外网络请求是你在设置里指定的
  模型端点（以及你自己配置的天气 API、你抓取的平台页面）。
- `data/`、`runtime.json`、`scripts/config.json`、各站 cookie 全部在 `.gitignore` 里，
  不会被误提交。

## 六、构建与自测

```powershell
# 构建（改过 src/ 就要重跑；lib/ 是插件入口，必须入库）
cd <仓库根>
pnpm install                 # 或 npm install，只为拿 esbuild
powershell -File scripts\build.ps1

# 离线端到端自测：8 项，不依赖 DSH GUI
node scripts/smoke.cjs
```

`smoke.cjs` 用真实子进程和真实 http 服务模拟宿主，验证：后端拉起到 ready、`/pkw/api/health`
反代、`/pkw/api/v1/system/status` 反代（证明 Token 经 `runtime.json` 注入）、手杀进程 3.5 秒内转
down、重启、重启循环 ×11、卸载后零残留进程且端口关闭、client bundle 装载并注册两个槽位。
前置条件：`.venv` 已建、`lib/` 已构建。

后端自己的测试：

```powershell
cd python-backend
.\.venv\Scripts\python.exe -m pytest -q
```

## 七、已知限制

1. **仅 Windows。** 宿主半边的进程托管、CLI 桥派生、DPAPI 加密都是 Windows 专属实现。
2. **必须开着 Obsidian。** CLI 走命名管道，Obsidian 没运行就是连不上，与插件无关。
3. **抖音解析需要额外放 vendor。** `python-backend/vendor/TikTokDownloader` 是**独立克隆**
   （GPL-3.0），不随本仓库分发；没有它时抖音链接降级为失败，其它渠道不受影响。
4. **首次安装偏重**：`playwright` / OCR / 转写模型加起来数百 MB；OCR 与转写模型首次使用还会再下载。
5. 平台抽取依赖各家页面结构，平台改版可能让某个渠道临时失效 —— 这类修复通常只动
   `python-backend/app/services/link_collection/` 下的单个抽取器。

## 八、目录结构

```text
.
├─ package.json            # 插件清单：dsh.bundle → cordis.patch.yml
├─ cordis.patch.yml        # 把插件作为 loader 条目插进 profile 组合树
├─ lib/                    # 构建产物（插件入口，必须入库）
│  ├─ index.js             # 宿主半边：托管后端 + /pkw 反代
│  └─ client.js            # 浏览器半边：React 工作台
├─ src/
│  ├─ host/index.ts        # 后端进程生命周期、健康状态机、Token 注入、反代
│  └─ client/              # 工作台 UI（链接 / 知识 / Dataview / 番茄 / 设置）
├─ python-backend/
│  ├─ app/                 # FastAPI：api / services / database / core
│  ├─ tests/               # pytest
│  └─ requirements.txt
├─ scripts/                # 构建、安装、桥、看门狗、验证脚本
├─ docs/                   # 架构、UI 规范、设计、产品规格原文
└─ *.bat                   # 服务启动器（双击用，保持 CRLF）
```

## 九、文档

| 文档 | 内容 |
|---|---|
| [docs/architecture.md](docs/architecture.md) | 分层架构、端口、数据流 |
| [docs/ui-spec.md](docs/ui-spec.md) | 界面结构与交互规范 |
| [docs/design.md](docs/design.md) | 视觉令牌与组件规格 |
| [docs/spec-overview.zh.md](docs/spec-overview.zh.md) | 最早的产品/技术规格原文（含开发期取舍） |
| [CHANGELOG.md](CHANGELOG.md) | 逐版本根因与验证记录 |

## 十、许可

本仓库代码采用 [MIT](LICENSE)。第三方组件从其自身许可：
`python-backend/vendor/TikTokDownloader` 为 GPL-3.0（独立克隆，不随仓库分发）。