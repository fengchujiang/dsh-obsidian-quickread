import React, { useEffect, useMemo, useState } from 'react'
import { createPortal } from 'react-dom'
import { ThemeContext, resolveTheme, type ThemeMode } from './theme'
import { SettingsPage } from './pages/SettingsPage'
import { HomeView } from './pages/HomeView'
import { StatusChip } from './StatusChip'
import { SearchIcon, BellIcon, GearIcon, SunIcon, PlayIcon } from './icons'
import { useAutoClear, useStartServices } from './services'

function usePrefersDark(): boolean {
  const [dark, setDark] = useState(() =>
    typeof window !== 'undefined' && window.matchMedia
      ? window.matchMedia('(prefers-color-scheme: dark)').matches
      : false,
  )
  useEffect(() => {
    if (!window.matchMedia) return
    const mq = window.matchMedia('(prefers-color-scheme: dark)')
    const onChange = (e: MediaQueryListEvent) => setDark(e.matches)
    mq.addEventListener('change', onChange)
    return () => mq.removeEventListener('change', onChange)
  }, [])
  return dark
}

/**
 * 让根节点高度等于「视口高度 − 自身顶部偏移」，从而在插件内部产生滚动。
 *
 * 为什么不能用 height:100% 或 parent.clientHeight：
 * - 宿主容器高度为 auto 时，CSS `height:100%` 解析为 auto；
 * - 父容器 height:auto 时，parent.clientHeight 返回的是**内容高度**（不是可视高度），
 *   用它设高度等于把高度设成内容高度 → 不产生溢出 → 永远不出现滚动条。
 * 因此必须以视口为基准：available = viewportHeight − rect.top。
 *
 * **关键修正（自我实现死循环）**：不能无条件用「父元素实测高度」来限高。
 * 父元素若是被本元素内容撑开的（height:auto），它的高度就等于内容高度，
 * 于是 `min(视口可用, 内容高度)` 永远等于内容高度 → 根节点永远撑不满视口，
 * 表现为「下方大片空白、背景只覆盖到内容底部」。
 * 只有父元素**显式约束高度**（computed height ≠ auto 且有 max-height 约束）时才采用它。
 */
function useHostHeight(): React.RefObject<HTMLDivElement> {
  const ref = React.useRef<HTMLDivElement>(null)

  React.useEffect(() => {
    const el = ref.current
    if (!el) return

    const apply = () => {
      const rect = el.getBoundingClientRect()
      const viewport = document.documentElement.clientHeight || window.innerHeight
      // 顶部偏移（含宿主可能的外边距/内边距）→ 可用高度
      const available = Math.max(240, Math.floor(viewport - rect.top - 8))

      // 把插件根节点的顶部偏移写入 CSS 变量：
      // 设置抽屉（Portal 到 body）需要以它为顶边，否则会顶到窗口标题栏
      // 右上角的「— □ ✕」窗口控件下面，导致「保存设置」按钮被遮挡。
      const topOffset = Math.max(0, Math.round(rect.top))
      document.documentElement.style.setProperty('--pkw-host-top', topOffset + 'px')

      // 仅当父元素是「显式约束高度」时才用它限高；height:auto 一律忽略（避免死循环）
      let parentLimit = Number.POSITIVE_INFINITY
      const parent = el.parentElement
      if (parent) {
        const pcs = getComputedStyle(parent)
        const constrained = pcs.display !== 'contents'
          && pcs.height !== 'auto'
          && pcs.height !== ''
        if (constrained) {
          const parentH = parent.getBoundingClientRect().height
          if (parentH > 100) parentLimit = Math.floor(parentH)
        }
      }

      el.style.height = Math.min(available, parentLimit) + 'px'
    }

    apply()
    const ro = typeof ResizeObserver !== 'undefined' ? new ResizeObserver(apply) : null
    if (ro) {
      ro.observe(document.documentElement)
      if (el.parentElement) ro.observe(el.parentElement)
    }
    window.addEventListener('resize', apply)
    // 宿主布局变化（Tab 切换 / 侧栏展开 / 抽屉）后重测
    const timers = [80, 300, 800].map((ms) => window.setTimeout(apply, ms))
    return () => {
      timers.forEach((t) => window.clearTimeout(t))
      window.removeEventListener('resize', apply)
      ro?.disconnect()
    }
  }, [])

  return ref
}

/**
 * 工作台主壳：单一 dashboard（无左侧菜单栏）。
 * 布局 = 顶栏（品牌 + 状态 + 搜索 + 铃铛 + 主题 + 设置 + 头像）+ 平铺卡片内容区。
 * 设置经顶栏齿轮打开的右侧抽屉承载。严格对齐 docs/ui-spec.md。
 */
export function WorkspaceShell(_props: Record<string, unknown>) {
  const [settingsOpen, setSettingsOpen] = useState(false)
  const prefersDark = usePrefersDark()
  const [mode, setMode] = useState<ThemeMode>('system')
  const resolved = useMemo(() => resolveTheme(mode, prefersDark), [mode, prefersDark])
  const rootRef = useHostHeight()

  useEffect(() => {
    document.documentElement.setAttribute('data-pkw-theme', resolved)
  }, [resolved])

  // 各模块卡片的「设置」入口：统一打开设置抽屉
  useEffect(() => {
    const onOpenSettings = () => setSettingsOpen(true)
    window.addEventListener('pkw:open-settings', onOpenSettings)
    return () => window.removeEventListener('pkw:open-settings', onOpenSettings)
  }, [])

  const themeCtx = useMemo(() => ({ mode, resolved, setMode }), [mode, resolved])

  // 「手动启动」提升为整个工作台的入口（0.20.0）：
  // 开机默认不启动任何服务，全部由此按钮触发（静默启动，无确认弹窗）。
  const svc = useStartServices()
  useAutoClear(svc.message, svc.kind, svc.clear)

  return (
    <ThemeContext.Provider value={themeCtx}>
      <div className="pkw-root pkw-app" data-theme={resolved} ref={rootRef}>
        <header className="pkw-topbar">
          <div className="pkw-topbar-brand">
            <div className="pkw-brand-logo"><SunIcon size={16} /></div>
            <div className="pkw-topbar-brand-text">
              <h1>Obsidian快读</h1>
              <div className="pkw-topbar-sub">个人生产力与知识管理</div>
            </div>
          </div>
          <div className="pkw-topbar-actions">
            {/* 工作台总入口：手动启动全部依赖服务（Obsidian / CLI 桥 / 抖音解析）。
                开机默认不自启，点此按钮静默启动，无需任何确认。 */}
            <button
              type="button"
              className="pkw-btn primary sm pkw-start-all"
              onClick={() => void svc.start()}
              disabled={svc.starting}
              title="一键启动 Obsidian + CLI 桥 + 抖音解析（静默启动，无需确认）"
            >
              <PlayIcon /> {svc.starting ? '启动中…' : '手动启动'}
            </button>
            <StatusChip />
            <div className="pkw-search-wrap">
              <span className="pkw-search-icon"><SearchIcon /></span>
              <input className="pkw-search" placeholder="搜索功能、标签或笔记" aria-label="搜索" />
            </div>
            <button type="button" className="pkw-iconbtn" title="通知（后续接入）">
              <BellIcon />
            </button>
            <button
              type="button"
              className="pkw-theme-btn"
              title={`主题：${mode === 'system' ? '跟随系统' : mode === 'light' ? '浅色' : '深色'}`}
              onClick={() => setMode(mode === 'system' ? 'light' : mode === 'light' ? 'dark' : 'system')}
            >
              {mode === 'system' ? '🌓' : mode === 'light' ? '☀' : '🌙'}
            </button>
            <button
              type="button"
              className={`pkw-iconbtn${settingsOpen ? ' active' : ''}`}
              title="设置（授权 / Cookie / 目录 / 知识归纳偏好）"
              aria-label="打开设置"
              onClick={() => setSettingsOpen(true)}
            >
              <GearIcon />
            </button>
            <div className="pkw-avatar" title="Andy" />
          </div>
        </header>

        {/* 手动启动结果提示（成功绿 / 失败红），位于顶栏下方，不遮挡内容 */}
        {svc.message ? (
          <div className={`pkw-startbar ${svc.kind}`} role="status">
            <span>{svc.message}</span>
            {svc.result && !svc.result.ok && svc.result.repair?.steps?.length ? (
              <ol className="pkw-startbar-steps">
                {svc.result.repair.steps.map((s, i) => (
                  <li key={i}>{s}</li>
                ))}
              </ol>
            ) : null}
            <button
              type="button"
              className="pkw-startbar-close"
              onClick={svc.clear}
              title="关闭提示"
              aria-label="关闭提示"
            >
              ✕
            </button>
          </div>
        ) : null}

        <main className="pkw-content">
          <HomeView />
        </main>

        {/*
          设置抽屉必须 Portal 到 document.body。
          原因：`.pkw-app` 是页面级滚动容器（overflow-y:auto + scrollbar-gutter:stable），
          若抽屉渲染在它内部，`position:fixed` 会以滚动内容为参照系——
          页面滚动后抽屉顶部（「← 返回」按钮）被滚出可视区、右上角也被顶栏/滚动区裁切，
          表现为「按钮点不到、返回无反应」（用户实测反馈）。
          Portal 到 body 后抽屉真正相对视口定位，与滚动状态无关。
        */}
        {settingsOpen ? createPortal(
          // 必须带上 pkw-root + data-theme：CSS 变量（--pkw-*）定义在 .pkw-root 上，
          // Portal 到 body 后若不补这两个属性，抽屉里所有颜色/圆角/阴影会全部失效。
          <div className="pkw-root pkw-drawer-host" data-theme={resolved}>
            <div className="pkw-drawer-mask" onClick={() => setSettingsOpen(false)} role="presentation">
              <aside className="pkw-drawer" role="dialog" aria-label="设置" onClick={(e) => e.stopPropagation()}>
                <SettingsPage onBack={() => setSettingsOpen(false)} />
              </aside>
            </div>
          </div>,
          document.body,
        ) : null}
      </div>
    </ThemeContext.Provider>
  )
}
