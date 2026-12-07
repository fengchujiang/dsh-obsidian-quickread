# design.md — Andy工作台 · 设计规范（Fluent 2）

> **地位**：本文件是 Andy工作台全部界面工作的**唯一视觉与交互标准**，与 AGENTS.md 的文档同步铁律同级生效。
> 任何 UI 改动（新增组件、调样式、改交互）**必须先对照本规范**；规范未覆盖的场景**先补充本文件再写代码**。
>
> **设计依据**：Microsoft Fluent 2 Design System（https://fluent2.microsoft.design/），
> 针对「本地知识管理工具、中文界面、深色/浅色双主题」做场景化裁剪。
> 组件令牌实现于 `cordis-plugin/src/client/styles.css` 的 `:root` / `[data-theme="dark"]`。

---

## 一、设计原则（Fluent 2 五原则 → 本项目落地）

| Fluent 2 原则 | 本项目落地 |
|---|---|
| **Focused 聚焦** | 单页 dashboard，四卡平铺；无侧栏、无分页；每张卡只做一件事，状态徽章先行、正文层级递减 |
| **Forgiving 宽容** | 失败必有明确状态与重试入口（无死胡同）；表单可空填=用默认；Escape/点击遮罩可关闭抽屉与浮层 |
| **Fast 快** | 客户端零构建产物直出；轮询仅在任务进行中高频，闲时降频；动效 ≤200ms 不阻塞输入 |
| **Aligned 对齐** | 全部间距走 4px 网格；左对齐为主的阅读动线；标题—副标题—正文三级排版 |
| **Inviting 友好** | 圆角卡片 + 适度留白 + 双主题；空状态用图标+引导文案而非空白；**天气 hero 用纯 CSS 动画营造氛围**（0.16.0） |

### 1.1 三条跨组件铁律

1. **同层级必须完全一致**：按钮/输入/徽章在同一语义层级下，padding、字号、行高、圆角、颜色
   必须相同。**严禁在具体卡片内用后代选择器改基础组件尺寸**（曾因此让「开始整理」比「开始处理」小一号）。
2. **浮层必须脱离滚动容器**：`.pkw-app` 是唯一页面滚动容器，任何浮层/抽屉/弹窗若需覆盖整页，
   必须 `createPortal` 到 `document.body` 或用 `position: fixed` 挂 body；
   Portal 时必须补 `.pkw-root` + `data-theme`，并**避让宿主窗口标题栏**（`--pkw-host-top`）。
3. **动画必须有降级路径**：全部 `@keyframes` 动画在 `prefers-reduced-motion: reduce` 下静止；
   动画层不得遮挡文字（`pointer-events: none` + 文字背衬）。

## 二、Design Tokens（唯一硬编码位置：`:root` / `[data-theme="dark"]`）

**铁律：颜色、字号、间距、圆角、阴影、时长一律引用 CSS 变量，业务样式禁止出现魔法数。**

### 2.1 色彩（浅色为默认，深色跟随 `data-theme`）

| Token | 浅色 | 深色 | 用途 |
|---|---|---|---|
| `--pkw-page-bg` | 浅蓝渐变 `#eef3fb → #f7faff → #e7effb` | 深色渐变 | 页面底色（elevation 0） |
| `--pkw-surface` | `#ffffff` | `#1e222c` | 卡片 / 抽屉 / 输入框表面（elevation 1） |
| `--pkw-surface-2` | `#f6f9fe` | `#1a1e27` | 卡片内嵌区块（elevation 0.5） |
| `--pkw-border` | `#e4eaf3` | `#343a49` | 1px 分隔/描边 |
| `--pkw-border-strong` | `#cfd8e6` | `#444c60` | 控件描边、虚线条 |
| `--pkw-text` | `#1f2329` | `#f2f4f8` | 主文本（标题、正文） |
| `--pkw-text-2` | `#5f6672` | `#b8bfcc` | 次文本（说明、标签） |
| `--pkw-text-3` | `#8f96a3` | `#8b93a5` | 弱文本（占位、meta） |
| `--pkw-accent` | `#3b82f6` | `#479ef5` | 强调色（主按钮、选中态、链接） |
| `--pkw-accent-strong` | `#2563eb` | `#6db7f7` | 强调色悬停/激活文字 |
| `--pkw-accent-bg` | `rgba(59,130,246,.10)` | `rgba(71,158,245,.14)` | 强调色浅底（选中背景、chip 底） |
| `--pkw-success` / `-bg` | `#2e9e5b` / 12% 底 | `#6ccb5f` / 14% 底 | 成功、已就绪 |
| `--pkw-warning` / `-bg` | `#d99a1a` / 12% 底 | `#f5c232` / 14% 底 | 需注意、重复、降级卡片 |
| `--pkw-danger` / `-bg` | `#d64550` / 10% 底 | `#ff7b72` / 12% 底 | 失败、破坏性操作 |
| `--pkw-shadow` | `0 2px 12px rgba(31,60,120,.06)` | `0 2px 12px rgba(0,0,0,.25)` | 卡片阴影（elevation 1） |
| `--pkw-shadow-lg` | `0 8px 24px rgba(31,60,120,.10)` | `0 8px 24px rgba(0,0,0,.35)` | 浮层/抽屉（elevation 2） |

**语义色使用场景**：success=完成/凭证就绪；warning=重复/降级卡片/需注意；danger=失败/破坏性 hover；
accent=进行中/主按钮/焦点/选中态。

### 2.2 字体与字号（Segoe UI 中文适配 ramp）

| Token / 层级 | 规格 | 用途 |
|---|---|---|
| 字体栈 `--pkw-font` | `"Segoe UI Variable Text", "Segoe UI", "Microsoft YaHei UI", "Microsoft YaHei", -apple-system, "PingFang SC", sans-serif` | 全局（`:root` 统一设置） |
| **Display** | 44–48px / 300 / `tabular-nums` / `letter-spacing:-0.02em` | 时间 hero 大时钟（**实际 48px**）、番茄倒计时 |
| **Display Sub** | 27px / 300 / `tabular-nums` | 时间 hero 的秒（`--pkw-hero-time-sec`） |
| **Title 1** | 20px / 700 / `-0.01em` | 顶栏品牌名 |
| **Title 2** | 19–20px / 700 | 页面标题、抽屉内设置页标题 |
| **Title 3** | 15px / 700 | 卡片标题（`h2`） |
| **Hero Date** | 16px / 400 | 时间 hero 右侧「日期+星期+农历」（**0.16.0 由 12px 放大**） |
| **Hero Weather** | 14px / 400–600 | 天气 hero 的日期与描述（**0.16.0 由 10.5px 放大**） |
| **Hero Temp** | 13px / 400 | 天气 hero 的温度 |
| **Icon LG** | 16px / 400 | 品牌方块内符号、卡片图标（`.pkw-card-icon` 内 SVG 18px，容器字号 16px） |
| **Icon XL** | 24–26px / 400 | 空状态图标（`.pkw-empty-icon` / `.pkw-state-icon`）、天气图标 |
| **Subtitle** | 13px / 600 | 区块标题、字段标签强调 |
| **Body** | 14px / 400 / line-height 1.5 | 全局正文基准（`.pkw-app` font-size） |
| **Body Strong** | 12.5px / 600 | 列表主行标题、预览标题 |
| **Caption** | 12.5px / 400 | 表单控件、说明文字 |
| **Small** | 11.5px / 400 | 徽章、meta、辅助说明、chip |
| **Micro** | 10.5–11px / 400–600 | 顶栏副标题、极弱信息、phase 标签 |
| 等宽 | `Consolas, "Courier New", monospace` | Markdown 预览、路径、日志 |

**规则**：
- 字号只允许取自本表；新增层级必须先在表中登记。
- 数字（时钟、倒计时、计数）必须加 `font-variant-numeric: tabular-nums` 防跳动。
- 中文与拉丁混排统一走 `--pkw-font`，禁止局部覆盖字体族。
- 品牌渐变/头像渐变/时间 hero 渐变/白字前景等固定组合已登记为 token
  （`--pkw-brand-grad`、`--pkw-brand-shadow`、`--pkw-avatar-grad`、`--pkw-hero-grad`、`--pkw-on-accent`），
  业务样式**禁止**再写裸色值。

### 2.3 间距、圆角、阴影、动效

- **间距**：4px 网格 —— 4 / 8 / 12 / 16 / 20 / 24 / 32。卡片内边距 16–18px；页面左右 26px；卡片间距 16px。
- **圆角**：控件 `--pkw-radius-s: 10px`；卡片/抽屉 `--pkw-radius: 16px`；徽章/chip `--pkw-radius-pill: 999px`。
- **阴影**：卡片 `--pkw-shadow`；浮层/抽屉 `--pkw-shadow-lg`；深色主题阴影克制，层级主要靠表面色阶 + 1px 描边。
- **动效**：反馈 120ms、进场/浮层 200ms；曲线 `cubic-bezier(.33,0,.15,1)`（Fluent decelerate）；
  必须响应 `prefers-reduced-motion: reduce`（全局禁用动画）。
- **状态反馈只改背景色/描边色，不缩放、不位移。**

## 三、布局规范

```text
┌──────────────────────────────────────────────────────────────────────┐
│ 顶栏（sticky，z-index:10，padding: 16px 26px 8px）                     │
│ [☀ Andy工作台 / 个人生产力与知识管理]                                   │
│        [●状态][🔍搜索][🔔][🌓][⚙设置][头像]                            │
├──────────────────────────────────────────────────────────────────────┤
│ 内容区（.pkw-app 唯一滚动容器，padding: 4px 20px 20px，最大宽 1320px）  │
│  ┌──────────────────────────┬─────────────────────────────────────┐ │
│  │ 时间 hero（84px 固定高）   │ 天气 hero（84px 固定高，6 天预报）    │ │
│  └──────────────────────────┴─────────────────────────────────────┘ │
│  ┌──────────────────────────┬─────────────────────────────────────┐ │
│  │ 链接收藏                  │ 知识归纳                             │ │
│  ├──────────────────────────┼─────────────────────────────────────┤ │
│  │ Dataview 查询             │ 番茄时钟                             │ │
│  └──────────────────────────┴─────────────────────────────────────┘ │
└──────────────────────────────────────────────────────────────────────┘
设置 = 顶栏右上角 ⚙ → 右侧抽屉（Portal 到 body，避让窗口标题栏）
```

### 3.1 尺寸常量（当前实际值，改动须同步本节）

| 项 | 值 |
|---|---|
| 首页最大宽 | **1320px**（居中） |
| 卡片网格 | 2 列，`gap: 12px`，`align-items: start` |
| Hero 网格 | `minmax(480px,1.25fr)` / `minmax(400px,1.5fr)`，`gap: 14px` |
| **Hero 卡片高度** | **84px**（固定 `height` + `box-sizing:border-box` + 垂直 padding 归零） |
| 卡片内边距 | `12px 14px`，内部 `gap: 8px` |
| 内容区 padding | `4px 20px 20px` |
| 顶栏 padding | `16px 26px 8px`（上下不对称，按钮对齐以「同排对齐」判定，非盒子居中） |

> ⚠️ Hero 用 `min-height: 84px` 会被内容撑到 106px 且两卡不等高 —— **必须用固定 `height`**。

### 3.2 断点

- 窄窗口（≤1100px）网格降为单列；≤820px 搜索框压缩。**任何断点下都不得横向溢出。**
- 16:9 桌面优先；不得为适配而挤压控件或产生内容截断。

### 滚动策略（强制）

**整页滚动 + 顶栏吸附**，不依赖宿主容器给出确定高度：

| 元素 | 规则 |
|---|---|
| `.pkw-app`（根） | `overflow-y: auto`；`overflow-x: hidden`；`overscroll-behavior: contain`；`min-height: 0`。**这是唯一的页面级滚动容器。** |
| `.pkw-topbar` | `position: sticky; top: 0; z-index: 10` + 背景 `--pkw-page-bg` + `backdrop-filter: blur(8px)`，滚动时保持可见 |
| `.pkw-content` | `flex: 1 1 auto; min-height: 0`；**不设 `overflow`**（不自建滚动容器） |
| 卡片 `.pkw-card` | **禁止 `overflow: hidden`**（会裁切撑高后的内容，导致下方卡片被半隐藏） |
| 卡内长列表（任务列表/查询表） | 允许自身 `max-height` + `overflow-y: auto`，但必须加 `overscroll-behavior: contain`（滚到底不把滚轮传给页面） |

**反例**：给 `.pkw-app` 设 `overflow: hidden` 而依赖 `height:100%`——父级高度为 auto 时该值失效，
内容溢出被裁切且无滚动条，表现为「下方卡片被半隐藏、无法操作」。

**宿主高度绑定（必须）**：`height:100%` 在宿主容器高度为 auto 时会解析成 auto；
**`parent.clientHeight` 在父级 auto 时返回的是内容高度（不是可视高度）**，用它设高度等于把高度设成内容高度，
永远不产生溢出、也就永远没有滚动条（本项目两次踩坑）。

正确做法（`WorkspaceShell` 的 `useHostHeight()`）：

```ts
const rect = el.getBoundingClientRect()
const viewport = document.documentElement.clientHeight || window.innerHeight
const available = Math.max(240, viewport - rect.top - 8)   // 以视口为基准
el.style.height = Math.min(available, parentUsable) + 'px' // 父级有更小可视高时取小者

// 0.18.4：同时把顶部偏移导出为 CSS 变量，供 Portal 浮层避让窗口标题栏
document.documentElement.style.setProperty('--pkw-host-top', Math.max(0, Math.round(rect.top)) + 'px')
```

- 必须监听 `ResizeObserver`（documentElement + 父级）+ `window resize`，并在 80/300/800ms 各重测一次
  （宿主 Tab 切换、侧栏展开、抽屉打开都会改变布局）。
- CSS 侧必须有兜底：`.pkw-app { max-height: 100vh; overflow-y: auto }`，即使 JS 失效也能滚动。
- **`--pkw-host-top` 是浮层定位的唯一定位基准**：任何 Portal 到 body 的浮层都必须以它为顶边
  （`top: calc(var(--pkw-host-top, 0px) + 8px)`），否则会顶进 Electron 窗口标题栏区域。

## 四、组件规范

### 4.1 按钮 `Button`

**四层级体系（唯一标准，所有卡片必须遵守）**

同一层级 = **完全相同的 padding / 字号 / 行高 / 圆角 / 颜色 / 图标尺寸**。
**禁止在任何卡片内用后代选择器改 `.pkw-btn` 的 `padding` / `font-size`**
（历史教训：`.pkw-know-toolbar` 与 `.pkw-know-job-ops` 各自压缩，
导致「开始整理」比「开始处理」小一号，同一层级外观不一致）。

| 层级 | class | padding | 字号 | 高度 | 圆角 | 用途 |
|---|---|---|---|---|---|---|
| **L1 主按钮** | `.pkw-btn.primary` | `7px 14px` | **12.5px / 500** | **34px** | 10px | 每个卡片**至多一个**「提交 / 开始」类主动作 |
| **L2 次按钮** | `.pkw-btn.subtle` | `7px 14px` | **12.5px / 400** | 34px | 10px | 与主按钮同排的辅助动作（较少用，多与 `.sm` 组合） |
| **L3 小号** | `.pkw-btn.sm` | `5px 10px` | **12px** | **29px** | 10px | 卡片头操作、工具栏、条件行、「查看全部」 |
| **L4 行内最小** | `.pkw-btn.xs` | `3px 9px` | **11.5px** | **24px** | 10px | 任务行内操作（打开/重试/删除/取消） |

**语义修饰（可与任意层级组合）**

| 修饰 | class | 效果 |
|---|---|---|
| 主色 | `.primary` | `--pkw-accent` 实底 + `--pkw-on-accent` 字；hover → `--pkw-accent-strong`（边框同步） |
| 次要 | `.subtle` | 透明底 + 1px `--pkw-border`；hover → `--pkw-accent-bg` 底 + accent 边框 + accent-strong 字 |
| 破坏性 | `.danger` | 与 `.subtle` 组合；hover → `--pkw-danger-bg` 底 + `--pkw-danger` 边框与字 |
| 禁用 | `:disabled` | `opacity: .55`；`cursor: not-allowed` |

**图标规范**

- 按钮内图标统一 **14×14**（`.sm` / `.xs` 内为 **13×13**），由 CSS `.pkw-btn > svg` 统一控制，
  **组件内不得写死宽高**；
- 图标与文字间距 **6px**（`.sm`/`.xs` 为 5px / 4px）；
- 图标一律 `currentColor`（主按钮上自动为白、次按钮上自动随文字色），
  **不得给按钮内图标单独设颜色**；
- **按钮内禁止使用 emoji 或文本字符充当图标**（`📄` / `▶` / `⚡` 等）——
  必须用 `icons.tsx` 的 `currentColor` SVG，否则不同按钮图标大小/基线/颜色必然不一致；
- 纯图标按钮（如复制）必须带 `title`，宽度靠 padding 自然撑开。

**L1 主按钮图标选用（语义对应）**

| 按钮 | 图标 | 语义 |
|---|---|---|
| 链接收藏「开始处理」 | `PlusIcon` | 新增/提交 |
| 知识归纳「开始整理」 | `SparkleIcon` | AI 生成/整理 |
| Dataview「生成查询笔记」 | `FileIcon` | 生成笔记文件 |
| 番茄钟「开始/继续」 | `PlayIcon` | 播放/开始 |
| 番茄钟「暂停」 | `PauseIcon` | 暂停 |

> 四个 L1 主按钮必须**同时具备图标**——缺一个就破坏一致性（0.18.1 之前的实际状态）。

**通用约束**

- `white-space: nowrap`（按钮文字永不换行）；
- `transition: background-color / border-color / color 0.15s ease`；
- `border-radius` 四层级统一 10px（`--pkw-radius-s`）；
- 破坏性动作（清空/删除/重置）必须加 `.danger`，不得只用红色文字。

**各卡片实际分层（对照表）**

| 卡片 | L1 主按钮 | L2/L3 | L4 行内 |
|---|---|---|---|
| 链接收藏 | 「开始处理」`.primary` | 卡片头「清理已完成」`.subtle.sm.danger` /「设置」`.subtle.sm` /「⚡手动启动」`.primary.sm` | 「打开」「重试」「复制」`.subtle.xs`；「删除」`.subtle.xs.danger` |
| 知识归纳 | 「开始整理」`.primary` | 工具栏「选择笔记/今天/7天/30天」`.subtle.sm`；「查看全部」`.subtle.sm` | 「取消」「重试」`.subtle.xs` |
| Dataview | 「生成查询笔记」`.primary` | 「删除此条件」「添加条件」`.subtle.sm` | — |
| 番茄钟 | 「开始/继续/暂停」`.primary` | 「跳过」`.subtle.sm`；「重置」`.subtle.sm.danger`；「设置」`.subtle.sm` | — |
| 弹窗（笔记选择） | 「确认选择」`.primary` | 「全选当前」「清空」`.subtle.sm` | — |

> **注意**：卡片头里的「⚡手动启动」是 `.primary.sm`——它是**卡片头区域**的主色动作，
> 与卡片主体 L1 主按钮（`.primary` 无 `.sm`）**不同层级**，因此尺寸不同是正确的。

**图标按钮 `.pkw-iconbtn`**：34×34 圆形；1px 描边；hover → accent 底；`.active` = 选中态。

### 4.2 分段控件 `SegmentedControl`（**AND / OR 等互斥选择必须用此组件**）

这是全插件**唯一的互斥分段选择**标准，任何地方（条件关系、排序、时间范围切换等）**一律使用同一实现**，
禁止另造一套：

```html
<div class="pkw-seg">
  <button type="button" class="active">AND（全部满足）</button>
  <button type="button">OR（任一满足）</button>
</div>
```

**规格（Fluent 2 Segmented / TabList 裁剪）**：

| 属性 | 值 |
|---|---|
| 容器 | `display:inline-flex`；`border:1px solid var(--pkw-border)`；`border-radius: var(--pkw-radius-s)`；`overflow:hidden`；背景 `--pkw-surface` |
| 分段（`span` 与 `button` **必须同样式**） | padding `6px 14px`；字号 **12px**；字重 400；`color: var(--pkw-text-2)`；背景透明；无边框；`cursor:pointer`；`font:inherit`；`line-height:1.5` |
| hover（未选中） | 背景 `rgba(127,127,127,.08)`；文字 `--pkw-text` |
| 选中 `.active` | 背景 `--pkw-accent-bg`；文字 `--pkw-accent-strong`；字重 **600** |
| 分隔 | 相邻分段之间 1px `--pkw-border` 竖线（用 `+ button, + span` 的 `border-left`） |
| 焦点 | `:focus-visible` → `outline: 2px solid var(--pkw-accent); outline-offset: -2px` |
| 禁用 | `opacity:.6`；`cursor:not-allowed` |
| 高度 | 与同排 `input`/`select` 视觉等高（约 28–30px） |

**要求**：分段控件内**不得**出现额外外边距、圆角、阴影或不同字号——它必须与相邻的表单控件同一视觉重量。

### 4.3 输入框 / 文本域 `Input` `Textarea`

- 背景 `--pkw-surface-2`；1px `--pkw-border`；`border-radius: 10px`；padding 10px 12px；字号 12.5px。
- focus = 描边转 `--pkw-accent` + 2px `--pkw-accent-bg` 外环；无发光。
- 下拉 `select` 与输入框同规格（`.pkw-input`）。
- 禁用：`opacity:.85`，保留可读性。

### 4.4 卡片 `Card`

- 表面 `--pkw-surface` + 1px `--pkw-border` + `--pkw-radius`(16px) + `--pkw-shadow`；padding **12px 14px**。
- 卡头：图标（accent 色）+ `Title 3`(15px/700) 标题 + 右侧动作区（`margin-left:auto`）。
- 卡片内部区块（预览/构建器）用 `--pkw-surface-2` + 10px 圆角 + 1px 边框。
- **卡片禁止 `overflow:hidden`**（会裁切撑高内容导致下方卡片被半隐藏）。

### 4.5 徽章 / 标签 `Badge` `Chip`

- **状态胶囊 `.pkw-tst`**：pill 圆角；padding 3px 10px；11.5px；五态：
  `ok`=success 底/字、`warn`=warning、`err`=danger、`unset`=中性灰、`run`=accent（进行中）。
- **配置胶囊 `.pkw-cfgchip`**：与 `.pkw-tst` 同规格但**可点击**，点击直达设置对应栏目
  （语义化快捷入口，非重复设置按钮）。
- **chip `.pkw-chip`**：pill；11.5px；accent 浅底 + accent 文字；可点击版 `.pkw-chip-btn` hover 描边，
  选中版 `.pkw-chip-btn.sel` = accent 实底 + 白字。
- **phase 标签 `.pkw-phase-tag`**：10.5px；accent 浅底。

### 4.6 抽屉 `Drawer`（设置）

**结构**：遮罩 + 右侧面板 + sticky 页头（返回/标题/保存）+ 七栏目分段 + 动态字段区。

**规格**：
- 遮罩 `rgba(10,14,22,.45)`；面板宽 `min(680px, 94vw)`；`--pkw-surface` + 左侧 1px 描边 + `--pkw-shadow-lg`。
- 面板顶部圆角 `--pkw-radius-s`；页头 `position: sticky; top: 0` + 底部 1px 分隔（保证按钮始终可点）。
- 关闭三通道：点遮罩 / 「← 返回」按钮 / Esc。

**挂载与定位（强制，0.18.3/0.18.4 踩坑）**：

| 约束 | 实现 | 原因 |
|---|---|---|
| 必须 Portal | `createPortal(..., document.body)` | `.pkw-app` 是滚动容器，渲染在内部时页面滚动后抽屉顶部被滚出可视区 |
| 必须带变量作用域 | `className="pkw-root pkw-drawer-host"` + `data-theme={resolved}` | `--pkw-*` 定义在 `.pkw-root` 上，不补则颜色/圆角/阴影全丢 |
| 宿主不拦截点击 | `.pkw-drawer-host { pointer-events: none }` + `.pkw-drawer-mask { pointer-events: auto }` | 否则透明宿主会挡住整页 |
| **顶边避让窗口标题栏** | `top: calc(var(--pkw-host-top, 0px) + 8px)` | 用 `inset:0` 会顶到 Electron 窗口 y=0，右上角按钮被宿主「— □ ✕」窗口控件压住 |
| 遮罩定位 | `.pkw-drawer-mask { position: absolute; inset: 0 }` | 相对 host 而非视口，与顶边偏移联动 |

`--pkw-host-top` 由 `useHostHeight()` 在运行时写入 `document.documentElement`
（值 = 插件根节点 `getBoundingClientRect().top`）。

### 4.7 状态四态 `Loading` / `Empty` / `Error` / `Success`

- 统一 `.pkw-state` 容器（`--pkw-surface` + 16px 圆角 + 20px 内边距 + 居中）。
- Loading：16px spinner（`--pkw-border-strong` 底 + accent 顶弧，0.8s linear 无限旋转）+ 13px 文案。
- Empty：26px 图标（80% 不透明）+ 13px 标题 + 12px 说明。
- Error：danger 描边 + danger 文字 + 「重试」按钮。
- Success：success 描边 + success 文字。
- **任何数据区块必须有这四态覆盖，禁止裸空白。**

### 4.8 列表行 `ListRow`（任务行、查询结果行）

- 结构：图标/状态徽章（定宽对齐）+ 内容列（主行 12.5px/600、副行 11.5px `--pkw-text-3`）+ 动作区。
- 行背景 `--pkw-surface-2`；1px 描边；10px 圆角；hover 描边转 accent。
- **行内动作按钮一律 `.pkw-btn.subtle.xs`**（L4 层级，3/9px + 11.5px）；破坏性动作用
  `.pkw-btn.subtle.xs.danger`（如「删除」）。

### 4.9 表格 `Table`（Dataview 结果预览）

- 表头 11.5px/600 `--pkw-text-2`，底部 1px 分隔；行 12px `--pkw-text-2`；
- 行 hover = `--pkw-accent-bg`；列宽用 `grid-template-columns` 比例分配，文本 `ellipsis` 单行。

### 4.10 Toast / 内联提示

- 内联提示条 `.pkw-link-notice`：accent 浅底 + 10px 圆角 + 12px 字号，**永不阻断交互**。
- 成功提示用 success 语义色；失败提示用 danger 语义色（`.pkw-know-fail-err`）。

### 4.11 字段帮助图标 `HelpTip`

设置页等表单里，需要「如何获取这个参数」说明的字段一律使用本组件（**禁止另写 tooltip**）：

```html
<div class="pkw-field-label pkw-field-label-help">
  <span>sessdata</span>
  <span class="pkw-help">
    <button type="button" class="pkw-help-btn" aria-label="sessdata 的帮助说明">?</button>
    <span class="pkw-help-tip" role="tooltip">获取：浏览器登录 bilibili.com → F12 …</span>
  </span>
</div>
```

| 属性 | 值 |
|---|---|
| 图标按钮 | 16×16 圆形；1px `--pkw-border-strong`；11px/700 `?`；`cursor: help` |
| 悬停/聚焦/点击 | 三者均触发气泡；按钮 hover 转 accent 实底 + 白字 |
| 气泡容器 | **`position: fixed`**（**必须**，见下方「为什么不能用 absolute」）；`--pkw-surface` 底 + 1px 描边 + `--pkw-radius-s` + `--pkw-shadow-lg`；padding 10px 12px；**12px**/1.6 行高；`max-width: 340px`；`white-space: pre-wrap`（支持多段）；`z-index: 9999`；`pointer-events: none` |
| 定位算法 | 渲染时先 `visibility: hidden` 量高 → 默认放按钮**上方 8px** → 顶部空间不足则**翻到下方** → 垂直/水平均夹紧在视口内（margin 8px） |
| 交互细节 | 滚动（捕获阶段）或窗口 resize 时**自动关闭**，避免气泡与按钮脱节 |
| 可访问性 | `aria-label` + `aria-expanded` + `role="tooltip"`；键盘 Tab 可达并显示 |
| 文案要求 | 写清「去哪里拿 / 拿什么样子 / 常见坑」；凭证类**只讲获取路径，绝不回显值** |

**为什么不能用 `position: absolute`（本项目踩过的坑）**：
设置页位于**滚动抽屉**（`overflow-y: auto`）内部，absolute 气泡会被祖先的 overflow **裁切**，
表现为「教程文字被遮挡」。因此气泡必须是 **fixed 定位 + 挂在 body 上**（或等价的 Portal），
使其脱离所有祖先的 overflow / stacking context。

### 4.12 顶栏「手动启动」按钮 + 结果提示条（0.20.0）

**背景**：工作台默认**不自启任何依赖服务**（Obsidian / CLI 桥 / 抖音解析），
全部由顶栏这个按钮触发。它是**工作台级操作入口**，不是卡片内动作，因此放在顶栏而非卡片里。

#### 按钮

| 属性 | 规格 |
|---|---|
| class | `.pkw-btn.primary.sm.pkw-start-all`（L3 尺寸 + primary 语义） |
| 文案 | `<PlayIcon /> 手动启动`；进行中为 `<PlayIcon /> 启动中…` |
| 位置 | `.pkw-topbar-actions` **第一位**（状态胶囊之前），即顶栏右侧最左 |
| 尺寸 | `font-size: 12px` / `height: 29px` / `radius: 10px`（实测值，等同 L3 规格） |
| 禁用 | `:disabled` 时 `opacity: .55`（启动进行中） |
| title | 「一键启动 Obsidian + CLI 桥 + 抖音解析（静默启动，无需确认）」 |

> **为什么不是 L1**：L1（`.pkw-btn.primary` 默认 7/14px、34px 高）是「每卡至多一个」的
> 提交/开始按钮；顶栏是全局工具区，与同排图标按钮（32px）等高更协调，故用 L3 尺寸 + primary 配色。

#### 结果提示条 `.pkw-startbar`

位于顶栏下方、内容区之上（`margin: 0 20px 8px`），**不遮挡卡片操作**。

| 属性 | 规格 |
|---|---|
| 容器 | flex column；`padding: 8px 34px 8px 12px`；`radius: --pkw-radius-s`；`font-size: 12.5px`；`line-height: 1.5` |
| 成功态 `.ok` | `--pkw-success` 文字 / `--pkw-success-bg` 底 / `--pkw-success` 描边 |
| 失败态 `.err` | `--pkw-danger` 文字 / `--pkw-danger-bg` 底 / `--pkw-danger` 描边 |
| 步骤列表 `.pkw-startbar-steps` | `padding-left: 20px`；`12px`；`--pkw-text-2`；`word-break: break-all`（路径可换行） |
| 关闭按钮 `.pkw-startbar-close` | 绝对定位右上 `top:6px/right:8px`；无边框；`--pkw-text-3`；hover 转 `--pkw-text` |
| 自动收起 | **成功态 6s 自动消失**（`useAutoClear`）；**失败态保留**直到用户关闭或下次操作 |

**语义**：逐服务展示结果（`obsidian` / `cli_bridge` / `douyin` → 中文标签映射在 `services.ts`），
失败时附后端 `repair.steps`，让用户知道**下一步做什么**（对应「操作后没反应」铁律第 ⑦ 条）。

### 4.13 天气动画层 `WeatherAnim`（0.16.0）

**定位**：`.pkw-hero-weather` 内的绝对定位装饰层，纯 CSS `@keyframes` 驱动，**零依赖、无图片**。

**层级与可读性（强制）**：

| 层 | 规格 |
|---|---|
| 动画层 `.pkw-wx` | `position:absolute; inset:0; z-index:1; pointer-events:none;` + `mask: linear-gradient(180deg, …)` 上下淡出 |
| 文字层 `.pkw-weather-row` | `z-index:2` |
| 文字背衬 `.pkw-weather-col::before` | 白色（暗色主题为深色）垂直渐变 + `isolation:isolate`，保证雨雪飘过时文字清晰 |
| 刷新按钮 | `z-index:3` |

**元素规格**：

| 元素 | class | 关键参数 |
|---|---|---|
| 太阳 | `.pkw-wx-sun` | 54–62px 径向渐变；`right:-14px`（卡片右外侧，不遮字）；呼吸 `pkw-wx-pulse` 3.6s |
| 光芒 | `.pkw-wx-rays` | `repeating-conic-gradient` + 径向遮罩；旋转 `pkw-wx-spin` 22s |
| 云 | `.pkw-wx-cloud` | 线性渐变 + 双层 `::before/::after` 圆形；漂移 `pkw-wx-drift` 21–34s |
| 雨丝 | `.pkw-wx-drop` | 2×20px 蓝色渐变 + 光晕；下落 `pkw-wx-fall` 0.95–1.5s |
| 雪花 | `.pkw-wx-flake` | 5–7px 白色 + 双层光晕；`pkw-wx-snowfall` 4–7s，带漂移与缩放 |
| 雾带 | `.pkw-wx-fog` | 160% 宽模糊条；`pkw-wx-fogmove` 往复 alternate |
| 闪光 | `.pkw-wx-flash` | 径向白光；`pkw-wx-lightning` 6.5s 内两次脉冲 |

**按天气类型装配**（`forecast[0].icon`）：

| icon | 元素组合 |
|---|---|
| `clear` / `mainly-clear` | 太阳 + 光芒（+1 淡云） |
| `partly-cloudy` | 太阳 + 光芒 + 2 云 |
| `overcast` / `fog` | 3 云 + 3 雾带 |
| `drizzle` / `rain` | 云 + 26 雨丝 |
| `snow` / `snow-showers` | 云 + 18 雪花 |
| `thunder` | 云 + 雨丝 + 闪光 |

**背景色调**：`.pkw-hero-weather[data-wx="…"]` 按类型微调渐变（晴天暖白、雨天冷蓝、阴天灰白）。

**降级（强制）**：`@media (prefers-reduced-motion: reduce)` 下所有 `.pkw-wx-*` 的
`animation: none !important`，仅保留静态元素与 `opacity: .5`。

## 五、可访问性

- **焦点可见**：全部可交互元素 `:focus-visible` 必须有 2px accent 焦点环；禁止 `outline:none` 裸奔。
- **对比度**：正文 ≥7:1（`--pkw-text` on `--pkw-surface`）；次要文本 ≥4.5:1；语义色仅用于 ≥11.5px 文本。
- **键盘**：全部按钮/输入可 Tab 触达；Esc 关闭浮层/抽屉。
- **动效敏感**：`prefers-reduced-motion: reduce` 下禁用全部动画与过渡。
- **语义标签**：图标按钮必须有 `title` 或 `aria-label`；状态区域用 `role="status"` / `role="alert"`。

## 六、改动流程（新增/修改 UI 必走）

1. 本规范有对应组件 → 直接用 token 与既有 class 实现，**禁止新增硬编码色值/字号/间距**。
2. 规范未覆盖的新组件 → **先在本文件补组件条目**（结构/状态/规格/动效/可访问性），再写代码。
3. 同类交互必须复用既有组件（如互斥选择一律 `.pkw-seg`），**禁止一个界面一套样式**。
4. 改完验证：浅色与深色对比度、focus 环、reduced-motion、四态（加载/空/错误/成功）、窄窗口不溢出。
5. 触发 AGENTS.md 文档同步铁律：本文件与 AGENTS.md / changelog.md / README.md 一起保持最新。

## 七、反例清单（出现即视为缺陷）

- ❌ **同层级按钮外观不一致**：例如「开始整理」用 `.primary.sm` 而「开始处理」用 `.primary`，
  或某卡片用后代选择器压缩 `.pkw-btn` 的 `padding`/`font-size`。
  **同一层级必须 padding/字号/高度/圆角/颜色完全相同**（§4.1 四层级表）。
- ❌ **破坏性动作不加 `.danger`**（如删除/清空/重置只用普通 `.subtle`）。
- ❌ **一个卡片里出现两个 L1 主按钮**（每卡至多一个「提交/开始」主动作；
  卡片头的动作一律降为 `.sm`）。
- ❌ **按钮内用 emoji / 文本字符当图标**（`📄`、`▶`、`⚡`、`📚`）——必须用 `icons.tsx` 的
  `currentColor` SVG，否则图标尺寸/基线/颜色无法统一。
- ❌ **同层级按钮中有一个缺图标**（四个 L1 主按钮必须都带图标）。
- ❌ 同一个互斥选择在不同卡片里长得不一样（字号/圆角/选中态不一致）。
- ❌ 分段控件里的 `button` 没有样式（只给 `span` 写了样式）。
- ❌ 组件字号不在 2.2 的字号表内（如 13.5px、14.5px 混用）。
- ❌ 业务样式里出现 `#3b82f6`、`12.5px` 这类魔法值（应走变量/表内层级）。
- ❌ 深色主题下用硬编码浅色底（如 `background:#fff`）。
- ❌ 数据未接入却渲染假数据；空区块没有任何提示。
