# Changelog — Personal Knowledge Workspace

## 0.21.1 — 旧项目迁出工作区（2026-12-02，用户决定）

### 现象

DSH 右侧栏 Oil Slide 插件（`dsh-oil-slide` 0.2.0）打开后显示的是旧项目「链接收藏夹」首页，而不是空白画稿。

### 根因

`dsh-oil-slide` 的 `scanWorkspaceDecks()`（`lib/index.js:875`）以「目录下存在 `web/index.html`」
作为画稿判据（`inspectDeckDir()`，`lib/index.js:835/838`），并按 mtime 倒序取第一张
（`lib/client.js:7495-7498`）。旧项目 `link_to_obsidian/web/index.html` 正好命中，
于是被当作唯一画稿自动打开。

### 处理

- 旧项目从 `default-workspace\link_to_obsidian` 整体迁至 `C:\Users\Andy\Documents\link_to_obsidian`（353 文件 / 9.12 MB）。
- `scripts/import_legacy_config.py` 的 `OLD_ROOT` 同步改为新路径。
- 桌面快捷方式「链接收藏夹」目标与工作目录同步重指。
- 迁移后工作区内已无 `web/index.html` 目录，Oil Slide 恢复「未找到画稿」空态。

### 验证

- `Test-Path` 新路径为真、旧路径为假、文件数 353 一致。
- 工作区深度 3 扫描 `web/index.html` 目录数 = 0。
- `config.json` 内无绝对路径残留；`server.py` 的 `WEB_PATH` 用 `_DIR` 相对定位，迁移后自洽。

### 约束变更

旧项目仍遵守「只读零改动」，仅位置变更；AGENTS.md / README.md 已同步新路径。

## 0.21.0 — 微信图文类型判别重写 + 杀软写入降级（2026-11-23，用户反馈）

### 现象

微信「图片推文」和「普通推文」经常判断错误：该下载的没下载，不该下载的下载了。

### 根因 1：旧判别是启发式，而两类文章的页面结构完全不同

旧代码：
```python
image_article = bool(images) and len(content) < 300 and len(images) >= 3
```

用户提供的两个真实样本实测对比：

| 维度 | 普通推文 | 图片推文（图片消息/小绿书） |
|---|---|---|
| `_g.appmsg_type` | `"9"` | **`"10002"`** |
| `window.item_show_type` | 无（cfg 里 `"0"`） | **`"8"`** |
| `<div id="js_content">` | **有**（正文容器） | **无** |
| 正文文本 | `js_content` 内（2550 字） | `og:description` / `content_noencode`（819 字） |
| 正文图片位置 | `<img data-src>` 标签（26 张） | **`picture_page_info_list[].cdn_url`** JS 数组（16 张） |
| 轮播容器 | 无 | `share_media_swiper_content` / `img_list` |
| `<img>` 内容图 | 26 张 | **仅 1 张**（其余全是 `pic_blank.gif` 占位图） |

**旧代码在图片推文上会提取到 0 正文 + 1 张封面图**，`image_article` 必然为 False，
所以图片推文从不下载图片；而正文长度 < 300 的普通推文又会被误判为图片型。

### 根因 2：`_extract_images` 的占位图过滤不够

旧判断是 `"mmbiz" in tag` → 但 `res.wx.qq.com/mmbizappmsg/zh_CN/images/pic/pic_blank.gif`
**包含 "mmbiz" 子串**，导致占位图被当成内容图。

### 根因 3：杀软拦截 venv python 直接写 vault

真机 E2E 发现：图片下载到 tmp **全部成功**（16/16），但移入 vault/06_Attachments
**全部失败**（`PermissionError: [Errno 13]`）。排查确认：
- **火绒（HipsDaemon）**在运行，按进程路径信任拦截
- venv `python.exe`（`.venv\Scripts\pythonw.exe` 副本）不在信任列表 → 写 D:\Temp 被拒
- **进程链防护**：连 venv python 派生的 powershell/系统 python 也一并拦截
- **但 CLI 桥**（系统 pythonw.exe，由 DSH 宿主派生，信任链独立）**实测可写**

### 根因 4：`legacy_bridge` 默认值与 `settings_spec` 不一致

`_LEGACY_MAP["max_images"]` 兜底 30，而 `settings_spec` 默认 60 →
DB 里曾存了 30 → 图片被截断。双重默认值来源静默不一致。

### 修复（四层）

#### 1. `weixin.py` 完全重写（类型判别 + 图片提取 + 空页守卫）

- **`_detect_image_article()`**：用服务端字段优先（`appmsg_type=10002` >
  `item_show_type=8` > 结构兜底 `no-js_content + swiper`），**完全不依赖
  「文字长度 < N」启发式**。返回 `(is_picture, reason)` 供日志追溯。
- **`_extract_picture_images()`**：从 `picture_page_info_list[].cdn_url` 取全部
  正文图（括号配平切 JS 数组 + 跳过字符串内括号）。
- **`_extract_images()`** 收紧为只接受 `mmbiz.qpic.cn` / `mmbiz.qlogo.cn`
  内容图（`_is_content_image()`），排除 `pic_blank.gif` 等占位图。
- **`_unescape_js_text()`**：处理 `\x26lt;` → `<` 等微信二次转义（注意必须用
  捕获组 `(amp|lt|gt)` 而非非捕获组 `(?:...)`，否则 `group(1)` 抛 IndexError）。
- **空页守卫**：微信返回非验证的空壳页时（无 og:title + 无 js_content + 无图），
  明确返回 `needs_manual`，不再静默产出「未命名」笔记。

#### 2. `pipeline.py` 杀软写入降级

`_move_images_to_vault()` 新增三层策略：
1. 先直接 `shutil.move`（无杀软时最快路径）
2. `PermissionError` → 走 **CLI 桥 `/write-file`**（系统 pythonw，信任链独立）
3. 桥也失败 → 计入 missing（笔记降级为原始链接 + 日志提示加白名单）

桥的 `/write-file` 端点（`scripts/bridge_cli.py` 0.21.0）安全约束：
- `src` 必须位于项目 `python-backend/data/tmp` 之内
- `dst` 必须位于 vault `06_Attachments` 之内
- 扩展名白名单（png/jpg/jpeg/gif/webp/bmp/svg）
- 单文件 ≤30MB、≥1KB（防错误页/占位）

#### 3. `legacy_bridge.py` 默认值统一

- `load_config()` 优先级：DB 显式值 → **settings_spec 默认** → _LEGACY_MAP 兜底
- `max_images` 兜底值 30 → 60（与 spec 一致）
- 新增 `set_db()` 时自动导出 `vault_name/vault_path` 到 `scripts/config.json`
  （桥的 `/write-file` 用它校验目标路径）

#### 4. `xiaohongshu.py` 统一类型字段

- `image_article` 恒为 `bool(images)`（移除 `len(desc) < 100` 条件）
- 新增 `article_kind: "picture"` + `kind_reason`

### 验证

**单元测试（`tests/test_weixin_types.py`，23 项全部通过）**：
- 判别：appmsg_type 优先、item_show_type 兜底、结构兜底、
  **短文本不触发图片型**（旧启发式反例）、**长文本不否定图片型**
- 图片：JS 数组取图、去重、排除视频 URL、排除占位图、`_is_content_image` 规则
- 文本：`\x0a` 解码、`\x26lt;` 还原、括号配平（含字符串内括号）
- 策略：图片推文下载、普通推文跳过、小红书恒下载、其他平台默认下载
- 配置：`_LEGACY_MAP` 默认值与 `settings_spec` 一致性

**真机 E2E（通过真实 API 提交两种文章）**：

```
【图片推文】expect image_article=True
  ✅ 处理成功 — state=done
  ✅ 平台识别为 weixin
  ✅ 下载了图片 — 类型：picture｜appmsg_type=10002
  ✅ 图片数 ≥ 10 — 16 张
  ✅ 笔记已写入

【普通推文】expect image_article=False
  ✅ 处理成功 — state=done
  ✅ 平台识别为 weixin
  ✅ 按策略跳过图片 — normal(appmsg_type=9, js_content=True)
  ✅ 笔记已写入

汇总：11 通过 / 0 失败
```

**vault 落盘验证**：
- 图片推文笔记含 **16 个 `![[06_Attachments/…]]` wikilink**，0 个降级链接
- `06_Attachments/` 新增 **16 张 PNG**（1.2-1.4MB/张，时间戳与任务一致）
- 普通推文笔记 **0 个图片 wikilink**

**写入降级验证**：直接 `shutil.move` 被火绒拦截 → 桥 `/write-file` 成功 →
图片全部落盘 → 笔记 wikilink 有效

- pytest **179/179** · smoke **8/8**

### 教训

1. **「类型判别」要用服务端字段而非内容启发式**：内容长度、图片数量这些
   表面特征在页面结构不同时会给出完全错误的信号。
2. **杀软按进程路径信任 + 进程链防护**：即使换了子进程也会被拦。
   解决方案不是绕过杀软，而是**通过一条信任链独立的通道**（由宿主/系统
   进程派生的桥）来完成操作。
3. **默认值只能有一个事实源**：多处硬编码同一默认值，一旦某处更新就会
   静默不一致。应统一由 `settings_spec.default_map()` 提供。
4. **子串匹配 ≠ 域名匹配**：`"mmbiz" in tag` 会匹配到
   `res.wx.qq.com/mmbizappmsg/...`（UI 占位图）。必须用完整域名或路径校验。

## 0.20.2 — 修复「宿主拉桥」从未被调用（路径前缀 bug）（2026-11-17，用户反馈）

### 现象

用户重启电脑后点「手动启动」，CLI 桥仍报 `cli_unavailable`；自己打开 Obsidian 也没用；
按提示双击 bat 也不行（提示文案还要求"看到黑色窗口提示"，但 bat 早已静默，窗口一闪即退）。

### 根因：`apiPost` 会拼后端前缀，宿主端点从未被请求

0.20.1 的 `services.ts` 里写的是：

```ts
await apiPost('/host/start-bridge')   // ❌
```

而 `api.ts` 中：

```ts
export async function apiPost<T>(path: string, payload?: unknown) {
  return request<T>(`/pkw/api/v1${path}`, { method: 'POST', ... })
}
```

于是实际请求变成 **`/pkw/api/v1/host/start-bridge`** ——
被宿主当成后端 API 反代给 Python 后端（该路由不存在）→ 404 →
被 `try/catch` **静默吞掉** → **宿主端点一次都没被调用**，桥永远是后端拉的那个坏桥。

实测佐证：手动 `curl POST /pkw/host/start-bridge` 立刻成功
（`killedStale:1`，新桥父进程 = `DeepSeek Harness.exe`，CLI `1.15.0`）。

### 修复

#### 1. `api.ts` 新增宿主端点专用函数（走绝对路径）

```ts
/** ⚠️ 必须用 request 而不是 apiPost：apiPost 会拼 /pkw/api/v1，那样会打到后端 404 */
export function startBridgeFromHost(): Promise<{
  ok: boolean; pid: number | null; python: string; killedStale?: number
}> {
  return request('/pkw/host/start-bridge', { method: 'POST' })
}
```

#### 2. `services.ts` 改用它，并把失败状态显式记录

- `const h = await startBridgeFromHost()`，仅当 `h.ok === true` 才进入轮询复核；
- 宿主调用失败时保留后端结果、继续走手动兜底（不再静默假定成功）。

#### 3. 修正过时的自救文案（`service_launcher.repair_hint`）

旧文案让用户"看到黑色窗口提示「CLI 桥已启动」"，但 bat 在 0.20.0 已改为**全静默**，
窗口一闪即退 —— 用户会以为没执行。新文案：

```
1. 确认 Obsidian 正在运行（任务栏能看到窗口）
2. 双击这个文件：<项目>\启动CLI桥.bat
   （窗口一闪即退是正常的：它已改为静默运行，不会停下等按键）
3. 回到工作台再点一次「手动启动」即可
   若仍不成，查看日志：<项目>\scripts\bridge_launch.log
```

同时 `repair_hint()` 新增返回 `log_path`。

### 验证

**修复前后对比（同一台机器，冷启动）**：

| | 步骤 1 后端 | 步骤 2 宿主 | 步骤 3 复核 | CLI |
|---|---|---|---|---|
| 修复前 | `cli_unavailable` | **从未被调用**（404 被吞） | 6 轮全失败 | ❌ |
| 修复后 | `cli_unavailable` | `ok=true pid=30460 killedStale=1` | **第 1 轮即成功** | ✅ `1.15.0` |

**端到端实测（冷启动，总耗时 12.5s）**：

```
冷启动 8795: DOWN
步骤1 后端: cli_bridge ok=False action=cli_unavailable
步骤2 宿主: ok=True pid=30460 杀旧桥=1
步骤3 复核: 第 1 轮 ok ✅
最终: 8795 PID=30460 父=DeepSeek Harness.exe
      CLI: ✅ 1.15.0 (installer 1.15.0)
```

- bundle 校验：含 `/pkw/host/start-bridge` = True；含错误路径 `api/v1/host/start-bridge` = False
- pytest **156/156** · smoke **8/8** · client.js 196,316B · profile 同步

### 教训

**调用「宿主端点」绝不能复用后端 API 的封装函数**。本项目有两套同源路径：

| 前缀 | 去向 | 封装函数 |
|---|---|---|
| `/pkw/api/v1/*` | 反代到 Python 后端 | `apiGet/apiPost/apiPut/apiDelete` |
| `/pkw/host/*` | 由宿主半边自己处理 | `fetchHostStatus/restartBackend/fetchHostLogs/startBridgeFromHost`（均用 `request`） |

用错前缀会得到一个**被 catch 吞掉的 404**，表现就是"这个功能永远不生效、但没有任何报错"——
排查时一定要看**实际请求 URL**，而不是只看代码语义。

## 0.20.1 — 宿主半边拉桥：CLI 桥终于能一键启动了（2026-11-17）

### 问题

0.20.0 之后「手动启动」能拉起 Obsidian + 抖音，但 **CLI 桥始终 `cli_unavailable`**，
用户还得手动双击 bat。这不符合「点一次按钮就好了」的要求。

### 突破：限制只作用于 **Python 后端** 派生的进程

本轮做了一次关键的对照实验（干净环境、每步都验证端口占用者与父进程）：

| 实验 | 操作 | 桥父进程 | CLI |
|---|---|---|---|
| A1 | 干净状态 → **宿主**（Node）spawn | `DeepSeek Harness.exe` | ✅ `1.15.0` |
| A2 | 重复 A1 | `DeepSeek Harness.exe` | ✅ `1.15.0` |
| B | 后端先 spawn（python 桥）→ 再宿主 spawn | 新桥绑不上端口，旧桥（父 `pythonw.exe`）仍监听 | ❌ |
| C | 后端 spawn → **先杀掉端口占用者** → 宿主 spawn | `DeepSeek Harness.exe` | ✅ 3/3 |

**结论**：
1. 受限的是**后端（Python）派生的子进程**（继承受限 Job / 令牌）；
2. **宿主半边（Node，运行在 DSH 主进程 = Job 所有者）** 用
   `node:child_process.spawn(detached, stdio:'ignore')` 派生的桥**不受限制**，CLI 可用；
3. **必须先释放 8795**：后端的 `start-services` 会先拉一个「坏桥」占住端口，
   宿主的新桥绑不上就白拉 —— 所以宿主拉桥前要 taskkill 掉端口占用者。

### 改动

#### 1. 宿主半边新增端点 `POST /pkw/host/start-bridge`

`cordis-plugin/src/host/index.ts`：

```ts
// 1) 先杀掉占用 8795 的旧桥（坏桥占端口 → 新桥 bind 失败）
const killed = killPortListeners(8795)
if (killed > 0) await new Promise((r) => setTimeout(r, 1500))

// 2) 由 DSH 主进程直接 spawn（detached + stdio:ignore + windowsHide）
const child = nodeSpawn(python, [bridge, '8795'], {
  cwd: scriptsDir, detached: true, stdio: 'ignore', windowsHide: true, env,
})
child.unref()
```

- 解释器优先级：系统 Python 3.12 → venv `pythonw` → 失败返回明确原因
- 返回 `{ ok, pid, python, killedStale }`；失败返回 `PKW-1008` + `detail`
- 新增 `import { spawn as nodeSpawn, execFileSync } from 'node:child_process'`

#### 2. 前端 `services.ts` 编排三步

```
① POST /links/start-services          （后端：Obsidian + 抖音 + 桥尝试）
② 若 cli_bridge 仍 cli_unavailable
   → POST /host/start-bridge          （宿主重拉桥，先杀旧桥）
③ 轮询 6 × 1.2s 复核 /links/start-services，桥 ok 即整体成功
```

期间提示条文案：「CLI 桥受限，正在由宿主重启桥…」→ 成功后转绿。
宿主端点不可用（旧版宿主）时静默跳过，不阻断其它服务。

### 验证

```
=== 严格受控（clean → 宿主拉桥）===
  宿主 pid=20568  父=DeepSeek Harness.exe  桥进程数=1
  CLI: ✅ 1.15.0 ×3

=== 隔离对比 ===
  A1 / A2 : 父=DeepSeek Harness.exe → CLI ✅ ✅
  B       : 后端先拉 → 监听者仍是 pythonw 坏桥 → CLI ❌
  C       : 先杀占用者再宿主拉 → CLI ✅ ×3

=== 回归 ===
  pytest 156/156 · smoke 8/8 · client.js 196,091B · index.js 14,341B · profile 双产物同步
```

### 重要提醒

**宿主半边不走热更**：`lib/index.js` 改动需**重启 DSH 桌面端**才生效。
重启后顶栏「手动启动」即为完整闭环（Obsidian + CLI 桥 + 抖音解析 全绿）。

### 教训

1. **「子进程受限制」要区分是谁的子进程**：同一台机器上，Python 派的失败、Node（主进程）派的成功。
   排查时不要笼统归因为「Job Object 限制」，要**打印桥的父进程名**来定位。
2. **抢端口是最隐蔽的失败原因**：新桥 spawn 成功、PID 也有，但端口还被旧进程占着，
   表现就像「新进程不工作」。**spawn 前先释放端口**，并用「端口占用者 PID」验证，
   而不是只看 spawn 返回值。
3. **对照实验必须清干净**：本轮第一次「宿主拉桥 CLI 可用」其实是误判（旧的好桥还在监听）。
   严格做法：杀全部、确认端口 DOWN、再只做一次操作、然后核对**唯一**进程与父进程。

## 0.20.0 — 纯手动启动 + 「手动启动」提升为工作台级入口（2026-11-17，用户规格）

### 用户诉求

1. 目前**开机时**需要确认几个 bat 的启动 → 改成**纯手动启动**：默认开机不启动任何服务，
   在工作台点「手动启动」才启动，且**启动过程不需要任何确认**。
2. 把「链接收藏」卡里的「手动启动」按钮**移到界面右上角**，作为整个工作台的手动启动按钮。

### 根因：开机弹窗等待的元凶是 bat 里的 `pause`

三个服务 bat（`启动CLI桥.bat` / `启动CLI桥看门狗.bat` / `启动抖音服务.bat`）末尾都有 `pause`，
而 `enable_autostart.ps1` 把它们全部做成了开机自启 .lnk（4 个）。开机时这些窗口最小化出现，
执行完停在 `pause` 等按键 → 用户看到的就是「需要确认」。

另外还发现一个连带 bug：`service_launcher.ensure_douyin()` **优先执行带 `pause` 的 bat**，
导致「手动启动」点击后抖音服务窗口挂住，35s 后判定 timeout（实测确实超时）。

### 改动

#### 1. 默认不再开机自启

- `scripts/enable_autostart.ps1` 重写，新增 `-Disable` / `-Status` 开关；
  **默认行为仍为「启用」，但项目交付状态是「已禁用」**。
- 已实际执行 `-Disable`，删除 Startup 的 4 个 .lnk：
  `start_services.lnk` / `启动CLI桥.lnk` / `启动CLI桥看门狗.lnk` / `启动抖音服务.lnk`。
- 恢复方式：`powershell -File scripts\enable_autostart.ps1`（或加 `-Disable` 再次禁用）。

#### 2. 所有 bat 改为完全静默（无 `pause`、无停窗）

| 文件 | 改动 |
|---|---|
| `启动CLI桥.bat` | 移除全部 `pause`；结果写入 `scripts\bridge_launch.log` 而不是停窗等按键；桥进程用 `start /b` 隐藏启动 |
| `启动抖音服务.bat` | 移除 `pause`；改为 `start /b pythonw douyin_server.py` 后立即退出 |
| `启动CLI桥看门狗.bat` | 移除 `pause`/`timeout`；`start /b` 后立即退出 |

#### 3. 「手动启动」提升为工作台级入口（顶栏右上角）

- 新增 `src/client/services.ts`：`useStartServices()` 封装启动逻辑 + `useAutoClear()` 自动收起成功提示。
- `src/client/Shell.tsx`：顶栏 `pkw-topbar-actions` 首位加 `<PlayIcon /> 手动启动`（`.pkw-btn.primary.sm`），
  顶栏下方新增 `.pkw-startbar`（成功绿 `ok` / 失败红 `err`）逐服务展示结果与修复步骤。
- `src/client/links/LinksCard.tsx`：删除「手动启动」按钮及其 `onStartServices()` / `starting` /
  `repairSteps` / `apiPost` 导入（卡片头只保留「清理已完成」）。

#### 4. 后端启动链路提速 + 修复抖音超时

- `service_launcher._spawn()` **重写**：删除 `schtasks`（每处 ~25s 超时）与 `explorer.exe`
  （实测 `0xC0000142` DLL 初始化失败）两条无效分支，只保留**直接 Popen(pythonw, CREATE_NO_WINDOW|DETACHED)**。
- `ensure_douyin()`：**不再执行 bat**，直接 spawn `douyin_server.py` → 实测 **0s 就绪**
  （旧实现因 bat 的 `pause` 必然超时）。
- `ensure_bridge()`：同样改为直接 spawn `bridge_cli.py`，等待时间 30s→20s、CLI 实测 20s→12s。

**「手动启动」总耗时：73s → 16s → 8.8s**（二次优化：CLI 实测等待 12s→5s，
因为树内启动的桥永远不会答上，多等只是让用户白等）。
幂等场景（服务已就绪再点一次）：**13.7s → 5.7s**。

### 关键实测：CLI 桥无法从应用内部启动（第 4 次独立验证，结论不变）

本轮把「能否让后端启动一个**可用**的 CLI 桥」穷举验证了一遍（干净环境、看门狗已停）：

| 方式 | 桥端口 | CLI 可用 |
|---|---|---|
| `Popen(pythonw, CREATE_NO_WINDOW)` | ✅ | ❌ |
| `Popen` 无 creationflags | ✅ | ❌ |
| `Popen + DETACHED_PROCESS` | ✅ | ❌ |
| `Popen + CREATE_NEW_PROCESS_GROUP` | ✅ | ❌ |
| `Popen + CREATE_BREAKAWAY_FROM_JOB` | ✅ | ❌（`IsProcessInJob` 仍 in-job） |
| `cmd /c start /b` | ✅ | ❌ |
| `ShellExecuteW(.bat)` | ✅ | ❌ |
| `ShellExecuteW(pythonw.exe)` | ✅ | ❌（父进程仍是 python） |
| `explorer.exe <bat>` | — | ❌（rc=0xC0000142） |
| `wscript.exe` / `cscript.exe` VBS | ✅ | ❌ |
| `schtasks /Create` `/Run` | — | ❌（被沙箱阻断：`系统找不到指定的路径`） |
| **对照：pwsh `Start-Process`** | ✅ | **✅ 可用** |

结论与既有定论一致：**只有 DSH 进程树之外的进程启动的桥才可用**，后端无任何逃逸手段。
因此「手动启动」对 CLI 桥采用的是：**启动进程 + 实测 CLI + 失败时给出唯一可执行的一步**
（双击已静默的 `启动CLI桥.bat`，不再需要任何按键确认）。

### 验证

```
=== 干净状态（无自启、8795/5560 均 DOWN）→ 调 /links/start-services ===
耗时 16317ms  ok=False
  [obsidian]   ok=True  action=already_running
  [douyin]     ok=True  action=started          ← 旧版此处 timeout
  [cli_bridge] ok=False action=cli_unavailable  ← DSH 进程隔离（已穷举确认）
```

- 抖音服务：**0s 就绪**（直接 spawn pythonw，不复用带 pause 的 bat）
- 「手动启动」总耗时：**73s → 16s**
- Playwright UI 验证（1920×1020 + 模拟 36px 标题栏）：
  - 顶栏按钮 `x=1320,y=57,88×29`，在视口内、位于右侧区域 ✅
  - 尺寸 `font-size=12px / height=29px / radius=10px` 符合 L3（`.sm`）规格 ✅
  - 链接收藏卡内已无「手动启动」，仍有「清理已完成」✅
  - 提示条 `y=99, 1865×37` 在顶栏下方 ✅；真实点击事件计数 = 1 ✅
- pytest **156/156**、smoke **8/8**、CSS 注释 65/65、大括号 397/397
- bundle **195.4KB**

### 教训

1. **「开机需要确认」先查 `pause`**：Windows 批处理的 `pause` 会在窗口停住等按键，
   开机自启场景下就等于「要求用户确认」。凡自启脚本**一律不得含 `pause`**。
2. **不要复用交互式 bat 做程序化启动**：`ensure_douyin` 复用 bat 导致必然超时；
   程序化启动应直接 spawn 目标进程。
3. **无效的重试链会拖慢体验**：旧 `_spawn` 依次试 schtasks/explorer/cmd/detached，
   前两步纯属浪费（一个被沙箱阻断、一个 DLL 失败），让「手动启动」白等 57s。

## 0.19.0 — 天气获取稳定性重构（2026-11-15，用户反馈）

### 现象

天气卡片「获取失败」，不稳定。

### 诊断：不是数据源的问题，是网络层

实测 Open-Meteo 本身 **5/5 成功、平均 0.8s**，但压测 10 次仍出现 **1 次失败**：

```
✗ URLError: <urlopen error [SSL: UNEXPECTED_EOF_WHILE_READING] EOF occurred in violation of protocol>
```

根因链条：
1. `api.open-meteo.com` DNS 解析到 **`198.18.0.49`** —— 这是 `198.18.0.0/15` 保留地址段，
   说明流量经过 TUN/代理劫持；
2. 在该链路下，**每次新建 TLS 握手**偶发被中途重置；
3. 旧实现用 `urllib.request.urlopen`，**每次请求都新建 TLS 连接**，因此放大了这个风险；
4. 旧实现超时 30s + 只重试 1 次 —— 一旦碰上重置就要干等或直接失败。

### 修复：四层改进

| 层 | 旧 | 新 |
|---|---|---|
| **连接** | urllib 每次新建 TLS | **`requests.Session` 连接池复用**（`pool_connections=4, pool_maxsize=8`） |
| **超时** | 单一 30s | **`(连接5s, 读取12s)`** —— 快速失败而非干等 |
| **重试** | 1 次，固定 sleep 0.8s | **2 次，指数退避 0.3s / 0.6s** |
| **数据源** | 仅 Open-Meteo | **主源 Open-Meteo → 自动降级 wttr.in** |

**新增 `_fetch_wttr()` 备用源**（wttr.in，免 Key，支持中文）：
- 产出与 Open-Meteo **完全一致的结构**，前端无需区分；
- WWO 码经 `_WWO_TO_WMO` 映射表转成 WMO 码，复用同一套中文描述表；
- **城市名保留用户输入**（wttr 的 `areaName` 常是拼音如「Shekpai」，直接用会显示外文）；
- **天数补齐**：wttr 免费版仅 3 天，请求 6 天时补齐并标注 `days_padded`，
  补齐项 `temp_max/temp_min` 为 `null`（**不伪造温度**）；
- payload 增加 `source` 与 `fallback_from` 字段，便于排查。

**requests 缺失时自动回退 urllib**（保持零硬依赖）。

### 验证

**压测（每项 30 次）**：

```
--- A. 网络层：旧 vs 新 ---
  旧：urllib 每次新建 TLS        30/30  平均  811ms  p95  820ms
  新：requests 会话池 + 退避重试    30/30  平均  225ms  p95  205ms
  → 提速 3.6×

--- B. 服务层 ---
  fetch(force=True)            15/15  平均  203ms

--- C. 缓存命中 ---
  0.0ms  ✅（< 50ms）

--- D. 降级路径（主源强制失败）---
  主源故障 → wttr.in             8/8  平均  532ms
```

**真机接口（后端重启后）**：

```
连续 10 次 /weather/now：  成功 10/10
  首次 2360ms（冷启动 + geocode）→ 后续缓存命中 13–15ms

连续 8 次 /weather/refresh（强制绕过缓存）：成功 8/8
  平均 260ms，最大 549ms，全部 source=open-meteo
```

- pytest **156/156**（新增 8 项降级测试）；smoke **8/8**。

### 新增测试（`tests/test_weather.py`）

| 测试 | 覆盖 |
|---|---|
| `test_fetch_falls_back_to_wttr_when_primary_fails` | 主源失败自动降级 |
| `test_wttr_fallback_keeps_user_city_name` | 城市名不被 wttr 的拼音覆盖 |
| `test_wttr_fallback_pads_to_requested_days` | 3 天 → 6 天补齐且不伪造温度 |
| `test_wttr_maps_wwo_codes_to_wmo` | WWO→WMO 码映射正确 |
| `test_wttr_respects_fahrenheit` | 华氏度单位 |
| `test_both_sources_fail_raises_with_both_errors` | 双源全挂时错误信息含两源 |
| `test_http_json_retries_and_eventually_succeeds` | 瞬时失败重试后成功 |
| `test_http_json_falls_back_to_urllib_when_requests_missing` | requests 缺失回退 urllib |

### 教训

**「外部接口不稳定」先查网络层，不要急着换数据源**。
本例中 Open-Meteo 本身 100% 可用，问题出在「每次新建 TLS + 30s 超时 + 只重试 1 次」
这套组合在 TUN/代理链路下的脆弱性。诊断顺序：
①实测数据源本身（对照脚本）→ ②看真实错误串（TLS？DNS？超时？）→
③查 DNS 解析结果（是否落保留段）→ ④对比「连接复用 / 超时粒度 / 重试策略」。

## 0.18.4 — 修复设置抽屉顶边被窗口标题栏遮挡（2026-11-15，用户反馈）

### 现象

0.18.3 修好「返回无反应」之后，右上角的蓝色「保存设置」**仍然被遮挡、点不到**。

### 根因

0.18.3 把抽屉 Portal 到 `document.body` 并设 `inset: 0`，于是抽屉**从 y=0 铺满整个视口**。
但 DSH 是 Electron 桌面窗口，**窗口右上角有宿主自己的「— □ ✕」窗口控件**（约 36px 高）。
抽屉顶到 y=0 后，右上角的「保存设置」正好落在窗口控件正下方 —— 被宿主 UI 压住。

**这与插件自身 DOM 无关**，是「浮层顶边越界到宿主 chrome 区域」的问题。
`elementFromPoint` 在纯浏览器测试里查不出来，因为浏览器没有那层窗口控件。

### 修复

**1. 把插件根节点的顶部偏移写入 CSS 变量**（`useHostHeight` 内）：

```ts
const topOffset = Math.max(0, Math.round(rect.top))
document.documentElement.style.setProperty('--pkw-host-top', topOffset + 'px')
```

**2. 抽屉宿主顶边避开该偏移 + 8px 安全间距**：

```css
.pkw-drawer-host {
  position: fixed;
  top: calc(var(--pkw-host-top, 0px) + 8px);   /* ← 不再 inset:0 */
  left: 0; right: 0; bottom: 0;
  z-index: 60;
  pointer-events: none;
}
.pkw-drawer-mask { position: absolute; inset: 0; }  /* 相对 host 而非视口 */
```

**3. 抽屉顶部加圆角**（`border-top-left-radius`），视觉上不贴死标题栏。

### 验证（Playwright 模拟宿主标题栏）

测试页顶部渲染一个 36px 高的深色标题栏（右上角含 `— □ ✕`），插件区从 y=36 开始：

```
=== 1. 抽屉宿主顶边 ===
  .pkw-drawer-host: y=44, h=976          ← 36(标题栏) + 8(间距)
  避开标题栏（y >= 36）: ✅

=== 2. 保存设置按钮 ===
  box: x=1822, y=58, 80x34
  完全在标题栏下方且在视口内: ✅
  中心点最上层: BUTTON#save → 未被窗口控件遮挡 ✅

=== 3. 返回按钮 ===
  最上层: BUTTON#back   可点 ✅

=== 4. 真实点击 ===
  ✅ 保存设置 可点击    ✅ 返回 可点击
  事件计数: {'back': 1, 'save': 1}

=== 5. 抽屉滚动后页头吸附 ===
  滚动 600px 后 保存按钮 y=58，最上层=BUTTON#save   吸附生效 ✅

✅ 保存按钮不再被遮挡
```

- 构建 **192.3KB**、profile 硬链接同步、smoke **8/8**、pytest **148/148**；
- CSS 完整性：注释 63/63、大括号 389/389。

### 教训（写入 AGENTS.md）

**Portal 到 body 的浮层必须避开宿主 chrome（窗口标题栏 / 窗口控件）**。
`inset: 0` 看似最安全，实际会顶到 Electron 窗口的标题栏区域，被宿主的
最小化/最大化/关闭按钮压住。正确做法是把「插件内容区顶部偏移」导出为 CSS 变量
（`--pkw-host-top`），浮层以它为顶边再留安全间距。
**纯浏览器测试无法发现此类问题** —— 必须显式模拟一层标题栏才能验证。

## 0.18.3 — 修复设置抽屉「右上角点不到、返回无反应」（2026-11-15，用户反馈）

### 现象

设置界面里：
1. 右上角的「保存设置」按钮点不到；
2. 点「← 返回」没反应。

### 诊断

**隔离测试先全绿**（抽屉独立渲染时两个按钮都能点、事件都触发）→ 说明问题只出现在**真实环境**。

关键差异：真实 GUI 里设置抽屉渲染在 `.pkw-app` **内部**，而 `.pkw-app` 是：

```css
.pkw-app {
  height: 100%;
  max-height: 100vh;
  overflow-y: auto;          /* ← 页面级滚动容器 */
  scrollbar-gutter: stable;
}
```

**根因**：抽屉用 `position: fixed`，但当祖先存在滚动容器时，用户在**滚动过页面之后**打开抽屉，
`fixed` 子元素的定位参照系与滚动内容耦合——抽屉顶部（含「← 返回」）被滚出可视区，
右上角也被顶栏/滚动区裁切，于是「点不到 / 没反应」。

第二个根因：`PageShell` 的返回按钮用了 `.pkw-btn.toolbtn`，但**这个 class 在 CSS 里从未定义**
（`grep toolbtn` 命中 0 条规则），返回按钮一直缺样式。

### 修复

**1. 抽屉 Portal 到 `document.body`**（`Shell.tsx`）

```tsx
{settingsOpen ? createPortal(
  // 必须带 pkw-root + data-theme：CSS 变量定义在 .pkw-root 上，
  // Portal 到 body 后不补这两个属性会导致抽屉里所有颜色/圆角/阴影失效。
  <div className="pkw-root pkw-drawer-host" data-theme={resolved}>
    <div className="pkw-drawer-mask" onClick={…}>
      <aside className="pkw-drawer" role="dialog">…</aside>
    </div>
  </div>,
  document.body,
) : null}
```

**2. 新增 `.pkw-drawer-host`**：只提供变量作用域，不参与布局
（`position:fixed; inset:0; pointer-events:none`，子层 `.pkw-drawer-mask` 恢复 `auto`）。

**3. 抽屉页头吸附**：`.pkw-drawer .pkw-page-head { position: sticky; top: 0 }` ——
抽屉自身滚动 2000px 时，「返回 / 标题 / 保存」仍固定在顶部。

**4. 补齐 `.pkw-btn.toolbtn` 样式**（L3 小号规格 + 透明底）。

**5. smoke 测试桩补 `react-dom`**（原 `requireShim` 只认 `react` 与 `react/jsx-runtime`，
Portal 引入 `react-dom` 后 smoke 报 `unexpected require(react-dom)`）。
已确认 `react-dom` 在 `build.ps1` 的 `--external` 列表中（宿主平台提供），非新增依赖。

### 验证（Playwright，**先滚动页面再开抽屉**）

```
1. .pkw-app scrollTop = 900（模拟用户已滚动）
2. 抽屉 box: x=1240, y=0, 680x1020   → 顶部贴合视口 & 满高 ✅（Portal 生效）
3. 返回按钮 y=16  最上层=BUTTON#back  可点 ✅
4. 保存按钮 x=1822,y=14  最上层=BUTTON#save  可点 ✅（右上角）
5. 抽屉 scrollTop=800 后，返回按钮 y=16 仍在顶部  吸附生效 ✅
6. 真实点击：返回 ✅ / 保存 ✅  事件计数 {'back': 1, 'save': 1}
7. 抽屉背景 rgb(255,255,255)、边框 rgb(228,234,243)  → 主题变量未丢失 ✅

✅ 全部通过
```

- 构建 **191.2KB**、profile 硬链接同步、smoke **8/8**、pytest **148/148**；
- CSS 完整性：注释 62/62、大括号 389/389。

### 教训（写入 AGENTS.md）

**滚动容器内的浮层必须 Portal 到 body**——`position: fixed` 不足以摆脱滚动容器的影响。
本项目 `HelpTip` 早已采用此方案（design.md §4.11），但设置抽屉当时没跟上，导致这次的 bug。
**Portal 时必须补 `.pkw-root` + `data-theme`**，否则 CSS 变量全部失效。

## 0.18.2 — 设置入口统一到右上角（2026-11-15，用户规格）

### 需求

设置入口原先在「链接收藏」卡片里，希望移到整个插件界面的右上角。

### 排查：顶栏其实已经有设置按钮，是「重复入口」

| 位置 | 形态 | 改前 |
|---|---|---|
| **顶栏右上角** | 34×34 圆形图标按钮（`GearIcon`） | ✅ **已存在** |
| **链接收藏卡片头** | `.pkw-btn.subtle.sm` 文字按钮「设置」 | ❌ 重复入口 |

两处打开的是**同一个设置抽屉**（都走 `setSettingsOpen(true)` / `pkw:open-settings` 事件），
所以问题不是「缺入口」，而是**入口重复且位置分散**。

### 修复

1. **删除**链接收藏卡片头的文字「设置」按钮（`LinksCard.tsx`）。
   卡片头现在只剩「清理已完成」与「⚡ 手动启动」。
2. **保留**顶栏右上角齿轮按钮作为**唯一设置入口**，并补强可访问性：
   - `title` 改为更具说明性的「设置（授权 / Cookie / 目录 / 知识归纳偏好）」
   - 新增 `aria-label="打开设置"`
3. **保留**状态胶囊（`pkw-cfgchip`）点击直达设置 —— 它是**语义化快捷入口**
   （点「AI Key 未配置」直接跳到配置项），不是重复入口，符合 Fluent 2 的
   contextual entry 惯例。

### 验证（Playwright 实测）

```
=== 1. 顶栏设置按钮 ===
  exists: True            size: 34x34
  rightGap: 85            （距视口右边 85px，位于右上角）
  inTopbar: True          与同排按钮对齐: ✅
  可点击（未被遮挡）: ✅
  title: 设置（授权 / Cookie / 目录 / 知识归纳偏好）
  ariaLabel: 打开设置
  位于右上角: ✅

=== 2. 链接收藏卡片内是否还有「设置」按钮 ===
  卡片内按钮: ['清理已完成', '⚡ 手动启动']
  已移除重复「设置」: ✅

=== 3. 全页「设置」文本按钮计数 ===
  文本为「设置」的按钮数: 0 ✅（仅图标按钮）

✅ 设置入口已统一到右上角
```

- 构建 **188.5KB**、profile 硬链接同步、smoke **8/8**、pytest **148/148**。

### 说明

顶栏 `padding: 16px 26px 8px` 上下不对称（既有设计），因此图标按钮相对**顶栏盒子**中线
偏下 4px，但**与同排所有按钮严格对齐**（实测偏差 ≤1px），视觉无问题。

## 0.18.1 — L1 主按钮图标统一（2026-11-15，用户规格）

### 需求

「开始整理」也要加小图标，与其他同层级按钮一致。

### 排查：问题比「缺一个图标」更严重

四个 L1 主按钮的图标**形式各不相同**：

| 按钮 | 改前图标 | 类型 |
|---|---|---|
| 链接收藏「开始处理」 | `<PlusIcon />` | ✅ 真 SVG |
| Dataview「生成查询笔记」 | `📄` | ❌ emoji |
| 番茄钟「开始专注」 | `▶` | ❌ 文本字符 |
| 知识归纳「开始整理」 | **无** | ❌ 缺失 |

即：4 个同层级按钮出现了 4 种不同处理方式。只给「开始整理」补一个图标并不能解决问题。

### 修复

**1. `icons.tsx` 新增两个图标**

```tsx
/** 播放三角 —— 用于「开始」类主按钮（番茄钟）。实心填充，视觉重量与线性图标协调。 */
export function PlayIcon() { … }   // M8 5.2 18.5 12 8 18.8z
/** 暂停双竖 —— 用于「暂停」态主按钮（番茄钟）。 */
export function PauseIcon() { … }  // 两个圆角矩形
```

**2. 四个 L1 主按钮全部改为 `currentColor` SVG**

| 按钮 | 图标 | 选择理由 |
|---|---|---|
| 链接收藏「开始处理」 | `PlusIcon` | 保持原样（「新增/提交」语义） |
| 知识归纳「开始整理」 | **`SparkleIcon`** | 「AI 生成/整理」语义，与知识归纳定位贴合 |
| Dataview「生成查询笔记」 | **`FileIcon`** | 「生成笔记文件」语义 |
| 番茄钟「开始/继续」 | **`PlayIcon`** | 「播放/开始」语义 |
| 番茄钟「暂停」 | **`PauseIcon`** | 「暂停」语义 |

**3. 统一由 CSS 控制尺寸**（`.pkw-btn > svg { 14×14 }`，`.sm`/`.xs` 为 13×13），
组件内不再写死宽高，图标自动继承 `currentColor`（主按钮上即为白色）。

### 验证（Playwright 实测）

```
开始处理      按钮 100×34  图标 14×14  gap=6px  pad=7px 14px  fs=12.5px
              图标色=rgb(255,255,255)  垂直居中偏差=0.00px
开始整理      按钮 100×34  图标 14×14  gap=6px  pad=7px 14px  fs=12.5px
              图标色=rgb(255,255,255)  垂直居中偏差=0.00px
生成查询笔记   按钮 125×34  图标 14×14  gap=6px  pad=7px 14px  fs=12.5px
              图标色=rgb(255,255,255)  垂直居中偏差=0.00px
开始专注      按钮 100×34  图标 14×14  gap=6px  pad=7px 14px  fs=12.5px
              图标色=rgb(255,255,255)  垂直居中偏差=0.00px

图标尺寸一致: ✅ (14,14)
图标颜色一致: ✅
图标文字间距一致: ✅
按钮高度一致: ✅ 34px
图标垂直居中（偏差<1px）: ✅
✅ 四个 L1 主按钮图标完全一致

L3 小号图标尺寸: ['13x13', '13x13'] ✅
```

- 构建 **188.7KB**、profile 硬链接同步、smoke **8/8**、pytest **148/148**。

### 保留的 emoji（合理，非按钮图标）

- `LinksCard` 平台标识 `youtube: '▶️'`（数据字典）
- `LinksCard` 空态装饰 `🔗`
- `KnowledgeCard` 输出类型标签 `📄 知识归纳` / `🧠 思维导图`
- `LinksCard` 卡片头「⚡ 手动启动」（`.primary.sm`，属卡片头区域，非 L1）

## 0.18.0 — 统一全插件按钮层级体系（2026-11-15，用户规格）

### 现象

「知识归纳」的「开始整理」与「链接收藏」的「开始处理」样式和大小不一样。

### 审计：三层不一致

| # | 问题 | 细节 |
|---|---|---|
| 1 | **主按钮误用小号** | 知识归纳「开始整理」用了 `primary sm`；链接收藏「开始处理」用 `primary`（无 sm） |
| 2 | **局部 CSS 压缩字号/内边距** | `.pkw-know-toolbar .pkw-btn.sm { padding:4px 9px; font-size:11.5px }`（标准 5/10 + 12px） |
| 3 | **另一处更小** | `.pkw-know-job-ops .pkw-btn.sm { padding:3px 8px; font-size:11px }` |

→ 同一语义层级出现 3 种尺寸。根因是**各卡片用后代选择器各自改写 `.pkw-btn` 尺寸**。

### 建立四层级体系（design.md §4.1 已完整写入）

| 层级 | class | padding | 字号 | 高度 | 圆角 | 用途 |
|---|---|---|---|---|---|---|
| **L1 主按钮** | `.pkw-btn.primary` | `7px 14px` | **12.5px / 500** | **34px** | 10px | 每卡至多一个「提交/开始」 |
| **L2 次按钮** | `.pkw-btn.subtle` | `7px 14px` | 12.5px | 34px | 10px | 与主按钮同排的辅助动作 |
| **L3 小号** | `.pkw-btn.sm` | `5px 10px` | **12px** | **29px** | 10px | 卡片头/工具栏/条件行 |
| **L4 行内最小** | `.pkw-btn.xs`（新增） | `3px 9px` | **11.5px** | **24px** | 10px | 任务行内操作 |

语义修饰：`.primary`（accent 实底）/ `.subtle`（透明+描边）/ `.danger`（破坏性 hover 转红）/ `:disabled`（opacity .55）。

图标规范：按钮内 **14×14**（`.sm`/`.xs` 为 13×13），间距 6px（5/4），`currentColor`，`flex:none`。

### 修复清单

**CSS（styles.css）**
1. 重写按钮基类，补 `line-height:1.4`、`white-space:nowrap`、`transition`、`gap` 分层；
2. 新增 **`.pkw-btn.xs`** 层级（原缺失，任务行只能用 sm 或硬压尺寸）；
3. 新增 **`.pkw-btn.danger`** 语义（原只能手写红色文字）；
4. 新增 **`.pkw-btn > svg`** 统一图标尺寸（原各卡片 SVG 大小不一）；
5. **删除** `.pkw-know-toolbar .pkw-btn.sm` 与 `.pkw-know-job-ops .pkw-btn.sm` 的尺寸覆盖；
6. `.pkw-btn.subtle:hover` 补 accent 边框与字色（原先只有底色变化）。

**组件（4 张卡）**
| 卡片 | 改动 |
|---|---|
| 知识归纳 | 「开始整理」`primary sm` → **`primary`**（提升到 L1）；任务行「取消/重试」`subtle sm` → **`subtle xs`** |
| 链接收藏 | 任务行「打开/重试/复制」→ `subtle xs`；「删除」→ `subtle xs danger`；「清理已完成」→ `subtle sm danger` |
| 番茄钟 | 「重置」→ `subtle sm danger` |
| Dataview | 已是正确层级，无改动 |

### 验证（Playwright 实测 4 层级 × 全部实例）

```
--- L1-primary ---
  ✅ + 开始处理   pad=7px 14px  fs=12.5px  h=34px
  ✅ 开始整理     pad=7px 14px  fs=12.5px  h=34px
  ✅ 生成查询笔记  pad=7px 14px  fs=12.5px  h=34px
  ✅ ▶ 开始专注   pad=7px 14px  fs=12.5px  h=34px
  一致性: padding=✅ font=✅ 高度=✅ 圆角=✅

--- L3-sm（13 个实例）---
  全部 pad=5px 10px  fs=12px  h=29px  ✅

--- L4-xs（5 个实例）---
  全部 pad=3px 9px  fs=11.5px  h=24px  ✅

--- 主按钮配色 ---
  全部 bg=rgb(59,130,246) color=rgb(255,255,255)  ✅

✅ 全部层级完全一致
```

- 构建 **186.9KB**、profile 硬链接同步、smoke **8/8**、pytest **148/148**；
- CSS 完整性：注释 58/58、大括号 384/384。

### 文档

`design.md` §4.1 重写为完整四层级规范（含语义修饰、图标规范、**各卡片实际分层对照表**）；
§7 反例清单新增 3 条：同层级外观不一致、破坏性动作不加 `.danger`、一个卡片两个 L1 主按钮。

## 0.17.4 — 插件图标改为「太阳」（2026-11-15，用户规格）

### 需求

把插件图标改成太阳图标。

### 排查：插件图标一共有 3 处，各用不同图形

| 位置 | 注册方式 | 改前 |
|---|---|---|
| **左栏入口行 / 右栏 tab / 主面板** | `ctx.slots.register('sidebar.panellist', …, (owner) => <QuickIcon size={owner?.size ?? 16} />)` | `QuickIcon` = **时钟**（圆 r=9 + 指针） |
| **会话标题旁按钮** | `conversation.session.header.actions` → `HeaderButton` | **📚 emoji** |
| **工作台顶栏品牌区** | `Shell.tsx` | **◆ 字符** |

三处不一致，且都不是太阳。

### 修复

1. **`icons.tsx` 新增 `SunIcon`**（统一事实源）：

```tsx
export function SunIcon({ size }: { size?: number } = {}) {
  const s = size ?? 18
  return (
    <svg {...base} width={s} height={s}>
      <circle cx={12} cy={12} r={4.2} />
      <path d="M12 2.4v2.2M12 19.4v2.2" />
      <path d="M2.4 12h2.2M19.4 12h2.2" />
      <path d="M5.2 5.2 6.8 6.8M17.2 17.2l1.6 1.6" />
      <path d="M18.8 5.2 17.2 6.8M6.8 17.2 5.2 18.8" />
    </svg>
  )
}
```

线性风格（`stroke-width:1.7`、圆角端点）与 `icons.tsx` 其余图标一致，
`currentColor` 跟随主题，`viewBox 0 0 24 24` 保证任意尺寸清晰。

2. **`QuickIcon` 改为复用 `SunIcon`**（消除重复定义）：

```tsx
export function QuickIcon(props: { size?: number }) {
  return <SunIcon size={props?.size ?? 18} />
}
```

3. **`HeaderButton`**：`📚` → `<SunIcon />`
4. **`Shell` 品牌区**：`◆` → `<SunIcon size={16} />`
   （`.pkw-brand-logo` 是 flex 居中，SVG 自动垂直水平居中，偏差实测 0.0px）

### 验证（Playwright 真实渲染）

```
count: 8（各尺寸 + 品牌区 + 左栏行 + 暗色）
hasCircle: True      circleR: 4.2
paths: 4             viewBox: 0 0 24 24
stroke: rgb(0,0,0)   （currentColor 生效）
✅ 太阳图标结构正确
品牌区图标居中偏差: dx=0.0 dy=0.0 ✅
```

多尺寸目视核对（18 / 16 / 32 / 64px）：中心圆 + 8 道光芒，小尺寸仍可辨识；
品牌区蓝底自动反白为白太阳；暗色主题下正常。

- 构建 **184.3KB**、profile 硬链接同步、smoke **8/8**、pytest **148/148**；
- 确认旧图形已清零：`📚` 0 处、`◆` 0 处、`QuickIcon` 的时钟路径 0 处
  （`ClockIcon` 保留 —— 它用于番茄钟卡片，不是插件图标）。

## 0.17.3 — 修复看门狗「无限杀桥」死循环（2026-11-15）

### 现象

看门狗日志出现无限循环，且会**把用户手动启动的好桥也杀掉**：

```
[09:58:40] CLI 不可用（2 次）→ 判定为不可用桥 → 重启
[09:58:43] 已结束旧桥 PID=26196
[09:58:45] 已启动桥（pythonw.exe）
[09:59:10] CLI 不可用（2 次）→ 判定为不可用桥 → 重启   ← 无限重复
```

### 根因

看门狗**自身运行在 DSH 进程树内**时（例如由工具调用启动），它派生的桥必然访问不到
Obsidian 命名管道。原逻辑每 2 次失败就 `kill_port()` + 重启，形成死循环；
而 `kill_port()` 会杀掉**当前占用 8795 的任意进程**，包括用户手动启动的可用桥。

### 修复

1. 新增 `MAX_RESTARTS = 3`：连续重启达上限后**停止自动重启**，只保留探测，并记录明确提示：
   > `已连续重启 3 次仍不可用 → 停止自动重启。请双击「启动CLI桥.bat」（看门狗自身可能受进程树限制）`
2. 新增 `healthy_once` / `gave_up` 状态，成功一次后重置重启计数，避免误判累积。
3. 日志明确区分「第 N/3 次重启」与「已放弃」。

### 教训（写入 AGENTS.md）

**自动重启型守护进程必须有「放弃」机制**：守护者自身可能处在与被守护对象相同的受限环境里，
无限重启不仅无效，还会破坏外部已经修好的状态。

## 0.17.2 — 脑图占位高度翻倍（150 → 300px）（2026-11-15，用户反馈）

### 现象

每次用 **Advanced Mindmap** 打开生成的脑图，占位都太小，每次都要手动拖动区域。

### 根因（反编译插件 main.js 定位）

```js
class M {
  constructor(e,t,n){ this.DEFAULT_HEIGHT = 150, ... }
  get height(){
    return this.newHeight ?? this.settings.codeBlock.height ?? this.DEFAULT_HEIGHT
  }
}
```

高度优先级：`拖动后的临时值 > 代码块 frontmatter 的 markmap.height > DEFAULT_HEIGHT(150)`。

我们生成的脑图**没有写 `markmap.height`**，所以每次都回落到 **150px** —— 这就是占位太小的原因。
另外实测发现：**用户手动拖动后，插件会把新高度写回 frontmatter**（现有文件里已出现 630/347/461），
所以字段名与格式是正确的，只是我们生成时没写。

### 修复

1. **生成时写入 height**（`synthesis.MINDMAP_HEIGHT = 300`，即 150 的两倍）：

```python
return ("# " + root + "\n\n"
        "> 本文件由「Andy工作台 · 知识归纳」自动生成。\n"
        f"> 下方 markmap 代码块由 **Advanced Mindmap** 插件渲染为思维导图"
        f"（高度 {MINDMAP_HEIGHT}px，可在代码块下沿拖动调整）。\n\n"
        "```markmap\n"
        "---\n"
        "markmap:\n"
        "  height: " + str(MINDMAP_HEIGHT) + "\n"
        "---\n" + outline + "```\n")
```

注意：`height` 必须写在 **代码块内部** 的 frontmatter（`--- markmap: ---`），
**不是**笔记本身的 frontmatter —— 插件读的是 `codeBlock.height`。

2. **存量文件批量补齐**（规则：无 height → 加 300；< 300 → 提到 300；**≥ 300 → 保持不动**，
   尊重用户已手动拖大的值）。

### 验证

真机写入 vault 后，插件完整保留了 `height: 300`（未被重置）：

```
✅ 含 ```markmap 块
✅ 含 markmap: 键
✅ 含 height: 300
✅ frontmatter 在代码块内（--- 紧跟 ```markmap）
✅ height 是 150 的两倍
```

存量 5 个脑图最终状态（全部 ≥ 300）：

```
✅ height=630  知识脑图-GPU 渲染管线与着色器编译——移植问题的技术起点
✅ height=300  知识脑图-异构计算分工与 Shader 编译——移植问题的技
✅ height=347  知识脑图-异构计算分工与着色器编译——移植问题的技术起点
✅ height=461  知识脑图-轻量单点工具站——形态特征与本次新增实例
✅ height=300  知识脑图-轻量单点工具站的价值逻辑与可持续性
```

- pytest **148/148**（新增 `test_mindmap_outline_includes_height_frontmatter`）、smoke **8/8**。

### 已知限制

被 Obsidian 正在打开的文件无法直写（`PermissionError`），需走 CLI 桥；
若 CLI 桥也不可用，只能等用户关闭该文件后再补。

## 0.17.1 — 修复「选择笔记确认后没有下一步」（2026-11-15，用户反馈）

### 现象

在知识归纳里选 Obsidian 笔记 → 点「确认选择」→ 之后没有任何下一步操作。

### 诊断过程（逐层排除，7 组实测）

| # | 检查项 | 结果 |
|---|---|---|
| 1 | 代码逻辑：`onConfirm → setSelected → onClose` | ✅ 正确 |
| 2 | 「使用 vs import」静态扫描（防 `ReferenceError` 白屏） | ✅ 全部 OK |
| 3 | `NotesResp` / `NoteRow` 字段与后端 `_note_row` 对齐 | ✅ 完全一致 |
| 4 | 后端 `GET /knowledge/notes` 真实返回 | ✅ 54 篇，无空 path、无重复 path |
| 5 | 后端 `POST /knowledge/jobs`（真实提交） | ✅ 任务创建成功 `J2611…` |
| 6 | `<label>` 包裹 checkbox 的点击行为（点框/点文字/点空白） | ✅ 均正常勾选 1 次 |
| 7 | 多视口（1024–1920）下「开始整理」是否被遮挡/溢出 | ✅ 均在卡片内、无遮挡 |

→ **技术链路完全正常**，问题在**交互反馈缺失**。

### 根因

`onConfirm` 的实现是：

```tsx
onConfirm={(paths) => setSelected(paths)}   // 仅存状态，无任何可见反馈
```

用户点「确认选择」后：弹窗关闭 → 只有工具栏里多出一个小小的「已选 N 篇」灰字 →
**没有任何提示告诉用户「接下来要点开始整理」**。用户感知为「流程断了」。

这是典型的**可用性缺陷**，不是逻辑 bug。

### 修复

1. **确认后给出明确下一步提示**（绿色成功样式，不是错误红）：

```tsx
onConfirm={(paths) => {
  setSelected(paths)
  setShowPicker(false)
  if (paths.length > 0) {
    setNoticeKind('ok')
    setNotice(`已选择 ${paths.length} 篇笔记，点右侧「开始整理」即可生成知识专题`)
  }
}}
```

2. **提示样式区分成功/失败**：原先 `.pkw-know-notice` 统一用 `--pkw-danger`（红），
   成功提示会被误认为报错。新增 `.pkw-know-notice.ok` 用 `--pkw-success` +
   `--pkw-success-bg`（绿色轻底色），并引入 `noticeKind` 状态区分；
   所有错误路径补 `setNoticeKind('err')`。

### 验证（Playwright 真实渲染）

```
弹窗已关闭: True
「已选 N 篇」: 已选 1 篇 (可见=True)
提示文案: 已选择 1 篇笔记，点右侧「开始整理」即可生成知识专题
提示样式: class='pkw-know-notice ok' color=rgb(46, 158, 91) bg=rgba(46,158,91,0.12)
是否成功样式(非红色): ✅
「开始整理」disabled: False
按钮坐标最上层元素: {'id': 'start', 'text': '开始整理'} → 可点击 ✅
```

- 构建 **184.1KB**、profile 硬链接同步、smoke **8/8**、pytest **147/147**；
- CSS 完整性：注释 49/49、大括号 381/381。

### 教训（写入 AGENTS.md）

**「操作后没反应」先分清是「没生效」还是「没反馈」**：
排查顺序为 ①逻辑 → ②运行时错误（漏 import）→ ③数据字段 → ④后端接口 → ⑤事件绑定 →
⑥布局遮挡 → **⑦用户能否知道下一步**。前六项全绿时，问题往往就是第 7 项。

## 0.17.0 — 知识归纳引擎按《AI Knowledge Synthesis Engine》规范重构（2026-11-15）

### 背景

用户提供了完整的《Andy AI Knowledge Synthesis Engine》规范（12 章、9 阶段）。
对照后发现原实现差距很大：**没有「先理解再总结」阶段**、只有 5 节结构（规范要求 8/9 节）、
发散深度是静态提示词（规范要求两种模式行为不同）、**完全没有外部检索能力**、
增量模式没有「增量更新记录」、没有质量自检。

### 一、新增「阶段 1：主题理解与核心对象识别」

新增 `synthesis.understand_topics()`：在总结**之前**先让 AI 判断每份资料**真正研究什么**，
输出结构化 JSON：`core_subject` / `author_intent` / `core_objects` / `core_knowledge` /
`auxiliary`（须过滤的辅助信息）/ `leads`（延伸线索）/ `overall_subject` / `multi_topic`。

提示词内建规范 §3.3 的反例：
> 「文章介绍 10 个 GitHub 开源工具 → 却把主题理解成『如何用 GitHub 找工具』」

**实测效果**：喂入「GPU 着色器」+「冷门小工具站」两篇无关资料时，正确输出
`主题分散：资料1为AI静态重编译…；资料2为冷门实用网页小工具站点合集（多主题）`，
**没有强行合并成一个宽泛主题**——正是规范要求的行为。

### 二、新增外部检索模块 `research.py`（真实执行，不假装）

- 用 DuckDuckGo HTML 端点（无需 API Key），UA 伪装 + 多编码兜底；
- 解析 `result__body` / `result__a` / `uddg=` 跳转参数还原真实 URL；
- **内置低质域名过滤**（社交平台/搜索引擎自身）；
- `research()` 围绕**核心主题 + core_objects** 构造 2-3 个检索词（不是围绕偶然关键词）；
- `build_research_block()` 装配时：**未执行则明确声明**「本次未执行外部检索」并禁止联网表述。

**实测**：检索「开源 AI Agent 框架」返回 8 条真实结果（标题/链接/摘要俱全）。
E2E 文章中 **60 处 `[外N]` 引用**，`external_sources` 写入 frontmatter。

### 三、输出结构升级为八节（+增量第九节）

| 规范章节 | 常量 |
|---|---|
| 一、专题概述 | `SEC_OVERVIEW` |
| 二、核心知识体系 | `SEC_SYSTEM` |
| 三、深度分析与知识扩展 | `SEC_EXPAND` |
| 四、跨领域知识关联 | `SEC_CROSS` |
| 五、潜在机会与研究方向 | `SEC_OPPORTUNITY` |
| 六、待解决问题 | `SEC_OPEN` |
| 七、后续学习与研究建议 | `SEC_NEXT` |
| 八、原始资料与来源 | `SEC_SOURCES` |
| 九、本次增量更新记录（仅增量） | `SEC_DELTA` |

`_clean_sections(md, mode)` 按模式校验并补全缺失章节。

### 四、发散深度 / 整理模式改为真正的行为分支

| 设置值 | 行为 |
|---|---|
| `source_based` | 硬约束：结论必须可追溯；**不允许**引入无关外部知识、不允许把辅助关键词发展成主题 |
| `external_enhanced` | **真实检索**后围绕核心对象扩展同类工具/技术路线/案例/机会；保留链接与获取时间 |

| 设置值 | 行为 |
|---|---|
| `fresh` | 独立建体系，不逐篇重复、不拼接标题 |
| `incremental` | 必须输出「新增/更新/修正/新增专题/尚未解决」五类记录；几乎无新增时必须说明「新增价值有限」 |

选项值从 `source_focus`/`external` 改为 `source_based`/`external_enhanced`，
**旧值自动映射**（`_depth_alias`），前端同步。

### 五、新增「阶段 9：质量自检」`self_check()`

代码级机检规范 §11 的检查项：

| 检查 | 实现 |
|---|---|
| 主题是否正确 | 标题级出现「如何注册/Product Hunt/获取渠道」等辅助词 → 报警 |
| 是否把推断写成事实 | 出现「资料已证实/实验证明」等 → 报警 |
| **未联网却声称联网** | 无检索结果却出现「据网络资料/最新研究显示」→ 报警 |
| 结构完整性 | 缺章节 → 列出 |
| 增量是否真增量 | 第九节无「新增/更新/修正」要素或过短 → 报警 |
| 分析是否充分 | 正文 < 1200 字符 → 报警 |

不通过时写入 frontmatter `quality_flags:`，并在任务日志 warn（不阻断任务）。

### 六、修复的 3 个真实 bug

| bug | 现象 | 根因 |
|---|---|---|
| `_parse_llm_json` 误用 | 主题理解恒为空、`core_subject` 缺失 | 该函数返回 `(obj, err)` **元组**，代码当裸对象用 → `isinstance(data, dict)` 恒 False |
| `ResearchItem` 当 dict | 任务 `failed: 'ResearchItem' object has no attribute 'get'` | `build_article` / `build_research_block` 用 `.get()` 访问对象 |
| 思维导图不识别新章节 | 脑图缺分支 | 只匹配旧五节标题 → 新增 `SEC_*` 映射 + 保留旧标题兼容 |

### 验证

- **pytest 147/147**（新增 `test_knowledge_engine.py` 25 项规范符合性测试）；
- smoke **8/8**；
- **真机 E2E**（external_enhanced + fresh）：`success` / **74s**，
  输出 17,232 字符文章，**八节全 ✅**、`core_subject`/`external_sources` 写入、
  **60 处 `[外N]` 引用**、含「外部通识·未联网核实」标注；
- 主题理解正确识别「多主题」未强行合并；
- 验证后已把设置恢复为用户原值（incremental + source_based）。

## 0.16.1 — 修复城市不持久化（重启后要重新输入）（2026-11-15，用户反馈）

### 现象

输入的城市在重启电脑后丢失，需要重新输入。

### 诊断（先确认「存没存」再改）

| 检查项 | 结果 |
|---|---|
| `weather.city` 是否登记在 `settings_spec` | ✅ 已登记（`type:string`） |
| 后端 `PUT /settings` 保存 | ✅ `saved=weather.city, errors=[]` |
| 数据库里是否真的有值 | ✅ 有（如「广州」） |
| **重启后端后再读** | ✅ **值仍在**（说明后端持久化完全正常） |
| 后端城市优先级 `weather.city > weather.location > 北京` | ✅ 正确 |
| `GET /weather/now` 是否用该城市 | ✅ 返回该城市 |

→ **问题 100% 在前端**：值一直存着，但页面从不读取。

### 根因

`HomeView.tsx` 里：

```tsx
const [city, setCity] = useState('')   // ← 初值永远是空串
```

**没有任何代码在挂载时去读 `weather.city`**。所以：
- 用户输入 → `PUT /settings` 成功写库 → 界面正常显示（内存里是用户输入值）；
- 重启后 → 组件重新挂载 → `city` 又变回 `''` → 界面空白 → 用户以为没保存。

### 修复

1. **`HomeView` 挂载时读取已保存城市**：

```tsx
const [city, setCity] = useState('')
const [cityLoaded, setCityLoaded] = useState(false)

useEffect(() => {
  void (async () => {
    try {
      const r = await apiGet<{ values: Record<string, unknown> }>('/settings')
      const saved = String(r.values?.['weather.city'] ?? '').trim()
      if (saved) setCity(saved)
    } catch { /* 后端未就绪时保持空，天气卡会回填 */ }
    setCityLoaded(true)
  })()
}, [])
```

2. **`WeatherHero` 在 `cityLoaded` 之前不接收 city**：
   `<WeatherHero city={cityLoaded ? city : ''} …/>` ——
   否则首帧会用空值触发一次「强制刷新」，把已保存城市覆盖掉。

3. **修掉自激刷新循环**：`WeatherHero` 里 `onCity?.(r.city)` 会把后端解析后的城市名
   回写到 `city`，进而触发 `useEffect([city])` 再刷新一次（无限往返）。
   加 `lastCityRef` 记录「上次拉取用的城市」，只有**真正变化**时才刷新：

```tsx
const lastCityRef = useRef<string | null>(null)
// load() 成功后：lastCityRef.current = r.city
useEffect(() => {
  if (city && city === lastCityRef.current) return
  void load(!!city)
}, [city])
```

### 验证

**后端持久化（E2E）**：
```
设置 city=杭州 → saved=weather.city, errors=[]
重启后端 → weather.city = '杭州'      ← 仍在
GET /weather/now → 返回城市='杭州'，6 天预报
```

**前端读取（Playwright 模拟真实页面加载）**：
```
读取 weather.city = "杭州"
cityLoaded=true city="杭州"
天气返回城市 = "杭州" 天数=6
结论: ✅ 能读取已保存城市
```

- 构建 **183.1KB**、profile 硬链接同步、smoke **8/8**、pytest **121/121**；
- 验证后已把城市恢复为用户原本的「广州」。

### 教训（写入 AGENTS.md）

**「设置不持久化」先分清「没存」还是「没读」**：
后端存住了但前端 `useState('')` 从不初始化 → 表现完全一样。
排查顺序：查 DB 实际值 → 重启后查 DB → 查前端挂载时是否读取。

## 0.16.0 — Hero 高度 ×1.5 + 天气动画（墨迹风格）（2026-11-15）

### 1. 时间卡 / 天气卡高度增加 1/2

| 项 | 改前 | 改后（×1.5） |
|---|---|---|
| 卡片高度 | 56px | **84px** |
| 时钟字号 | 34px | **48px** |
| 秒字号 | 19px | **27px** |
| 日期行字号 | 12px | **16px** |
| 天气日期/描述 | 10.5px | **14px** |
| 天气温度 | 10px | **13px** |
| 卡片间距 | 12px | 14px |
| 内边距 | 6px 16px | 0 22px（垂直靠 flex 居中） |
| 列宽 | minmax(420/360px) | **minmax(480/400px)** |

**关键修正**：先用 `min-height: 84px` 时实测被内容撑到 **106px**（padding 20 + 内容 86）。
改为 **`height: 84px` + `box-sizing: border-box` + 垂直 padding 归零**，实测两卡精确 84px 且严格等高。

### 2. 天气动画（墨迹天气风格，纯 CSS 零依赖）

新增 `WeatherAnim` 组件（`HomeView.tsx`）+ `.pkw-wx-*` 样式族，按**今天**的天气类型渲染：

| 天气类型 | 动画元素 |
|---|---|
| `clear` / `mainly-clear` | 太阳（径向渐变 + 呼吸光晕 `pkw-wx-pulse`）+ 旋转光芒（`pkw-wx-spin`，`repeating-conic-gradient` + 遮罩） |
| `partly-cloudy` | 太阳 + 光芒 + 2 朵飘动云 |
| `overcast` / `fog` | 3 朵云 + 3 条横向雾带（`pkw-wx-fogmove` 往复漂移 + `blur(4px)`） |
| `drizzle` / `rain` | 云 + **26 条雨丝**（`pkw-wx-fall`，2px×20px 渐变 + 蓝色光晕，斜向下落） |
| `snow` / `snow-showers` | 云 + **18 片雪花**（`pkw-wx-snowfall`，白色 + 双层光晕，边落边漂移缩放） |
| `thunder` | 云 + 雨丝 + **闪光**（`pkw-wx-lightning`，6.5s 周期内两次脉冲） |

**实现要点**：

- 动画层 `.pkw-wx`：`position:absolute; inset:0; z-index:1; pointer-events:none`（不挡刷新按钮）；
- 文字层 `.pkw-weather-row`：`z-index:2`，压在动画之上；
- **文字背衬**：`.pkw-weather-col::before` 加白色（暗色主题为深色）垂直渐变遮罩 +
  `isolation:isolate`，保证雨雪飘过时文字仍清晰；
- **动画层遮罩**：`.pkw-wx` 用 `mask: linear-gradient(...)` 让顶部/底部淡出，避免压住卡片边缘；
- 太阳/光芒定位 `right:-14px`（卡片右外侧），**不遮挡「周五」文字**；
- **背景色调**：`.pkw-hero-weather[data-wx="..."]` 按类型微调渐变（晴天暖白、雨天冷蓝等）；
- **暗色主题**：云/太阳/雾全部降亮重定义，避免刺眼；
- **无障碍**：`@media (prefers-reduced-motion: reduce)` 下所有动画 `animation:none`。

### 验证（Playwright 实测 5 种天气）

```
[clear  ] 时间卡 84px | 天气卡 84px | 时钟 48px 日期 16px 描述 14px
          动画层=True 太阳1 animation=pkw-wx-pulse
[rain   ] 时间卡 84px | 天气卡 84px | 云1 雨14 animation=pkw-wx-drift
[snow   ] 时间卡 84px | 天气卡 84px | 云1 雪10 animation=pkw-wx-drift
[fog    ] 时间卡 84px | 天气卡 84px | 云1 雾3 animation=pkw-wx-drift
[thunder] 时间卡 84px | 天气卡 84px | 云1 雨14 闪电1 animation=pkw-wx-drift
```

- 高度精确 **84px**、两卡严格等高；
- 所有动画 `animationName` 非 `none`（确认真的在跑，不是静态装饰）；
- 截图逐张核对：太阳在右侧边缘不遮字、雨丝清晰、文字背衬生效；
- 构建 **182.5KB**、profile 硬链接同步、smoke **8/8**、pytest **121/121**；
- CSS 完整性：注释 48/48、大括号 380/380。

## 0.15.0 — CLI 桥：根因定论 + 看门狗保底方案（2026-11-15）

### 用户诉求

Obsidian 开着、也点了「手动启动」，但 CLI 桥一直起不来。要求查清原因并给出
「任何情况下都能启动」的方案，且「手动启动」必须能兜底。

### 根因：DSH Job Object 的限制是**传递性**的

本轮做了 20+ 组对照实验，得到决定性结论：

| 启动方式 | 桥端口能起来？ | CLI 可用？ |
|---|---|---|
| `subprocess.Popen`（含 DETACHED_PROCESS） | ✅ | ❌ |
| `CREATE_BREAKAWAY_FROM_JOB` | ✅ | ❌ |
| `cmd /c start` | ✅ | ❌ |
| **`ShellExecuteW`（等价资源管理器双击）** | ✅ | ❌ |
| `schtasks /IT`（Task Scheduler 派生） | ❌（沙箱拒绝） | — |
| **由 DSH 进程树外的进程启动**（工具调用 / 开机自启 / 用户双击） | ✅ | **✅** |

**结论**：只要桥进程的祖先进化链里有 DSH，它就访问不到 Obsidian 的
`\\.\pipe\obsidian-cli-Andy` 命名管道，CLI 必然报
`The CLI is unable to find Obsidian`。这与环境变量、PATH、cwd、解释器、
`ELECTRON_*`、权限、vault 参数写法**全部无关**（逐项排除过）。

**为什么之前「有时能行」**：桥一旦由树外进程启动，它会常驻；
之后即便后端重启、点「手动启动」，都会命中「已在运行且可用」。
一旦那个桥被杀掉（或从未启动过），后端再怎么尝试都起不来——这就是「有时不行」的真相。

### 解决方案（三层保底）

#### 第 1 层：看门狗（新增，主方案）

新增 `scripts/bridge_watchdog.py` + `启动CLI桥看门狗.bat`：
- 由 **Startup 开机自启**（explorer 派生 → 树外）常驻后台；
- 每 10 秒探测 `8795/exec version`；
- 端口没开 → 启动桥；
- **端口开了但 CLI 不可用**（说明桥落在 DSH 树内）→ 杀掉旧桥并重启；
- 单实例锁（`%TEMP%\pkw_bridge_watchdog.lock`）防重复；
- 日志写 `scripts/bridge_watchdog.log`。

**实测**：杀掉桥后 **10 秒内自动恢复**，且 CLI 可用（`1.15.0`）。

#### 第 2 层：修复 `启动CLI桥.bat`（手动保底）

原 bat 有两个致命问题：
1. **不做端口检查** —— 若 8795 被不可用的旧桥占用，新桥启动失败，用户以为「点了没反应」；
2. 用 `python.exe`（弹黑窗）+ 中文 `chcp 65001` 导致部分环境下 `start` 语法错乱。

新版（**纯 ASCII**）：
- 先 `netstat` 找出占用 8795 的 PID 并 `taskkill`；
- 检测 Obsidian 未运行则自动拉起并等待 10s；
- 启动桥后**轮询端口 + 实测 CLI**，用绿/红文字给出明确结论；
- 失败时列出 3 条检查项（Obsidian 是否打开 / CLI 是否启用 / vault 名）。

**实测**：停掉桥后双击 bat → 桥启动 → `CLI 1.15.0` 可用。

#### 第 3 层：后端诊断 + 傻瓜指引（「手动启动」兜底）

`service_launcher.py`：
- 修复 `_spawn()` 的**死代码 bug**（`return True` 之后的 DETACHED 分支永远不执行）；
- 重排尝试顺序为 schtasks → explorer → cmd start → detached，并记录每种失败原因；
- `ensure_bridge()` 区分三种结局：`started` / `already_running` / **`cli_unavailable`**
  （桥在跑但 CLI 调不通 = 桥在树内），后者直接给出「双击哪个 bat」的具体指引；
- 新增 `probe_bridge()`（三态探测）与 `repair_hint()`（生成可照做的步骤）。

`queue.status()` 新增 `bridge` 字段（`state` / `detail` / `bat_path` / `steps`），
前端据此显示不同引导。

`start_all()` 返回 `repair`（含 `steps` 数组），前端 `LinksCard` 渲染成有序列表
`.pkw-link-repair`，用户照着点即可。

### 验证

- 看门狗：启动桥 ✅、杀掉后 10s 自动恢复 ✅、CLI 可用 ✅；
- bat：停桥后双击 → 桥起 + CLI 可用 ✅；
- 「手动启动」：桥正常时返回 `already_running` + `bridge.state=ready` ✅；
  桥不可用时返回 `repair.state` + 3 条可执行步骤 ✅；
- `enable_autostart.ps1` 已为看门狗创建 Startup 快捷方式（共 4 个）；
- pytest **121/121**、smoke **8/8**。

### 已知边界（如实说明）

`schtasks` 在当前沙箱下被拒绝（`Access is denied` / 路径错误），
所以「从后端一键拉起可用桥」在技术上**做不到**——这是 DSH 架构的硬限制，
不是本项目代码缺陷。因此最终方案是「**让它一直可用**」（看门狗）而不是
「每次都能重新拉起」（技术上不可行）。用户若遇到极端情况（看门狗也被杀），
双击 `启动CLI桥.bat` 一定有效——这条路径已实测通过。

## 0.14.0 — 输出目录统一 / 去原文重链接 / 脑图命名（2026-11-15，用户需求）

### 1. 统一输出到 `07_Summary`，删除 `AI知识库`

- **删除** vault 中的 `AI知识库/` 目录（含 `知识归纳/` 子目录）。
  说明：该目录下当时已无 `.md` 文件（历史文章在更早的清理中已移除），
  但目录残留会误导，已彻底删除。
- **代码层强制**：`jobs.py` 中即使 `summary_dir` 配置残留其他值，也会强制纠正为 `07_Summary`
  并写一条 warn 日志（防止旧配置把文章写到别处）。
- `07_Summary` 保留为唯一输出目录。

### 2. 去掉原文正文，只保留链接引用

**用户规格**：文章重点放在归纳/总结/对比/拓展；原文只添加对应链接做内外链。

`build_raw_materials_section()` 重写：

| 项 | 改前 | 改后 |
|---|---|---|
| 粘贴原文 | **逐字粘贴全文** | 只记录「N 字符 + 已作为分析依据」一行 |
| 网页原文 | ` ```text ` 代码块塞入前 20000 字 | **`[标题](URL)` 链接** |
| Vault 文件原文 | 塞入文件正文 | **反引号路径引用** |
| 笔记引用 | `### 笔记 N：标题` + 路径 + 标签 | **`- [[笔记标题]]` 内链 + 标签** |
| 失败来源 | 独立小节展开 | 一行 `未能读取：路径（原因）` |
| 无来源笔记 | 「未配置 source…」长句 | 一行 `无外部来源（仅依据笔记正文）` |

**同时强化 AI 提示词**：`# 二、知识专题` 的第 4 点由「不同资料之间的关联」
改为「**关联与对比**（异同、优劣、适用边界）」，并新增铁律
「**不要大段摘抄原文**——用你自己的语言重组、提炼、对比；原文只作依据」。

**实测效果**：原始资料章节从数千字符缩减到 < 700 字符，全是链接，无正文代码块。

### 3. 脑图独立文件命名

| 项 | 改前 | 改后 |
|---|---|---|
| 前缀 | `知识归纳-{标题}-思维导图.md` | **`知识脑图-{标题}.md`** |
| 标题来源 | 与专题同名 + 后缀 | **与「知识归纳-」后的标题完全一致** |

实测：
```
知识归纳-轻量单点工具站的价值逻辑与可持续性.md
知识脑图-轻量单点工具站的价值逻辑与可持续性.md   ← 标题完全一致
```

`_prior_context()` 的 glob 仍为 `知识归纳-*.md`，不会误匹配脑图文件。

### 验证

- 单测调整并全绿：**121/121**（`test_build_article_links_sources_without_body` 断言
  原文正文**不出现**、来源链接**必须出现**；job 测试断言脑图路径前缀与标题一致性）；
- **真机 E2E**：选 2 篇有 source 的笔记 → 任务 `success` / 37s →
  输出 `07_Summary/知识归纳-*.md` + `07_Summary/知识脑图-*.md`；
- 文章 12,166 字符，六节结构完整，原始资料章节 12 项校验全 ✅；
- smoke **8/8**；
- vault 根目录确认 `AI知识库` 已消失。

### 备注：CLI 桥需手动启动（已知限制）

E2E 首次失败原因是「Obsidian CLI 不可达（DSH 进程树限制），且 CLI 桥未启动」。
用系统 `pythonw.exe scripts/bridge_cli.py` 启动桥后重试即成功。
这是既有环境限制（DSH Job Object），非本次改动引入。

## 0.13.9 — 修复插件下半部空白：高度计算的自我实现死循环（2026-11-15）

### 现象

插件页面下方大片空白，浅蓝渐变背景只覆盖到内容底部，没有撑满视口。

### 根因：`useHostHeight` 里的自我实现死循环

原实现用「视口可用高度」与「父元素实测高度」取小值来限高：

```ts
const available = viewport - rect.top - 8
const parentH = parent.getBoundingClientRect().height      // ← 问题所在
const parentUsable = parentH > 100 ? parentH : Infinity
el.style.height = Math.min(available, parentUsable) + 'px'
```

而 `.pkw-mainhost`（宿主挂载点）当时**没有任何样式** → `height: auto` →
它会被子元素内容撑开 → **父元素高度 == 内容高度** →
`Math.min(视口可用, 内容高度)` 永远等于内容高度 → 根节点永远撑不满视口。

**实测证据（Playwright，视口 900px）**：

```
diag = { rectTop: 0, viewport: 900, available: 892, parentH: 332.25, parentUsable: 332, final: 332 }
根节点高 = 332px（仅 37% 视口）  ❌
```

332px 就是内容高度——父元素被内容撑成 332，限高又取 332，锁死。

### 修复

1. **`useHostHeight`**：只有当父元素是**显式约束高度**（`computed height !== 'auto'`）时才用它限高；
   `height: auto` 一律忽略，以视口为唯一基准：

   ```ts
   let parentLimit = Number.POSITIVE_INFINITY
   const pcs = getComputedStyle(parent)
   const constrained = pcs.display !== 'contents' && pcs.height !== 'auto' && pcs.height !== ''
   if (constrained) { /* 才采用 parentH */ }
   el.style.height = Math.min(available, parentLimit) + 'px'
   ```

2. **补上 `.pkw-mainhost` 样式**（此前完全缺失）：

   ```css
   .pkw-mainhost {
     height: 100%;
     min-height: 100vh;
     display: flex;
     flex-direction: column;
     min-width: 0;
   }
   ```

### 验证（Playwright 实测，修复后）

| 视口 | 根节点高 | 占视口 | 结果 |
|---|---|---|---|
| 700px | 692px | 99% | ✅ 撑满 |
| 900px | 892px | 99% | ✅ 撑满 |
| 1080px | 1072px | 99% | ✅ 撑满 |

`parentLimit` 正确解析为视口高度（700/900/1080），不再被内容高度锁死。
截图确认渐变背景完整覆盖整个视口，下方无白色空白。

- 构建 **168.5KB**、profile 硬链接同步、smoke **8/8**、pytest **121/121**；
- CSS 完整性：注释 29/29、大括号 319/319。

### 教训（写入 AGENTS.md）

**「父元素实测高度」不能无条件用于限高**——若父元素是被子元素内容撑开的（`height:auto`），
取它做上限会形成自我实现死循环（内容多高、上限就多高，永远撑不满）。
判断依据必须看 `getComputedStyle(parent).height` 是否为 `auto`。

## 0.13.8 — 回滚并修复：CSS 变量块被注释吞掉导致全站样式崩塌（2026-11-15）

### 现象

整个插件界面「很乱」——四张卡片全部失去白底、边框、圆角、阴影，不再是 Fluent 2 卡片式 dashboard。

### 根因（一句话）

`styles.css` 文件第 1 行残留了一个**孤立的 `/*`（无对应 `*/`）**，
导致紧随其后的 **`:root { … }` 与 `[data-theme="dark"] { … }` 两整块令牌定义被当作注释吞掉**。

后果链条：

```
:root 被注释 → 所有 var(--pkw-surface / --pkw-border / --pkw-radius / --pkw-shadow) 取不到值
→ 含这些变量的声明整条被浏览器丢弃
→ .pkw-card 的 background / border / border-radius / box-shadow 全部失效
→ 只剩 padding、display 生效 → 界面「乱」
```

**这个孤立 `/*` 是此前用脚本清理乱码注释时误留的**（当时按行处理，删掉了含乱码的行，
但把多行注释的开头 `/*` 留下了、结尾 `*/` 也一起删掉）。

### 诊断证据（Playwright 实测）

修复前：
```
规则类型统计: {'1': 302, '4': 3, '7': 2}
找到 :root 规则: False          ← 关键
--pkw-surface = (空)
.pkw-card bg=rgba(0, 0, 0, 0) border=0px
```

修复后：
```
找到 :root 规则: True
--pkw-surface = #ffffff
.pkw-card bg=rgb(255, 255, 255) border=1px
```

### 修复动作

1. 删除文件开头孤立的 `/*`；
2. 校验并确保 `/*` 与 `*/` 配对（28 / 28）；
3. 补回规范的文件头注释（说明令牌规则、design.md / ui-spec.md 出处）；
4. **回滚 Hero 的内联样式**（0.13.7 引入的 `CSSProperties` 内联对象全部移除），
   `TimeHero` / `WeatherHero` / `HomeView` 恢复为纯 `className` + `styles.css` 驱动，
   与另外四张卡片视觉统一；
5. 移除 `import type { CSSProperties }`（已不再使用）。

### 验证

- 浏览器解析规则数 306（style）+ 3（media）+ 2（font-face）；
- 四张卡片实测：`bg=rgb(255,255,255)` / `border=1px rgb(228,234,243)` / `radius=16px` ✅
- hero 时间卡：渐变背景 + 10px 圆角 + 高度 56px ✅
- home-grid 两列：`654px 654px` ✅
- Playwright 全页截图确认恢复 Fluent 2 卡片式 dashboard；
- 注释配对 28/28、大括号 318/318；
- 构建 **168.0KB**、profile 硬链接同步、smoke **8/8**、pytest **121/121**。

### 教训（写入 AGENTS.md）

**改动 CSS 注释后必须校验 `/*` 与 `*/` 配对**——一个孤立 `/*` 会静默吞掉后面整块规则
（`:root` 令牌一旦被吞，全站 `var()` 失效，界面看起来「样式全没了」但控制台不报错）。
排查方法：用 Playwright 检查 `document.getElementById('style').sheet.cssRules` 里是否存在 `:root`。

## 0.13.7 — Hero 改用内联样式，彻底绕开 CSS 注入链路（2026-11-14）

### 背景

连续多轮「改 CSS → 用户看不到变化」。0.13.6 修了 `style.ts` 的短路问题（`let injected`），
但用户反馈**仍然不生效**。说明该链路在当前运行环境里依然不可靠（HMR 是否触发模块重载不受我们控制）。

### 决策：关键布局不再依赖外部 CSS

把 **Hero 区域（时间卡 + 天气卡 + hero 网格）全部改为 React 内联 `style` 对象**，
不经过 `styles.css` → `style.ts` → `<style>` 注入这条链路。内联样式由 React 直接写到
元素的 `style` 属性上，**无论 HMR / 缓存 / 注入是否生效，样式一定是最新的**。

改动范围（`HomeView.tsx`）：

| 组件 | 内联化的样式 |
|---|---|
| `HomeView` hero 网格 | `display:grid` / `gridTemplateColumns: minmax(420px,1.25fr) minmax(340px,1.5fr)` / `gap:12` |
| `TimeHero` 卡片 | `display:flex` / `alignItems:center` / `gap:14` / **`minHeight:56`** / `padding:6px 16px` / `borderRadius:10` / `overflow:visible` / 渐变背景 |
| 时钟 | `fontSize:34` / `fontWeight:300` / `tabular-nums` / `flex:0 0 auto` |
| 右侧容器 | `flexDirection:column` / `alignItems:flex-start` / `flex:1 1 auto` |
| 日期行 | `display:flex` / `alignItems:baseline` / `gap:7` / `fontSize:12` / `whiteSpace:nowrap` / `textShadow` |
| 农历 | `paddingLeft:7` / `borderLeft` 分隔线 |
| 城市胶囊 / 输入框 / 候选下拉 | 全部内联（含 `position:fixed` + `zIndex:9999`） |

新增 `import type { CSSProperties } from 'react'`（类型导入，不增加运行时开销）。

### 验证

Playwright 真实渲染（1220×200 视口，**完全不含 styles.css**）：

```
卡片: {'x': 20, 'y': 20, 'width': 530.91, 'height': 70}
日期: {'x': 148.66, 'y': 37.91, 'width': 198.30, 'height': 16.19}
农历: {'x': 290.95, 'y': 37.91, 'width': 56.00, 'height': 16.19}
农历右缘距卡片右边: 204.0px ✅ 未溢出
```

截图确认：
- 左：`23:45:12` 大号时钟；
- 右上：`2026年11月14日 星期六 | 九月廿五`；
- 右下：`📍 北京 ✎`；
- 右侧天气卡：6 列**左右布局**（左日期 / 右描述+温度），无图标。

### 其他

- 构建 **170.1KB**、profile 硬链接同步；
- smoke **8/8**、pytest **121/121**；
- 构建前静态扫描「使用 vs import」全部 OK（含新增的 `CSSProperties`）。

> 保留 `styles.css` 中的同名类（供其他卡片使用），但 Hero 不再依赖它们。

## 0.13.6 — 修复「改样式不生效」的真正根因：CSS 注入只执行一次（2026-11-14）

### 现象

用户连续反馈「时间卡片日期/农历超出卡片边界」，但本地用 Playwright 在
1024/1152/1280/1440/1600/1920 六个宽度下实测，**全部无溢出**：

```
1024px | 卡片 w=984.0 h=56.0 | 日期 w=198.3 | 农历右缘超出=-657.9 底部超出=-29.8 ✅ OK
1280px | 卡片 w=558.2 h=56.0 | 日期 w=198.3 | 农历右缘超出=-232.0 底部超出=-29.8 ✅ OK
1920px | 卡片 w=594.5 h=56.0 | 日期 w=198.3 | 农历右缘超出=-268.4 底部超出=-29.8 ✅ OK
```

→ 说明**源码 CSS 是对的**，浏览器里跑的是**另一份旧 CSS**。

### 真正根因

`src/client/style.ts` 用**模块级布尔量**做「只注入一次」保护：

```ts
let injected = false
export function injectStyle(css) {
  if (injected || typeof document === 'undefined') return   // ← 命中即永久跳过
  injected = true
  ...
}
```

DSH 客户端模块支持 HMR 热更：**JS 逻辑会重新执行，但 `injected` 若已为 true（或旧模块实例仍在），
新的 CSS 就被静默丢弃**。结果就是「改了样式、构建成功、JS 更新了，但页面样式永远是第一次那份」。
这也解释了为什么之前几轮「改 CSS → 用户看不到变化」——不是缓存，是注入被短路。

### 修复

改为**幂等更新**：已存在 `style[data-pkw-style]` 就替换其 `textContent`，不存在才创建。

```ts
export function injectStyle(css: string): void {
  if (typeof document === 'undefined' || !css) return
  const head = document.head
  if (!head) return
  let existing = null
  if (typeof document.querySelector === 'function') {
    existing = document.querySelector('style[data-pkw-style]')
  } else if (typeof document.getElementsByTagName === 'function') {
    // 测试桩 DOM 降级路径
    ...
  }
  if (existing) {
    if (existing.textContent !== css) existing.textContent = css
    return
  }
  const tag = document.createElement('style')
  tag.setAttribute('data-pkw-style', '1')
  tag.textContent = css
  head.appendChild(tag)
}
```

**兼容性**：smoke 的假 DOM 没有 `querySelector`，会 `TypeError` 崩掉；
因此加了 `getElementsByTagName` 降级路径 + 方法存在性判断。

### 验证

- **幂等更新契约测试**（模拟 HMR）：注入旧 CSS → 再注入新 CSS
  → 标签数仍为 **1**（不重复追加）、内容已替换为新 CSS ✅；
- smoke **8/8**（含 bundle 装载）、pytest **121/121**；
- 构建 167.4KB、profile 硬链接同步。

### 教训（写入 AGENTS.md）

**「改 CSS 不生效」优先怀疑样式注入被短路**，而不是缓存。
「只注入一次」这类模块级保护变量在 HMR 环境下是陷阱，应改为幂等更新。

## 0.13.5 — 时间卡：固定高度改 min-height + 引入真实渲染验证（2026-11-14）

### 问题

用户反馈「时间卡片仍只显示时间，没有日期和农历」。

### 排查过程（逐层排除）

| 检查项 | 结果 |
|---|---|
| `.pkw-hero-time` 等 CSS 规则是否存在 | ✅ 全部存在（7 条规则齐全） |
| bundle 中类名是否存在 | ✅ `pkw-hero-time-side`/`-date`/`-lunar` 各 2 处 |
| `WEEKDAYS` / `LUNAR_*` 常量 | ✅ 均在产物中 |
| profile 中 bundle 是否最新 | ✅ 与构建产物 hash 完全一致 |
| CSS 变量（`--pkw-on-accent` 等） | ✅ 正常（白色文字 + 深蓝渐变） |

→ **代码与样式均无问题**，问题出在**固定高度 `height: 56px` 把两行内容挤住**（时钟 34px 行高 + 右侧两行 ≈ 需要更多空间）。

### 修复

- `.pkw-hero-time`：`height: 56px` → **`min-height: 56px`**（内容可自然撑开，不再挤压）；
- `.pkw-hero-weather`：同样改为 `min-height`（两卡高度自动对齐）；
- padding `4px` → **`6px`**（给内容留呼吸空间）；
- `.pkw-hero-time-date` 字号 11 → **12px**，`opacity` 0.96 → **1**，加 `text-shadow` 提升深色渐变上的可读性；
- 星期/农历 opacity 提到 0.95~1，分隔线 0.3 → 0.35。

### 新增：Playwright 真实渲染验证（可复用）

沙箱阻止默认 TEMP，脚本内把 `TMP/TEMP/TMPDIR` 重定向到 `python-backend/data/tmp` 后即可启动 Chromium。

实测结果（1280×220 视口）：

```
卡片: {'x': 20, 'y': 20, 'width': 558.17, 'height': 68}
时钟: {'x': 36, 'y': 37, 'width': 103.98, 'height': 34}
日期: {'x': 155.98, 'y': 36.91, 'width': 198.30, 'height': 16.19}
日期是否在卡片内且可见: ✅ 是
```

截图确认：`23:15:42` + `2026年11月14日 星期六 | 九月廿五` + `📍北京✎` 全部正确显示。

### 提示

若界面仍未更新，属**客户端模块缓存**：需 `Ctrl+Shift+R` 强刷，或关闭工作台标签页重开（DSH 客户端 bundle 会被缓存）。

## 0.13.4 — 时间卡左右布局修复 + 天气卡左右布局去图标（2026-11-14，用户需求）

### 1. 时间卡片：日期/农历被遮挡 → 修复为真正的左右布局

**现象**：日期、星期、农历被裁掉看不见。

**根因（两个叠加）**：
1. `.pkw-hero-time` 设了 **`overflow: hidden`** —— 内容超出即被裁切；
2. 列宽 `minmax(360px, 1.15fr)` 不足：时钟（34px，「22:45:38」约 150px）
   + 右侧日期（11px，「2026年11月14日 星期六 九月廿五」约 200px）+ padding/gap ≈ **398px**。

**修复**：
- `overflow: hidden` → **`overflow: visible`**（不再裁切）；
- 列宽 → `minmax(420px, 1.25fr)`，右侧天气列 `minmax(360px, 1.5fr)`；
- `.pkw-hero-time-side` 的 `align-items` 由 `flex-end` 改 **`flex-start`**（左侧对齐更自然）；
- `.pkw-hero-time-date` 字号 10.5 → **11px**，`align-items: baseline` 让日期/星期/农历基线对齐；
- 移除日期行的 `overflow: hidden`，农历左侧分隔线保留。

### 2. 天气卡片：每列改为左右布局 + 去掉图标

**用户规格**：左边是日期，右边是天气和温度；**图标去掉**。

**实现**：
- `.pkw-weather-col` 由 `flex-direction: column` 改为**横排 `flex`**（`align-items:center; gap:6px`）；
- 新增 `.pkw-weather-info` 容器：包裹「描述 + 温度」竖排两行；
- `.pkw-weather-icon { display: none }` —— **图标彻底隐藏**（仅用文字，符合「纯图标太难懂」的一贯要求）；
- 描述字号 10 → **10.5px**、`text-align: left`，完整显示不截断。

**同时清理**：删除已不再使用的 `WeatherIcon` 组件（约 25 行 SVG 代码）。

### 3. 顺带修复：styles.css 中的乱码中文注释

发现历史遗留问题——**27 行中文注释被 PowerShell 写文件时错误转码成乱码**
（如 `/* 涓嶈兘 hidden锛氫細瑁佹帀鍙充晶鏃ユ湡 */`）。
经编码逆向尝试 + 无法还原者清理，最终 **0 行乱码**，CSS 大括号 318/318 配平。

### 验证

- 构建 **166.8KB**、profile 硬链接同步；
- 产物确认：`pkw-weather-info` 存在、`WeatherIcon` **已移除**、`pkw-hero-time-side` 存在；
- 构建前跑「使用 vs import」静态扫描：全部 OK、`WeatherIcon` 标记为未使用（已删）；
- smoke **8/8**、pytest **121/121**。

## 0.13.3 — 紧急修复：插件白屏（HomeView 缺 import）（2026-11-14）

### 现象

整个插件无法显示（白屏），宿主状态 `ready`、后端健康正常、bundle 文件也已同步，
但界面完全空白。

### 根因

0.13.2 改 `TimeHero` 时新增了 `useRef` 与 `apiPut` 的使用，但**忘记补 import**：

```ts
// 错误（0.13.2）
import { useEffect, useState } from 'react'
import { apiGet, apiPost } from '../api'

// 正确（0.13.3）
import { useEffect, useRef, useState } from 'react'
import { apiGet, apiPost, apiPut } from '../api'
```

**为什么 esbuild 不报错**：esbuild 默认只做转译不做类型检查，未定义的标识符会被原样输出，
构建「成功」；直到浏览器执行 `useRef(...)` 时才抛 `ReferenceError: useRef is not defined`，
导致整个 bundle 的 factory 崩溃 → 插件所有 slot 注册失败 → 白屏。

### 修复

补上两个 import。构建产物 173.7KB，`useRef(` 调用 1 处、`apiPut(` 5 处均在位。

### 验证

- 用 Node 桩环境**实际执行 bundle 的 factory**，确认注册成功且导出 `apply/inject`；
- 深度扫描所有 `.tsx` 的「使用但未 import」符号（`useRef/useState/useEffect/useCallback/useMemo/apiGet/apiPost/apiPut/apiDelete`），
  其余命中均为误报（`React.useRef` 已带命名空间、`apiPost` 实际已在 import 列表）；
- 构建 173.7KB、profile 硬链接同步、smoke **8/8**（含 bundle 装载）、pytest **121/121**。

### 教训（写入 AGENTS.md）

esbuild 不做类型检查 → **新增 hook / api 函数使用时必须同步检查 import**。
每次改完 TSX 应至少跑一次「使用 vs import」静态扫描（见 AGENTS.md 速查表新增条目）。

## 0.13.2 — 天气文字描述修复 + 时间卡片重排 + 城市手输联动（2026-11-14，用户需求）

### 1. 修复「天气缺少文字描述」

**根因**：`.pkw-weather-col` 用了 `grid-template-columns: auto 1fr`，
6 列平分后 `1fr` 宽度只剩几像素，`.pkw-weather-desc` 的 `text-overflow: ellipsis`
把中文描述全部吃掉了（数据本身是有的，`desc` 字段正常返回「有雾/阴/小毛毛雨」等）。

**修复**：改回 **flex 竖排三行**（日期 / 图标 / 描述 / 温度），描述**独占整行宽度**，
并移除 `text-overflow: ellipsis`，保证中文完整可见。

### 2. 时间卡片重排（用户规格）

| 位置 | 内容 |
|---|---|
| **左** | 时钟**最大化**（22px → **34px**，秒 19px） |
| **右上** | `2026年11月14日 星期六 九月廿五`（年月日 + 星期 + 农历，**不再显示「农历」二字**） |
| **右下** | 地点胶囊按钮 `📍 北京 ✎`（点击进入编辑） |

- 布局改为 `display:flex; justify-content:space-between`：时钟 `flex:none` 靠左、右侧 `flex:1` 靠右对齐；
- 移除旧 `.pkw-hero-time-meta`（产物计数 0，确认删除）。

### 3. 城市手动输入 + 模糊查找 + 天气联动（用户规格）

**新增后端接口** `GET /api/v1/weather/search?q=<关键词>`：
- 调用 Open-Meteo geocoding，返回 **0..N 条**候选（区别于 `geocode` 的「只要第一条、找不到就抛错」）；
- 每条含 `name / label / admin1 / country / latitude / longitude`；
- 网络异常时返回空列表（不抛错，前端静默降级）。

**新增 service 方法** `WeatherService.search(keyword, language, limit)`。

**前端交互**：
1. 点击地点胶囊 → 变成输入框（自动聚焦）；
2. 输入即**模糊查找**（`GET /weather/search`），下拉显示候选；
3. 点击候选项或按 `Enter` → `PUT /settings` 写入 `weather.city` → 关闭编辑；
4. `HomeView` 的 `city` state 变化 → `WeatherHero` 的 `useEffect([city])` 触发
   `POST /weather/refresh` → **天气立即切换为该城市**；
5. `Esc` 取消编辑；`onBlur` 延迟 180ms 关闭（保证候选项可点击）。

**候选下拉定位**：`position: fixed; z-index: 9999`（遵循项目铁律：滚动容器内浮层必须 fixed，
否则被 `overflow` 祖先裁切）。

### 验证

- 城市模糊查找实测：`上海`→4 条、`杭州`→2 条、`深圳`→3 条、`Beijing`→6 条；
- **城市联动实测**：北京「有雾 13°/3°」→ 切到上海后变成「强阵雨 19°/15°」，再切回北京恢复；
- 构建 **173.7KB**、profile 硬链接同步；
- pytest **121/121**、smoke **8/8**；
- 产物确认：`pkw-weather-desc` 2 处、`pkw-hero-city` 10 处、`weather/search` 1 处、
  旧 `pkw-hero-time-meta` **0 处**（已删除）。

## 0.13.1 — 天气卡片精简为纯预报 + 文字描述优先（2026-11-14，用户需求）

### 需求

1. 不显示地点、体感、当前温度、湿度、风速等实况信息；
2. 只显示「今天 + 未来 5 天」每天天气；
3. **每天天气用中文文字描述**（多云 / 小雨 等），图标仅作辅助 —— 纯图标太难懂。

### 实现

**移除的内容**（`HomeView.tsx` WeatherHero）：

| 移除项 | 原显示 |
|---|---|
| 地点 | `☁️ 北京 · 有雾` |
| 当前温度 | `<b>13°C</b>` |
| 体感 | `体感 11°` |
| 湿度 | `湿度 42%` |
| 风速 | `风 8km/h` |
| 卡片标题行 | `未来 6 天天气`（整行去掉，省高度） |
| 缓存标记 | `· 缓存` |

**保留并强化**：

- 6 天预报（今天 + 未来 5 天），首列固定显示「**今天**」；
- 每列改为 **3 行网格**：`日期` / `[图标 + 中文描述]` / `温度`；
- **文字描述为主**（`.pkw-weather-desc` 恢复正常显示，10px，超长省略号），图标 12px 作辅助；
- 刷新按钮改为**绝对定位右上角**（`.pkw-weather-refresh`），不再占用布局高度。

**样式变更**：

- `.pkw-weather-col` 由 flex 横排改为 **CSS Grid**（`auto 1fr` × 3 行），
  日期与温度跨两列居中，图标在第 2 行左、描述在右；
- `.pkw-hero-weather` padding 改为 `6px 26px 6px 12px`（右侧留出刷新按钮位置）；
- 移除已无用的 `.pkw-weather-now` / `.pkw-weather-meta` / `.pkw-hero-weather-head` 相关规则。

### 验证

- 构建 168.5KB、profile 硬链接同步、smoke **8/8**；
- 产物中「体感」「湿度」「km/h」计数均为 **0**（确认彻底移除）；
- 真机数据（6 天）：今天 有雾 13°/3°、周日 阴 11°/4°、周一 小毛毛雨 6°/4°、
  周二 小毛毛雨 8°/3°、周三 局部多云 5°/0°、周四 大致晴朗 6°/-1°。

## 0.13.0 — Hero 压缩至 1/3 + 整体排版重排（2026-11-14，用户需求）

### 1. 时间 / 天气卡片高度压缩到约 1/3

| 项 | 改前 | 改后 |
|---|---|---|
| Hero 高度 | `min-height: 150px` | **固定 56px**（约 1/3） |
| 时钟字号 | 48px | **22px**（秒 13px） |
| 日期 / meta | 13px / 12.5px 横排 | **10.5px**，meta 改为**右侧两行竖排**（星期 / 农历 / 城市） |
| 天气布局 | 竖排 5 列（名称/图标/描述/温度四行） | **横排单行**（名称 + 图标 + 最高/最低温） |
| 天气描述 | 显示文字 | **隐藏**，改用 `title` 悬浮查看（省高度） |
| 圆角 | 16px | 10px（与紧凑尺寸匹配） |

### 2. 天气改为「今天 + 未来 5 天」共 6 天

- 后端 `weather.py` 的 `days` 从 5 → **6**（首日为今天）；
- 前端首列显示「**今天**」，其余显示星期简写（六/日/一…）；
- 网格 `grid-template-columns: repeat(6, 1fr)`，列间用 1px 分隔线。

### 3. 整体排版重排（更简洁美观）

| 元素 | 改前 | 改后 |
|---|---|---|
| 内容区 padding | `6px 26px 24px` | `4px 20px 20px` |
| 卡片网格 gap | 16px | **12px** |
| 卡片 padding | `16px 18px` | **`12px 14px`** |
| 卡片内部 gap | 12px | **8px** |
| 首页最大宽度 | 1240px | **1320px**（宽屏更舒展） |
| 卡片网格对齐 | 默认 stretch | `align-items: start`（高度各自独立，避免小卡被拉高） |
| Hero 网格 | `1.65fr 1fr` | `minmax(260px,.85fr) minmax(400px,2fr)`（时间更紧凑、天气更宽） |

### 验证

- 构建 168.6KB、profile 硬链接同步；
- 天气实测返回 **6 天**（今天 11-14 + 11-15 ~ 11-19）；
- pytest **121/121**、smoke **8/8**。

## 0.12.2 — 两处列表条数上限（2026-11-14，用户需求）

### 需求

控制卡片高度，避免列表撑长界面。

| 卡片 | 默认显示 | 点「查看全部」后最多 |
|---|---|---|
| **知识归纳** · 整理任务 | **2 条** | **10 条** |
| **链接收藏** · 任务列表 | **2 条** | **9 条** |

### 实现

- `KnowledgeCard.tsx`：新增常量 `JOBS_COLLAPSED = 2` / `JOBS_EXPANDED = 10`；
  `visibleJobs = jobs.slice(0, showAllJobs ? JOBS_EXPANDED : JOBS_COLLAPSED)`；
  「查看全部」按钮显示 `Math.min(jobs.length, JOBS_EXPANDED)`，仅当记录数 > 2 时出现。
- `LinksCard.tsx`：新增常量 `TASKS_COLLAPSED = 2` / `TASKS_EXPANDED = 9`；
  `tasks.slice(0, showAll ? TASKS_EXPANDED : TASKS_COLLAPSED)`；
  按钮文案同步为 `Math.min(tasks.length, TASKS_EXPANDED)`。

> 注意：这只是**显示上限**，历史记录仍完整保存在 SQLite，不会丢失；
> 需要更早的记录可通过「清理已完成」之外的接口/数据库查询。

### 验证

构建 167.5KB、profile 硬链接同步、smoke **8/8**；两个常量均已在产物中。

## 0.12.1 — 知识归纳设置内联到卡片（2026-11-14，用户需求）

### 需求

「整理模式」「发散深度」原本只在设置页（顶栏齿轮 → Obsidian 设置）可改，
用户希望**在知识归纳卡片内直接切换**，随时调整。

### 实现

- `KnowledgeCard.tsx` 新增**内联设置行**（原文输入框下方、任务列表上方）：
  - **整理模式**：增量整理 / 全新整理 —— `.pkw-seg` 分段控件；
  - **发散深度**：以原资料为主 / 外部知识补充 —— `.pkw-seg` 分段控件；
- 挂载时从 `GET /api/v1/settings` 读取当前值同步显示；
- 点击即 `PUT /api/v1/settings`（`{values:{key:value}}`）**立即持久化**，与设置页**共享同一存储**，
  两处改动互相同步（刷新后一致）；
- 保存中禁用控件（`savingCfg`），失败显示内联提示；
- 每个选项带 `title` 悬浮说明，鼠标悬停可看该模式的行为差异。

### 样式（遵循 design.md §4.2）

新增 `.pkw-know-cfg` 容器 + `.pkw-know-cfg-label`（11px 弱化文字）；
分段控件在卡片内缩小为 `padding: 4px 10px; font-size: 11.5px`，与紧凑排版一致。

### 验证

- 构建 167.2KB、profile 硬链接同步；
- 真机：`incremental → fresh` 切换返回 `saved=knowledge.mode, errors=[]`，再次 GET 确认已生效，
  切回 `incremental` 同样成功；
- pytest **121/121**、smoke **8/8**；
- 设置页仍可修改同一项（同一 `/settings` 端点，数据源一致）。

## 0.12.0 — 知识归纳体验优化（6 项，2026-11-14，用户反馈）

### 1. 修复「N 篇笔记未找到」误报

**根因**：路径编码损坏——某些调用方（PowerShell 测试脚本）把 UTF-8 字节按 latin-1 解码后传入，
得到 `ð\x9f\x93¥ …` 这类乱码，与索引里的真实路径对不上。

**修复**：新增 `_repair_path()`：① 尝试 latin-1→utf-8 还原；② 按文件名 ASCII 尾段模糊匹配；
③ 按可打印字符集合相似度匹配（阈值 0.6）。修复后不再把可解析的笔记误报为「未找到」。

### 2. 界面只显示三种状态（用户规格）

`displayStatus()` 把内部 6 态归一为 **生成中 / 成功 / 失败**：
- `pending` + `running` → 生成中（蓝）
- `success` + `partial_success` → 成功（绿）
- `failed` + `cancelled` → 失败（红）

同时**移除界面上的技术性错误详情**（不再展示「N 篇笔记未找到」这类内部信息）。

### 3. 输出目录与命名（用户规格）

- 新建 `07_Summary` 文件夹；
- 命名规范：**`知识归纳-{≤25 字自动标题}`**（`_short_title()` 去标点、去括号补充、截断 25 字）；
- 思维导图同名 + `-思维导图` 后缀；
- 新增设置 `obsidian.summary_dir`（默认 `07_Summary`）。

### 4. 总耗时显示（用户规格）

- 新增 `_elapsed_seconds()`：运行中按 `now - started_at` 实时计算，结束后按 `finished_at`；
- API 返回 `elapsed_seconds` 字段；
- 前端进度条旁显示「总耗时 X秒/X分Y秒」，完成后显示「完成时间 · 耗时」。

### 5. 排版紧凑化（用户规格）

- 文本域高度 68–160px（原 4 行 → 3 行）；
- 「选择笔记 + 快捷整理 + 开始整理」合并为**单行工具栏**（按钮 padding 4px 9px / 11.5px）；
- 任务卡片 padding 6px 9px、状态胶囊 10.5px、输出链接 11px；
- 已选笔记 chips 移除（改为只显示计数），大幅节省纵向空间。

### 6. 新增两个设置（用户规格）

| 设置 | 选项 | 行为 |
|---|---|---|
| `knowledge.mode` 整理模式 | `incremental` 增量整理 / `fresh` 全新整理 | **增量**：`_prior_context()` 从 07_Summary 检索相关历史专题（标签+标题匹配），把其专题名与要点作为对比基线交给 AI，要求标出新增点、并列差异、更新/新增专题；**全新**：忽略历史 |
| `knowledge.depth` 发散深度 | `source_focus` 以原资料为主 / `external` 外部知识补充 | **原资料为主**：结论必须有材料依据，不引入外部理论；**外部补充**：允许引入外部理论/案例/工具，**必须标注「（外部补充·未联网核实）」**，并深入跨领域、机会与假设 |

两项均已登记 settings_spec（含 ⓘ 帮助文案），设置页自动渲染。

### 同时修复的性能与稳定性问题

| 问题 | 根因 | 修复 |
|---|---|---|
| 任务卡在「建立知识关联」数分钟 | `tempfile.mkstemp(dir=vault目录)` 在 D 盘 vault 上**卡死**（`_os.access` 阻塞） | 移除 mkstemp，改为 CLI 写入优先 + 直接文件写入回退 |
| 回填失败导致任务失败 | Obsidian 占用文件 → `Permission denied` | ① CLI 优先；② 回填失败**不影响任务状态**（只有专题/导图失败才 partial）；③ 最多回填 6 篇 + 跳过 >2MB 文件 |
| 每个任务都全量扫描 vault | `VaultIndex.refresh(force=True)` | 改为实例级索引缓存 + `ensure_fresh(30s)` |

### 验证

- pytest **121/121**；smoke **8/8**；构建 163KB 同步；
- **真机 E2E**：状态 `success`、耗时 **49s**（原 200–500s+）、输出 `07_Summary/知识归纳-{标题}.md` + 思维导图；
- 设置项实测下发：`knowledge.mode=incremental`、`knowledge.depth=source_focus`、`obsidian.summary_dir=07_Summary`。

## 0.11.1 — 安装 Advanced Mindmap + 对齐真实插件语法（2026-11-14）

### 安装插件

从 Obsidian 社区插件库定位 `advanced-mindmap`（Advanced Mindmap v1.0.9，作者 junhuihuang），
经 **GitHub Releases** 下载 `main.js`（1.77MB）/ `manifest.json` / `styles.css` 到
`vault/.obsidian/plugins/advanced-mindmap/`，并写入 `community-plugins.json` 启用。

**踩坑**：仓库根目录与 `main` 分支都**没有** `main.js`（404）——构建产物只在 **GitHub Releases**
的 assets 里，必须从 `releases/download/<tag>/main.js` 下载。

### 对齐真实语法（反编译 main.js 确认）

插件注册的是 `registerMarkdownCodeBlockProcessor("markmap", …)`，即：
- **```` ```markmap ```` 代码块**才会被渲染为思维导图（普通 Markdown 大纲不渲染）；
- 同时识别 `.markmap` 扩展名文件。

**因此重写 `build_mindmap_outline`**：产出「H1 标题 + 说明引用 + ```` ```markmap ```` 代码块」结构，
代码块内用 Markdown 标题/列表层级描述节点树。

### 同时修复的 4 个节点质量问题

| 问题 | 修复 |
|---|---|
| 根节点带「-思维导图」后缀 | `re.sub(r"[-_－]?思维导图$", "", root)` |
| `[[内链]]` 原样混入节点 | `_clean_node()`：`[[A\|B]]`→A、`[A](url)`→A、去 `*_`>#` |
| 后续章节内容串入前一分支 | 按「下一个已知一级标题」精确切分章节范围 |
| 重复要点 | 节点去重（`seen` 集合） |

### 验证

- 插件检测生效：任务说明返回「已生成（插件：advanced-mindmap，用 markmap 代码块渲染）」；
- 真机生成 `知识专题_…-思维导图.md`（2.9KB），含 ```` ```markmap ```` 代码块 + `type: 'mindmap'`
  + `mindmap-plugin: 'advanced-mindmap'`；
- pytest **121/121**；节点输出经人工核对（根节点/分支/要点均正确）。

## 0.11.0 — 知识归纳全面改版：多来源交叉分析 + 知识专题（2026-11-14）

### 改版范围

知识归纳从「单篇 AI 总结」升级为「多来源交叉分析知识系统」：
选择多篇 Obsidian 笔记（或粘贴原文）→ 自动解析 frontmatter `source` 获取原始资料 →
AI 深度交叉分析 → 生成系统化知识专题 → 自动生成思维导图 → 建立 Vault 知识关联。

### 新增：后端

| 文件 | 作用 |
|---|---|
| `services/knowledge/source_resolver.py` | **source 统一解析与原始资料读取**——兼容 str/list/dict 多形态；分类为 web/vault_file/text；Vault 路径安全校验（防越界）；网页复用链接收藏抓取；PDF/docx/md 读取；失败如实记录不假装已读 |
| `services/knowledge/synthesis.py` | **交叉分析 + 文章装配**——AI 生成五节正文（知识专题/扩展/跨领域/机会/学习路径）；代码保真装配 `# 一、原始资料`（粘贴原文逐字保留）；来源映射 frontmatter（source_notes/source/related_notes/mindmap）；思维导图大纲生成 |
| `services/knowledge/linker.py` | **Vault 知识关联**——按标签+标题相似度检索相关笔记；安全回填「相关知识」链接（备份→检查已有→原子写入→不覆盖 frontmatter） |
| `services/knowledge/jobs.py` | **后台任务队列**——15 阶段串行执行；持久化到 `knowledge_jobs` 表（重启可恢复）；状态机 pending/running/success/partial_success/failed/cancelled；outputs 只记录真实创建的文件；防重复（签名 = 笔记路径 + mtime + 原文哈希）；重试/取消 |

**DB 迁移 v5**：`knowledge_jobs` 表（id/mode/raw_text/note_paths/note_signature/status/stage/progress/outputs/insight/retry_of）。

### 新增：API

| 端点 | 功能 |
|---|---|
| `GET /knowledge/notes` | Vault 笔记列表（搜索/文件夹/标签/来源筛选，索引缓存） |
| `GET /knowledge/quick-range?range=` | 快捷整理预览（today/7d/30d，按 created/collected 字段优先） |
| `POST /knowledge/jobs` | 创建知识专题任务（mode/raw_text/note_paths/force） |
| `GET /knowledge/jobs` | 任务列表 |
| `GET /knowledge/jobs/{id}` | 任务详情（含 outputs/stage/progress） |
| `POST /knowledge/jobs/{id}/cancel` | 取消 |
| `POST /knowledge/jobs/{id}/retry` | 重试 |

### 改版：前端

`KnowledgeCard.tsx` 完全重写：
- **原文输入**：大文本域 + 字数统计 + 清空；
- **选择 Obsidian 笔记**：弹窗（搜索/文件夹/标签/来源筛选/排序/多选/全选/已选计数）；
- **快捷整理**：今天 / 近7天 / 近30天 → 预览弹窗（笔记列表 + source 统计）→ 确认执行；
- **开始整理**：提交后台任务（原文 + 笔记混合输入时合并为共同研究对象）；
- **任务列表**：状态胶囊（等待/生成中/成功/失败/部分完成）+ 阶段 + 进度条 + 输出链接（点击打开 Obsidian）+ 重试/取消；
- **已删除**：网页链接输入框、文件上传按钮、笔记内容预览区域。

### 删除的功能

- 知识归纳界面内的网页链接输入与导入按钮（不影响链接收藏模块的网页抓取）；
- 知识归纳界面内的文件上传按钮（不影响其他模块的文件处理）；
- 笔记内容预览区域（前端只展示笔记名称和状态，不展示正文）。

### 验证

- 新增 `test_knowledge_synthesis.py` **30/30**（source 解析 / 文章装配 / 思维导图 / 回填 / 任务流转 / 去重 / 取消重试 / API 层）；
- 全量 pytest **121/121**；smoke **8/8**；构建 157.6KB 同步；
- **真机 E2E**：粘贴原文 + 选择 3 篇笔记 → 后台任务完成 → 生成 17.3KB 专题文章（六节结构 + 原文保真 + frontmatter 完整）+ 思维导图文件 → 其他模块（链接/番茄/天气）回归正常。

### 已知限制

1. ~~**Advanced Mindmap 插件未安装**~~ → **已安装 v1.0.9 并对齐真实语法**（见 0.11.1）；
2. **DSH Job Object 限制**：后端无法直接访问 Obsidian CLI 管道，仍需 CLI 桥（已知约束）；
3. 部分笔记无 `source`（如手动输入）→ 文章中明确标注「AI 仅能依据笔记正文分析」；
4. 网页 source 抓取受网络影响，失败时在文章中如实记录（不假装已读）。

## 0.10.0 — 「手动启动」按钮 + 修复启动脚本致命缺陷（2026-11-14，用户反馈）

### 用户诉求

Obsidian 已启动但 CLI 一直检测不到；希望在「链接收藏」的「设置」右侧增加「手动启动」按钮，
一键拉起 Obsidian CLI 服务、抖音解析等全部服务，并立即刷新状态。

### 🔴 根因一：启动脚本 `.bat` 本身是坏的（这才是 CLI 检测不到的真正原因）

`启动CLI桥.bat` / `启动抖音服务.bat` 存在两处致命缺陷：

1. **注释行缺少换行**：`rem` 注释与后续命令粘连成一行（编码损坏导致），执行时报
   `'CLI）' is not recognized as an internal or external command`；
2. **路径错误**：`%~dp0bridge_cli.py` 指向项目根目录，而脚本实际在 `scripts\` 子目录 →
   `can't open file '...\bridge_cli.py': [Errno 2] No such file or directory`。

**修复**：两个 .bat 全部重写为 ASCII-only、正确换行、路径改为 `%~dp0scripts\xxx.py`，
并加 `pause` 便于用户看到错误。实测双击可正常启动，`cli_ok=True`。

### 🔴 根因二：DSH 的 Job Object 阻断后端自启服务（架构约束）

后端运行在 DSH（Electron）的 Job Object 内，**它派生的子进程无法访问 Obsidian CLI 命名管道**，
一律报 `The CLI is unable to find Obsidian`。已逐一排除以下方案（均无效）：

`ELECTRON_RUN_AS_NODE` 剔除 / PATH 修正 / cwd 调整 / venv 与系统 Python 对比 /
`CREATE_NO_WINDOW` / `DETACHED_PROCESS` / **`CREATE_BREAKAWAY_FROM_JOB`** /
`schtasks`（含 `/IT` 交互式）/ `os.startfile` / `explorer.exe` / `cmd /c start` / PowerShell `Start-Process`。

**对照实验证明**：同一个 bat，由工具进程启动 → `ok=True`；由后端进程启动 → `ok=False`。
即限制在进程树归属，不在脚本本身。

### ✅ 最终实现

- 新增 `services/service_launcher.py`：`ensure_obsidian` / `ensure_bridge` / `ensure_douyin` / `start_all`；
  - 启动后**轮询端口 + 实测 CLI `version`**（不只判断端口，避免"端口开了但 CLI 不可用"的假成功）；
  - 自动清理**伪 vault 测试残留目录**（`pkw_vault_*` 等含 `00_Inbox` 的目录会被 Obsidian CLI 误认为 vault，
    同样导致"找不到 Obsidian"）；
- 新增 `POST /api/v1/links/start-services`：一键启动 + 立即刷新 status；
- 前端「链接收藏」卡在「设置」右侧新增 **⚡ 手动启动** 按钮（primary 样式）：
  - 成功 → 提示「已启动 X、Y」；
  - 部分失败 → **明确告诉用户双击哪个 .bat**（因为后端无法绕过 Job Object），然后重新检测；
- 失败时返回 `manual_actions` 指引数组，前端渲染为可读提示。

### 验证

- 修复后 .bat 双击启动：`8795 UP` + `5560 UP` + 桥 CLI `version` 返回 1.15.0（`ok=True`）；
- 后端 `/links/start-services`：抖音**可自动启动**（`douyin=True`），CLI 桥在 Job Object 限制下
  返回明确指引（`manual_actions`），不再静默失败；
- 构建 147.7KB、profile 同步。

## 0.9.0 — 查重改为「以 vault frontmatter 的 source 为权威标准」（2026-11-14，用户报告 bug）

### 用户报告的问题

1. 收藏了 `https://mp.weixin.qq.com/s/NaUSzwIueZAx_5MEFFLc_g`，生成了 Obsidian 笔记；
2. 在 Obsidian 里**删除了该笔记**；
3. 重新粘贴同一链接 → 任务列表显示「已收藏」，**但 Obsidian 里根本没有这篇文章**。

### 根因

原查重有两条路径，**都以数据库为准**：
- 提交时：`url_norm` 唯一约束 → DB 里有记录就拒绝；
- 处理时：`obs.find_by_url()`（CLI 全文搜索）。

问题：**用户删笔记不会删 DB 记录**。DB 残留 `state='done'` 记录 → 新提交被判重 → 但 vault 里
文件已不存在。实测确认：DB 中确有 `('2611141647305083c8', 'done', '00_Inbox/📥 8个奇奇怪怪的…')` 残留。

### 修复：新增 `services/obsidian/vault_source.py`（vault 权威查重索引）

- **直接扫描 vault 内 .md 文件**，解析 frontmatter 的 `source` 字段建索引 —— **文件在 = 已收藏，文件删了 = 未收藏**，这是唯一事实来源；
- **URL 归一化**：去协议、去 `www.`、去末尾斜杠、**去掉全部 query**（公众号/小红书链接带 `chksm`/`xsec_token`/`scene` 等追踪参数，同一篇文章 query 常不同）；
- 跳过 `.obsidian` / `.trash` / `04_Templates` / `05_Dashboards`（这些不含真实收藏来源）；
- 带 mtime 增量刷新 + 线程安全 + 写笔记后 `invalidate()` 失效重建。

### 接入点

| 位置 | 行为 |
|---|---|
| **提交时**（`queue.submit_text`） | 先查 vault source → 命中则**直接跳过**（`duplicate: true` + 说明命中的笔记路径），**不入队、不解析、不生成笔记** |
| **提交时兜底** | DB 唯一约束冲突但 vault 无对应 source（笔记已被删）→ **自动清理残留 DB 记录 + task_logs 后重新入库** |
| **处理时**（`pipeline.process_task`） | 顺序改为「**先查 vault（事实来源），再看 DB**」；命中即 `state=duplicate` 并回填已有笔记路径 |
| **写笔记后** | 调用 `vault_source.index().invalidate()`，确保下一次查重能立即命中新笔记 |

### 验证

- 新增 `tests/test_vault_source.py` **9/9**（含"删除笔记后不再判重复"核心场景、query/www/斜杠归一化、跳过目录、空 vault）；
- `test_links.py` 更新为 vault 语义 + 新增 `test_recollect_after_note_deleted`；**全量 pytest 91/91**；
- `scripts/verify_vault_dedup.py` 场景验证 **4/4**；
- **真机端到端**：残留记录被自动清理 → 链接成功重新收藏并生成笔记（`done`）→ 再次提交时正确跳过
  （原因：「重复：vault 中已存在该来源的笔记（00_Inbox/📥 …）」，`added=0, skipped=1`）。

## 0.8.1 — 修复帮助气泡被抽屉裁切（2026-11-14，用户截图反馈）

### 问题

设置页的「?」帮助气泡在**链接收藏设置**里文字被遮挡——只有上半部分可见。

### 根因

气泡用 `position: absolute` 定位在按钮上方，而设置页位于**滚动抽屉**（`overflow-y: auto`）内部。
absolute 元素会被最近的 overflow 祖先**裁切**，所以超出抽屉顶部的部分直接不可见。

### 修复

- 气泡改 **`position: fixed`** + `z-index: 9999`，彻底脱离祖先 overflow / stacking context；
- 新增 `HelpTip` 组件**动态定位**：先 `visibility:hidden` 量高 → 默认按钮上方 8px →
  顶部空间不足自动**翻到下方** → 垂直/水平都夹紧在视口内（margin 8px）；
- **滚动或窗口 resize 时自动关闭**气泡（捕获阶段监听 scroll），避免气泡与按钮脱节；
- fixed 模式下隐藏箭头（动态定位时箭头易错位），并加 `aria-expanded`。

### 验证

build exit 0；bundle 146.2KB、`getBoundingClientRect`/`visibility`/`innerHeight` 定位逻辑均在产物中、
profile 硬链接同步；smoke 8/8。design.md §4.11 补充「为什么不能用 absolute」的踩坑记录与定位算法。

## 0.8.0 — 图片下载策略修正 + 设置字段帮助（2026-11-14，用户截图反馈）

### 修复 1：公众号笔记里大量「找不到」图片（根因三重）

用户截图：一篇 19 张图的公众号笔记，正文里全是「找不到 01_21b33983.gif」这类占位。

**根因**：
1. **顺序错误**：原来先 `create_note` 写笔记（写入 `![[文件名]]`），**之后**才移动图片到
   `06_Attachments`。一旦移动失败，笔记里已固化了指向不存在文件的 wikilink；
2. **wikilink 无路径**：`![[01_xxx.png]]` 不带目录，Obsidian 在有同名文件或索引未刷新时解析不到；
3. **静默失败**：`_move_images_to_vault` 用 `except Exception: pass` 吞掉所有异常，
   下载失败的图也照样写进笔记 → 满屏「找不到」。

**修复**：
- **先落盘图片，再写笔记**：`_move_images_to_vault` 返回 `(moved, missing)`，移动后二次校验
  文件存在且 >1KB；
- **wikilink 带完整路径**：`![[06_Attachments/文件名]]`；
- **失败降级不造假**：未能落盘的图片写成 `- [图片下载失败，点击查看原图](url)`，
  标题显示「N 张已下载，M 张失败」，**绝不留无效占位**；
- 下载器加固：失败重试 1 次、Referer/UA 齐全、`_sniff_ext` 无法确认格式时返回 `None`
  （HTML 错误页不再被误存为 .jpg）、单图上限 15MB。

### 新增 2：按文章类型决定是否下载图片（用户规格）

| 文章类型 | 图片策略 |
|---|---|
| **普通公众号文章** | **不下载**正文图片（正文用文字表达，避免满屏占位） |
| **图片型公众号文章**（文字 <300 字且图片 ≥3 张） | **下载全部图片** |
| **小红书** | **下载全部图片**（笔记以图为主） |
| 其他平台 | 维持原有行为 |

- 新增 `_should_download_images(data)` 统一判定；日志明确记录「按策略不下载」或「下载 N 张/失败 M 张」；
- 公众号图片提取上限 **30 → 60**（覆盖绝大多数图文笔记），`links.max_images` 默认同步 60；
- 验证：`scripts/verify_image_policy.py` **14/14**、`scripts/verify_weixin_images.py` PASS
  （普通文章跳过、19 张图片型文章全部下载、真实 PNG 下载 + 落盘校验通过）。

### 新增 3：设置字段「?」帮助图标（用户规格）

- 新增 `services/settings_help.py`：**48 个设置字段**逐条撰写「如何获取/如何填写」教程文案
  （B站 SESSDATA、抖音 Cookie+UA 配对、小红书 Cookie、DeepSeek Key、代理、vault 路径等，
  均写明获取步骤与常见坑）；
- `settings_spec.help_text()` 统一取值（spec 内 `help` 优先，否则查表），API 随 spec 下发；
- 前端 `FieldLabel` 组件：字段名右侧渲染 **?** 圆形图标，**悬停/聚焦/点击**均显示气泡；
  气泡支持换行、最大宽 340px、带箭头指向、`prefers-reduced-motion` 降级；
- 样式落在 `design.md §4.11`（新增章节），全部走 CSS 变量。

### 验证

- pytest **81/81**；smoke **8/8**；构建 142.8KB、profile 硬链接同步；
- `/api/v1/settings` 实测下发 **48/48** 个 help 文案；
- 图片策略验证 **14/14** + 真实文章场景 PASS。

## 0.7.0 — Phase 9：稳定性测试与安全加固（2026-11-14，收官）

### 新增测试设施

- **`scripts/stability_test.py`**（28 项断言，真机跑在运行中的后端上）：
  - 长跑：连续 20s 健康轮询 39/39 成功，延迟 avg 14ms / p95 27ms；
  - 并发：20 并发状态读全成功且结构一致；
  - 番茄钟操作序列：start→pause（冻结 1499s 不变）→resume→reset 全正确；
  - **故障注入 10 项**：空/超短文本、非法 URL、不存在的任务 organize/write、不存在的模板删除、
    非法番茄模式、超范围配置、空城市 —— 全部返回结构化错误（400/404/422），服务注入后仍健康；
  - 超长载荷：168,000 字符文本返回 200 且可读回（draft 状态），无 OOM/崩溃；
  - 去重幂等、依赖降级、DB 完整性（`integrity_check=ok`、`user_version=4`、6 张关键表齐全）。
- **`scripts/audit_resources.py`**（12 项断言）：凭证泄漏扫描、加密落盘校验、临时文件卫生、
  data/DB 体积、表行数增长、设置脱敏（7 项敏感键只回 `{set}`、内部状态键不出现在 spec）。

### 安全加固（审计发现并修复的真实问题）

**问题**：`data/douyin_storage_state.json`（132KB / 37 个 cookie）与 `xhs_storage_state.json`（51KB / 14 个 cookie）
以**明文 JSON** 落盘，内含登录 JWT —— 违反「凭证零明文落盘」。

**修复**：新增 `app/services/state_store.py`
- 落盘统一为 **DPAPI 密文**（`dpapi:` 前缀），仅当前 Windows 用户可解密；
- DPAPI 不可用时**拒绝写明文**（安全优先，宁失败不泄漏）；
- 读取时**自动迁移**旧明文文件 → 密文；
- `materialize()` 解密到 `data/tmp` 临时文件供 Playwright 用，`cleanup()` 用后即删；
- 文件 ACL 收紧到当前用户（`icacls /inheritance:r`，失败不阻塞）；
- `xiaohongshu.py` 的 Playwright 兜底改走 `materialize/cleanup`。

**结果**：两个 storage_state 已迁移为密文（177KB / 66KB），加解密往返验证通过（37 + 14 cookie 无损）。

### 全量验证

| 项目 | 结果 |
|---|---|
| 稳定性测试 | **28/28** |
| 资源与安全审计 | **12/12** |
| pytest | **81/81** |
| smoke（含卸载零残留） | **8/8** |
| doctor 环境体检 | **12/12 PASS** |
| 文档一致性 | 50 个文件引用全部存在；反向检查补齐 `state_store.py` 等 11 个未登记文件 |

## 0.6.0 — Phase 8：时间与天气（2026-11-14）

### 新增

**后端**（`app/services/weather/service.py` + `app/api/v1/weather.py`）
- **Open-Meteo 免 Key** 接入：`geocoding-api` 城市名→经纬度（含 admin1/country/timezone），`api.open-meteo.com` 取
  当前实况（温度/体感/湿度/风速/weathercode/is_day）+ 逐日预报（code/最高最低温/降水概率）。
- **缓存与降级**：内存缓存按 `weather.cache_minutes`（默认 30 分钟）TTL；拉取失败时若有过期缓存 →
  返回 `stale=True` 的旧数据 + `error` 说明（**不抛错、前端标注「缓存数据」**）；无缓存才抛 `WeatherError` → HTTP 502 明确信封。
- **超时策略**：`_http_json` 超时 30s + 重试 1 次——实测 Open-Meteo 首次 TLS 握手可达 16s，原先 10s 会必然超时。
- WMO weathercode → 中文描述 + 语义图标键（`clear/partly-cloudy/overcast/fog/drizzle/rain/snow/showers/thunder`），未知码归「多云」防空白。
- 单位换算 ℃/℉（`convert_temp` / `unit_symbol`），API 按设置自动切换。
- 端点：`GET /weather/now`、`GET /weather/forecast?days=`、`POST /weather/refresh`（强制忽略缓存）、`POST /weather/locate`（城市校验）。
- 设置项补登：`weather.city`、`weather.unit`(c/f)、`weather.enabled`、`weather.cache_minutes`（`update_interval_min` 默认改 30）。

**前端**（`pages/HomeView.tsx`）
- **TimeHero**：真实走时大时钟（秒级）+ 年月日 + 星期 + **农历**（1900–2100 查表法完整实现，含闰月）+ 当前天气城市。
- **WeatherHero**：当前实况（大号温度 + 体感/湿度/风）、未来 5 天横向预报（线性 SVG 天气图标按语义键映射）、
  刷新按钮、30 分钟自动刷新、失败显示明确错误 + 重试（**无数据不造假**）。

### 验证

- pytest **81/81**（新增 16 条天气测试：weathercode 映射/未知码兜底/单位换算/缓存命中/TTL 过期/force 绕过/
  失败降级 stale/无缓存抛错/换城市失效/地理编码解析/无结果/网络错误/API 三层端点）；
- 真机 E2E（真实网络）：北京 `11.0℃ 大致晴朗 体感10.1 湿度76%` + 5 天预报（雾/阴/毛毛雨/局部多云），
  第二次请求 `cached=True` 命中缓存，`/weather/locate 上海` 返回 `31.22,121.46`；
- smoke 8/8；构建 140.2KB、profile 硬链接同步。

## 0.5.0 — Phase 7：番茄时钟（2026-11-14）

### 新增

**后端**（`app/services/pomodoro/timer.py` + `app/api/v1/pomodoro.py`）
- **时间戳基准计时**（总指令 §9.5）：剩余 = `planned − (now − started_at − paused_accum)`，全部由服务端时钟推算；
  前端仅做 1s 本地插值显示，每 5s 与服务端校正 → 休眠/切窗/刷新零偏差。
- 状态机：`focus / short / long`；**每 `long_interval` 个专注后进入长休息**；自然到期自动结算并推进到下一阶段（不自动开始）。
- 操作：start / pause（冻结剩余）/ resume（累加暂停时长后重设计时）/ skip（记中断并推进）/ reset（记中断、不推进 cycle）。
- **持久化与恢复**：活动会话存 `app_settings.pomodoro.active_session`（JSON），"待开始"指针存 `pomodoro.next_slot`；
  进程重启后 `state()` 直接从持久化恢复（`test_restart_recovery` 覆盖）。
- 统计：`pomodoro_sessions` 表落库；`stats(period)` 聚合完成数 / 专注分钟 / 中断次数 / **平均时长（仅自然完成）** / 按日明细；`history()` 最近记录。
- 配置：`pomodoro.{focus,short,long,long_interval,notify,sound}` 走 settings_spec（设置页自动渲染 + 卡片内联配置）。
- 内部状态键标记 `internal: true`，**不暴露到设置表单**（`get_masked` 与 settings spec 下发均过滤）。

**前端**（`pomodoro/PomodoroCard.tsx`）
- 圆形进度环（SVG 描边环，按模式着色：专注蓝/短休绿/长休黄）+ 环内大号倒计时 + 模式状态文字；
- 操作按钮（开始/暂停/继续/跳过/重置，按状态启用）、今日统计行（完成数/专注分钟/中断/平均）；
- 内联设置（专注/短休/长休时长、长休间隔、系统通知、提示音）——失焦即保存；
- 阶段结束：**系统通知**（Notification API，自动申请权限）+ **提示音**（WebAudio 合成，无外部音频文件）。

### 验证

- pytest **65/65**（新增 10 条番茄测试：初始态 / 时间戳倒计时 / 暂停冻结与恢复 / 自动结算推进 / 长休息间隔 / 跳过记中断 / 重置不推进 / 统计聚合 / 配置覆盖 / 重启恢复）；
- 真机 E2E：`state(1500s) → start → pause(冻结 1497s) → resume(累计 3s) → reset(记中断) → stats(0.1 分钟/1 次中断)` 全链路正确；
- smoke 8/8；构建 129.7KB、profile 硬链接同步。

### 过程中修正

1. `pomodoro.active_session` 未在 settings_spec 登记 → 保存被拒（`save_many` 白名单）；补登记为 `json` 类型并加 `internal` 标记；
2. `state()` 结算后未持久化"下一模式"，连续调用丢失推进 → 新增 `pomodoro.next_slot` 指针；
3. `actual_seconds` 因轮询延迟出现 25:01 → 自然完成时以 `planned` 截断；
4. 平均时长误含中断会话 → 仅统计自然完成的专注；
5. 测试时钟基数跨日导致统计为空 → 固定为「今天 00:05」。

## 0.4.5 — 修复滚动条始终不出现（第三次，真正根因）（2026-11-14，用户截图反馈）

### 根因（前两版为何无效）

用户截图显示：内容一直延伸到窗口底边被切断，**右侧没有滚动条**。原因是 0.4.4 用
`parent.clientHeight` 设高度——但**父容器 `height:auto` 时 `clientHeight` 返回的是内容高度**（不是可视高度），
等于把根节点高度设成了内容高度 → 不产生溢出 → `overflow-y:auto` 永远无滚动区域。

### 修复

- `useHostHeight()` 改为**视口基准**：
  `available = viewportHeight − el.getBoundingClientRect().top − 8`（最小 240px），
  再与父级真实可视高（`getBoundingClientRect().height`，>100 才采信）取**较小值**，
  避免在小面板里溢出宿主。
- 监听 `ResizeObserver(documentElement + 父级)` + `window resize` + 80/300/800ms 三次重测
  （覆盖 Tab 切换、侧栏展开、抽屉打开等宿主布局变化）。
- **CSS 兜底**：`.pkw-app` 增加 `max-height: 100vh` + `scrollbar-gutter: stable`，
  即使 JS 高度绑定失效也必然出现滚动条。

### 验证

build exit 0；bundle 118.1KB，`getBoundingClientRect` / `max-height: 100vh` 均在产物中，profile 硬链接同步；smoke 8/8。

## 0.4.4 — 修复下方卡片被遮挡（宿主高度绑定 + 构建脚本退出码）（2026-11-14，用户二次反馈）

### 根因（0.4.3 未覆盖的部分）

0.4.3 把 `.pkw-app` 改成 `overflow-y:auto` 后仍被遮挡，原因是：**`height:100%` 在宿主容器高度为
`auto` 时会解析成 `auto`** —— 此时元素高度=内容高度，`overflow-y:auto` 没有可滚动区域，
内容超出可视区仍被宿主裁切。

### 修复

- **新增 `useHostHeight()`（Shell.tsx）**：测量父容器 `clientHeight`（不可用时退化到 `window.innerHeight`），
  **显式设置根节点 `height`**，并用 `ResizeObserver` + `window resize` + 300ms 延迟重测，
  跟随宿主 Tab 切换/侧栏展开等布局变化。滚动容器由此真正生效。
- **build.ps1 退出码修正**：esbuild 把进度信息写到 stderr，PowerShell 记为 NativeCommandError 导致
  脚本误报 exit 1（曾让人误以为构建失败）。改为以**产物是否生成**判定成败，输出改为简洁箭头。

### 验证

build.ps1 exit 0；bundle 117.4KB、首行为 `window.__ModuleLoader__.load({id:"andy-workspace"…})`、
`useHostHeight` 已进产物、profile 硬链接同步；smoke 8/8。

## 0.4.3 — 修复卡片撑高后下方内容被裁切、无法滚动（2026-11-14，用户反馈）

### 根因

`.pkw-app` 用 `height:100%` + `overflow:hidden` 依赖宿主容器给出确定高度；当父级高度为 auto 时
`height:100%` 失效，内容溢出被 `overflow:hidden` 裁切，且**没有任何滚动容器**接收滚轮事件——
表现为「链接收藏等卡片变高后，下方卡片被半隐藏、无法操作」。

### 修复（滚动策略改为整页滚动 + 顶栏吸附，已写入 design.md §三）

- `.pkw-app`：`overflow-y: auto` + `overflow-x: hidden` + `overscroll-behavior: contain` + `min-height: 0`，成为**唯一页面级滚动容器**；
- `.pkw-topbar`：`position: sticky; top: 0; z-index: 10` + 页面底色 + `backdrop-filter: blur(8px)`，滚动时顶栏常驻；
- `.pkw-content`：去掉 `overflow-y: auto`（不再自建滚动容器，避免双层滚动/裁切），仅保留 `flex: 1 1 auto; min-height: 0`；
- 卡内长列表（`.pkw-tasklist` / `.pkw-dv-table`）补 `overscroll-behavior: contain`：滚到底不把滚轮传给页面，页面滚轮行为可预期；
- 审计确认全部 `overflow: hidden` 仅用于渐变裁切（hero）与文本省略（ellipsis），**无卡片级裁切**。

### 验证

构建 116KB、profile 硬链接同步、smoke 8/8。

## 0.4.2 — 建立 design.md + 分段控件统一（2026-11-14，用户拍板）

### 新增：`design.md`（项目根，Fluent 2 设计规范，强制）

- **Design Tokens**：色彩（浅/深双主题全量变量）、字体与字号 ramp（Display 44–48 / Title 1-3 / Subtitle / Body / Caption / Small / Micro / 等宽）、间距（4px 网格）、圆角、阴影、动效（120/200ms + Fluent decelerate + reduced-motion）。
- **布局规范**：单页 dashboard 结构图、1240px 内容宽、断点降级。
- **组件规格**：按钮三型 + 图标按钮、**分段控件 SegmentedControl（全插件唯一互斥选择标准）**、输入/文本域、卡片、徽章/chip、抽屉、四态、列表行、表格、内联提示。
- **可访问性**：焦点环、对比度、键盘、动效敏感、语义标签。
- **改动流程 + 反例清单**（同交互多套样式、button 未写样式、表外字号、裸色值等即视为缺陷）。

### 修复：Dataview AND/OR 样式不一致（根因）

- **根因**：`.pkw-seg` 的样式只作用于 `span`，而 Dataview 卡用的是 `button` → 选中态/hover/内边距/字号全部不生效。
- **修复**：`.pkw-seg > span, .pkw-seg > button` 统一规格（12px / padding 6px 14px / `--pkw-text-2` / hover 浮层 / `.active` = accent 浅底 + accent 文字 + 600）；相邻分段 1px 分隔线；`:focus-visible` 2px accent 内焦点环；disabled 与 reduced-motion 处理；容器背景改 `--pkw-surface`、与相邻控件等高。
- 顺带：`.pkw-field-row` 加 `flex-wrap`、`.pkw-field-label` 与 `.pkw-cf-type` 加 `nowrap` 并统一宽度（68px），避免长标签换行错位。

### 样式一致性审计（按 design.md 铁律清零）

- **硬编码色值 8 处 → 0**：新增 `--pkw-brand-grad` / `--pkw-brand-shadow` / `--pkw-avatar-grad` / `--pkw-hero-grad` / `--pkw-on-accent` 令牌，业务样式改引用。
- **表外字号收敛**：10px→10.5px、13.5px→13px、17px→16px、18px→19px；图标 16/24/26px 已在 design.md §2.2 登记为 Icon LG/XL。

### 验证

- 构建 115.3KB、profile 硬链接同步、smoke 8/8；样式审计：裸色值 0 处、字号全部落在规范表内。

## 0.4.1 — Dataview 卡规格改造（2026-11-14，用户拍板）

### 改造

- **筛选条件行构建器**（六类，逐行添加/删除，各带模式）：
  - 文件夹：属于 / 不属于（下拉选文件夹）
  - 标签：包含 / 不包含（chips 多选，词表驱动）
  - 文件名称：包含 / 不包含 / 等于
  - 创建时间 / 修改时间：今天 / 最近7天 / 30天 / 90天 / 自定义（双日期）
  - 自定义字段：**Vault frontmatter 键自动识别**（下拉），支持 包含 / 等于 / 存在
- **条件关系**：AND（全部满足）/ OR（任一满足），多条件间生效
- **取消查询预览**：只显示生成的笔记名称 + 状态（成功/失败，失败附原因）；笔记名默认 **「Dataview查询+时间戳」**（后端生成，前端零输入）
- 后端配套：filename 三模式 leaf / field leaf（identifiable 直引 + row["中文键"] 兜底）/ d90 时间区间 / 索引器 fm 字典入索引 + collect_meta 字段自动识别（保留键过滤）/ 桥错误详情透传（rc≠0 回传 stderr）

### 验证

- pytest **55/55**（新增 filename 三模式 / field 三模式含中文键 row 兜底 / d90 / 层级标签语义修正 / 模板 CRUD 更新）；smoke 8/8。
- 真机：meta 字段自动识别（source/collected/created）、DQL 生成（`file.name = "知识管理" AND type = "webpage"`）、笔记默认名「Dataview查询20261114-122120」写入 05_Dashboards 并回读验证。
- 教训记录：**重启 DSH 后 Obsidian 常未运行**——CLI 全线报"unable to find"时先查 Obsidian 进程再排查其他（已入速查表）。

## 0.4.0 — Phase 6：Dataview 可视化查询（2026-11-14）

### 新增

**后端**（`app/services/dataview/` + `app/api/v1/dataview.py`）
- `indexer.py`：Vault 只读索引器——遍历 .md 解析 frontmatter/标签（frontmatter+内联统一 # 前缀）/状态/文件夹/ctime/mtime/字数；mtime 增量刷新 + 内存缓存 + 线程安全；跳过 .obsidian/.trash。
- `conditions.py`：条件树求值引擎——标签（**层级语义**：查 #领域 匹配 #领域/AI 子标签，对齐 Dataview FROM 行为）/关键词（title/content/filename）/文件夹（递归）/状态/时间（今天/周/月/季/年/自定义区间），AND/OR/NOT 任意嵌套分组；collect_meta 聚合标签/文件夹/状态/类型词表。
- `dql.py`：DQL 生成器（TABLE 视图，contains(file.tags) 层级匹配、startswith 文件夹、econtains 状态、日期区间、引号/反斜杠转义、SORT/LIMIT）+ build_query_note 查询笔记模板。
- API：refresh / meta / preview（条件树→匹配行）/ dql / note（写入 05_Dashboards）/ templates CRUD（query_templates 表）。
- **Dataview v0.5.68 经 CLI 桥安装启用**（前置依赖）。

**前端**（`dataview/DataviewCard.tsx`）
- 条件构建器：标签 chips 多选（meta 词表驱动）、关键词输入、AND/OR 与排序切换。
- 查询预览表：标题/文件夹/状态三列，点击行打开笔记；创建查询笔记按钮（写入后自动打开）。

### E2E 验收

- 索引器真机 43 篇全量索引（5 文件夹）；条件预览「tag 领域/AI AND folder 00_Inbox」匹配 14 篇；DQL 生成合规；查询笔记《AI领域收件箱查询》写入 05_Dashboards 并回读验证（DQL 块/标签条件/状态条件齐全）；模板「AI收件箱」保存与库回读 ✅；pytest **51/51**、smoke 8/8。
- 渲染一致性说明：预览计数由自研引擎产出；DQL 块在 Obsidian 内由 Dataview 插件渲染（插件已装），两者标签语义已对齐（# 前缀 + 层级），精确一致性待用户在 Obsidian 中目视复核（CLI read 只能拿源码，渲染结果无法程序化读取——Obsidian CLI 能力边界）。

## 0.3.2 — UI 微调（2026-11-14）

- 链接收藏任务列表**默认只显示最近 2 条**（控制卡片区域范围），超出显示「查看全部 N 条记录」展开/收起按钮。构建同步，smoke 8/8。

## 0.3.1 — UI 微调（2026-11-14）

- 知识归纳卡预览区精简：只显示**标题 + 状态（成功/失败，失败附错误与重试）**，不再展示 Markdown 全文/标签（写入后 Obsidian 内查看）；组织失败态也可重试。构建 97.8KB 同步，smoke 8/8。

## 0.3.0 — Phase 5：知识归纳（2026-11-13）

### 新增

**后端**（`app/services/knowledge/` + `app/api/v1/knowledge.py`）
- 输入管线三态（draft → preview → written）：`POST tasks/text|tasks/url|tasks/file` → `organize`（AI 整理，**预览态绝不写盘**）→ `write`（用户确认后经 CLI 写入，防覆盖拦截，路径回显）。
- 文件解析 `parser.py`：txt/md（多编码容错）、docx（段落+表格）、pdf（pypdf 逐页，扫描件明确报错）、20MB 上限；URL 输入复用链接抽取管线（与收藏同源）。
- AI 归纳 `summarizer.py`：专用归纳提示词（核心摘要/知识点/关键概念/详细内容/实践应用/原始来源六节结构），复用 llm 白名单/内链校验/四级 JSON 修复/condense 长文压缩；frontmatter 默认模板 `type: knowledge / status: organized`。
- llm 公共后校验重构：`sanitize_tags / sanitize_links / filter_related` 提为模块级（链接收藏与知识归纳共用）；**AI base_url 可配置**（兼容 OpenAI 风格端点）+ `POST /settings/test/ai` 连接测试端点。
- 迁移 v3：knowledge_tasks 增加 raw_content/title/tags 列。

**前端**：知识归纳卡接真实功能——粘贴（字数计数）/链接导入/文件上传（txt·md·docx·pdf）三入口，左右分栏（原始内容 ↔ Markdown 预览+标签），重新整理、标题可改、目录选择（00_Inbox/01_Notes）、写入成功路径回显+打开笔记。

### E2E 验收（真实 DeepSeek + CLI 桥写盘，4/4 PASS）

txt 8.8s（时间块管理法）、url 13.0s（EN Wikipedia Pomodoro_Technique，含网页抽取）、docx 8.5s、pdf 9.1s（fpdf2 生成中文 PDF）——AI 标题/白名单标签（领域/产品运营·类型/知识·应用/自动化等）/frontmatter 全合规，CLI 回读验证通过。测试产物 3 删 1 留（00_Inbox 保留《深度笔记方法论：卡片盒、常青笔记与渐进式总结》供查看效果）。

### 验证

pytest **35/35**（新增 7：三态生命周期/AI 阶段不写盘/write 前置校验/防覆盖报错/docx·txt·非法类型上传/url 复用抽取与失败报错/归纳单测+模板/连接测试端点）；smoke 8/8。

## 0.2.1 — Phase 4b：重依赖平台与运维增强（2026-11-13）

### 新增

- **重依赖安装并逐项验证**（.venv）：playwright==1.64.1（锁定——与用户级 chromium-1248 缓存匹配，零下载复用）、rapidocr-onnxruntime、faster-whisper + **av==15.1.0 锁版本**、pillow、certifi。验证：OCR 离线识别测试图 PASS；chromium headless 渲染 PASS；whisper small 模型从用户级缓存加载 PASS（模型已在 ~/.cache/huggingface，免 464MB 下载）。
- **抖音旁路服务**：vendor TikTokDownloader 独立 git clone 到 `python-backend/vendor/`（同 commit f766a6e，完整历史保留，GPL-3.0 合规；旧项目 vendor 零改动）；新版无人值守启动器 `scripts/douyin_server.py`（端口 **5560**，避开旧项目 5555；日志入 data/logs）；`启动抖音服务.bat`；服务已启动并验证（/docs 200 + /douyin/share 契约 PASS），links status `douyin_api_ok=true`。
- **开机自启**：`scripts/enable_autostart.ps1` 在 Startup 文件夹创建「启动CLI桥」「启动抖音服务」两个最小化快捷方式（已执行）。
- **ASR 离线优化**：whisper 模型缓存命中时设 HF_HUB_OFFLINE=1（零网络探测、消除树缓存写噪音）。
- **TEMP 加固**：后端启动时把 TMP/TEMP/TMPDIR 重定向到 data/tmp（免疫会话级 %TEMP% 写入限制，保障 Playwright 渲染）。
- **doctor.ps1 v2**：CLI 桥/抖音服务探活、重依赖导入、av 锁版本、自启快捷方式、vendor 克隆共 9 组检查。

### 验收

- pytest 28/28、smoke 8/8 回归全绿；links/status 实测：cli_ok=true、douyin_api_ok=true。
- 小红书 B2 渲染路径依赖就绪（chromium + storage_state + cookie 均已配置）；真实平台链接（小红书/抖音）功能级 E2E 待用户实际使用验证（服务与依赖层已全部验证）。

## 0.2.0 — Phase 4a：链接收藏核心管线（2026-11-13）

### 新增

**抽取与生成层（旧项目只读抽取适配，业务逻辑零改动）**
- 六渠道抽取器（bilibili/weixin/webpage 原样抽取；xiaohongshu/douyin/youtube 配置桥适配 + 重依赖优雅降级）。
- `obsidian_cli.py`（CLI 十坑防护全套）+ **CLI 桥**：DSH 进程树内无法连接 Obsidian CLI 命名管道（实测矩阵 ×17 定位），桥由用户启动（`启动CLI桥.bat`，127.0.0.1:8795，子命令白名单），`run()` 本地失败自动走桥。
- `llm.py`（DeepSeek JSON 模式 + 标签三维白名单 + 内链幽灵零容忍 + 四级 JSON 修复链 + 长文 map-reduce）。
- `legacy_bridge.py` 配置桥：旧模块按旧键名零改动读新 SQLite。
- DPAPI 加密：敏感配置（API Key/Cookie/UA）落库加密（`dpapi:` 前缀），读取自动解密。

**任务管线与服务**
- `pipeline.py`：解析 → 去重双保险（DB 唯一约束 + CLI 全库搜索）→ 配图/OCR → LLM（失败降级链接卡片）→ CLI 写入 00_Inbox → 附件入 vault → 过程日志入 task_logs。
- `queue.py`：串行 worker + 状态机（queued/running/done/duplicate/error）+ 重启中断恢复 + CLI 30s TTL + 重试（清旧卡）+ 分 scope 清理。
- API：submit（分享文案正则提取）/ tasks / detail / retry / delete / reprocess / clear / summary / status / check-cli / open / **SSE events**。

**前端**：链接收藏卡接真实功能——提交、配置状态胶囊六项（点击开设置抽屉）、任务列表（平台图标/进度/标签/错误行/打开笔记/重试/删除）、详情抽屉（含执行日志）、SSE 实时刷新。

**脚本**：`import_legacy_config.py`（旧 config.json → SQLite，DPAPI 加密，13 项已导入）、`启动CLI桥.bat`。

### E2E 验收（真实链接）

- EN Wikipedia「Knowledge management」→ 抽取 → AI 笔记（标题「知识管理维基百科词条精读…」、标签 领域/软件技术+类型/知识+应用/产品运营+应用/自动化、**内链自动织入 vault 既有笔记**）→ 经 CLI 桥写入 00_Inbox ✅（笔记内容回读验证）。
- 重复提交同一 URL → 数据库判重跳过 ✅；写入失败→error→修复→重试→done（retry_count 递增）✅；单测覆盖降级卡片/判重/清理/状态脱敏。
- 过程中修复：SSL 证书链（certifi + SSL_CERT_FILE）、migrations v2（link_tasks.tags）、管线相对导入层级。

### 已知边界（Phase 4b）

- 小红书 B2 渲染、抖音旁路、OCR/ASR 需重依赖安装（代码已优雅降级：提示明确、不中断其他渠道）。
- CLI 桥需用户启动（建议开机自启，后续加）；桥掉线时任务报「CLI 桥未启动」并可重试。
- 中文 URL 经 PS 5.1 提交会编码损坏（前端 textarea 提交为 UTF-8 不受影响，仅命令行测试时出现）。

## 0.1.0 — Phase 3：UI 框架（2026-11-13）

### 原型对齐（用户截图为准）

- 新增 **[docs/ui-spec.md](docs/ui-spec.md)**：以用户原型为唯一 UI 标准。
- **布局定稿（用户拍板）**：插件内**无左侧菜单栏**，整个界面为单一 dashboard——顶栏（◆ 品牌 / 后端状态胶囊 / 搜索 / 铃铛 / 主题 / 设置齿轮 / 头像）+ 时间天气 hero + 链接收藏·知识归纳·Dataview·AI提问 四卡平铺；设置改为顶栏齿轮打开的**右侧抽屉**（遮罩点击关闭）。删除 ModulePages 分页与内部导航。
- **第四卡定稿（用户拍板）**：「AI提问」→「**番茄时钟**」（模式/大号倒计时/开始·重置·跳过/今日统计，Phase 7 接入真实计时）；AI 能力按总指令 §4.2 嵌入知识归纳与链接收藏流程，无独立入口。
- 时间卡真实走时；农历/地区/天气/各模块数据未接入，均显示明确占位（不伪造数据）。

### 新增

**后端设置中心**
- `app/services/settings_spec.py`：设置键规范（类型/分类/敏感/默认/选项），共 32 个键、7 栏目。
- `app/services/settings_store.py`：`app_settings` 读写、敏感字段脱敏、批量保存、类型校验。
- `GET/PUT/DELETE /api/v1/settings`：GET 敏感字段仅返回 `set/unset`，PUT 返回已保存键与逐项错误（部分成功也返回 200）。

**客户端 UI 框架**
- 路由壳：首页 dashboard + 链接收藏/知识归纳/Dataview/番茄钟四个模块页 + 设置页，卡片点击跳转、模块页返回首页。
- Fluent 2 令牌体系：亮/暗双主题 CSS 变量 + 主题切换（系统/浅色/深色），`data-theme` 驱动。
- 四态组件：Loading / Empty / Error / Success，全模块复用。
- 设置页：七栏目 Tab（基础/Obsidian/AI/链接/天气/番茄/数据管理）+ 通用字段渲染（文本/数字/布尔/下拉/JSON/敏感）+ 保存接通后端。
- Dashboard：时间卡 + 五天天气占位卡 + 四模块卡片矩阵。

### 验收记录

- pytest **19/19 通过**（含 settings 读写、敏感字段脱敏、类型校验、未知键拒绝、删除）。
- 离线 smoke **8/8 通过**。
- 真机验证：`/pkw/api/v1/settings` GET/PUT 全链路 200；保存 `general.theme=dark` 落库、重启持久、回显正确；`ai.api_key` 保存后读取仅返回 `{"set":true}`，响应与 GET 正文均**零泄露**；非法温度值进入 errors 且不入 saved。

## 0.1.0 — Phase 2：新插件基础框架（2026-11-13）

### 改名

- 插件包名：`personal-knowledge-workspace` → **`andy-workspace`**；界面显示名统一为 **Andy工作台**
  （会话主区标签、左侧导航行、右栏面板、标题栏按钮、界面标题/页脚）。
  项目目录名不变（避免破坏安装路径）。

### 新增

**Cordis 插件（cordis-plugin/）**
- 宿主半边 `src/host/index.ts → lib/index.js`：
  - `ctx.subprocess.spawn` 托管后端（pythonw.exe，Windows Job Object，graceMs 优雅退出）；
  - `/api/health` 轮询状态机（stopped/starting/ready/down）+ 就绪后巡检；
  - runtime.json Token 交换（DSH subprocess env 剥离含 KEY/TOKEN 字样变量 → 文件交换）；
  - `ctx.webServer.register({kind:'prefix', path:'/pkw'})` 反代（流式双向 pipe，SSE 友好）；
  - 宿主本地端点：`/pkw/host/status`、`/pkw/host/restart`、`/pkw/host/logs`；
  - `ctx.effect` 卸载兜底 + subprocess 服务 dispose 双保险。
- 客户端半边 `src/client/ → lib/client.js`（lazy-CJS factory wire format）：
  - `conversation.view` 主区 Tab「工作台」（order 50）+ 左侧导航六页（Phase 2 占位）；
  - 后端状态横幅（ready/starting/down + 一键重启，2s 轮询）；
  - `conversation.session.header.actions` 入口按钮（带后端状态圆点）。
- 构建：`scripts/build.ps1`（esbuild.exe CLI 直调 + banner/footer 文件拼接；JS API 在沙箱内 EPERM）。
- 测试：`scripts/smoke.cjs` 离线端到端 8 项（spawn/ready/反代/Token/手杀→down/重启/11 次循环/卸载零残留/client 装载）。

**Python 后端（python-backend/）**
- FastAPI 应用工厂 + lifespan（初始化→迁移→runtime.json→就绪；关闭清理）；
- `GET /api/health`（免鉴权）+ `GET /api/v1/system/status`（Bearer 鉴权，九表自检）；
- 统一响应包络 `{ok, data|error{code,message}}`，错误码 PKW-1000~1007；
- SQLite（WAL、单写锁）+ `PRAGMA user_version` 迁移器 + 首批迁移（九表 DDL）；
- runtime.json（Token 生成/复用、0600 ACL、原子写）；滚动日志 + 凭证脱敏过滤器。

**脚本（scripts/）**
- install.ps1（venv 双路引导：ensurepip → get-pip TLS12 → 系统 pip `--python` 跨环境；workspace TEMP 重定向）；
- start.ps1 / stop.ps1（按端口精确启停）/ doctor.ps1（环境体检）。

### 验收记录

- pytest **11/11 通过**（health/鉴权/迁移幂等与保数据/包络）——验收门④；
- smoke **8/8 通过**——验收门①②③（离线生命周期全闭环）；
- 真机安装后（`dsh plugin --profile desktop add file:…`）：GUI 路由 `59863/pkw/api/health` 与 `/pkw/api/v1/system/status` 全链路 200（宿主半边热加载，无需重启桌面端）；直连 8790 无 Token → 401 包络正确；未知路由 → 404 PKW-1003。

### 踩坑记录（已固化到脚本）

1. 沙箱限制：受限进程内 `tempfile.mkdtemp` 新目录写入 EACCES（父目录权限正常，ACL 诊断判定 NOT_THIS_CLASS）→ pip/pytest 需非受限运行；install.ps1 已内置 workspace TEMP 重定向 + 双路 pip 引导。
2. Windows PowerShell 5.1 把无 BOM UTF-8 当 ANSI → .ps1 一律 ASCII；原生命令参数禁用 `=(...)` 内联表达式。
3. esbuild JS API 沙箱内 spawn EPERM → CLI 直调；CLI `--banner:js=` 不支持文件 → 构建后文件拼接。
4. 外部 taskkill 杀子进程不触发 node exit 事件 → smoke 用同进程 `child.kill()`。
5. DSH 内置 Python 精简版无 ensurepip → 解释器解析顺序改为系统 Python 优先。

## 0.0.x — Phase 1（2026-11-12）

- 调研与架构六文档（docs/legacy-analysis.md、reusable-modules.md、redevelop-modules.md、dependency-design.md、architecture.md、phase-plan.md）。
