import { injectStyle } from './style'
import { WorkspaceShell } from './Shell'
import { HeaderButton } from './HeaderButton'
import { QuickPanel, QuickIcon } from './QuickPanel'
import styles from './styles.css'

/** 客户端服务：slots（槽位）+ sidebarRightTabs（右栏标签，来自 sidebar-right 包）。 */
export const inject = ['slots', 'sidebarRightTabs']

/** 右栏快捷面板的注册 id/kind/pane key，三者一致。 */
const QUICK_ID = 'pkw-quick'
const QUICK_KIND = 'pkw-quick'

export function apply(ctx) {
  try {
    window.__PKW_CLIENT_APPLIED__ = (window.__PKW_CLIENT_APPLIED__ || 0) + 1
    if (window.console && console.log) console.log("[pkw] client apply, slots =", typeof ctx.slots)
  } catch { /* diagnostics only */ }
  injectStyle(styles)

  // 1. 会话主区整页 Tab「工作台」。
  let disposeTab
  disposeTab = ctx.slots.inject('conversation.view', () =>
    ctx.slots.register(
      {
        name: 'conversation.view',
        id: 'pkw-workspace',
        order: 50,
        label: () => 'Obsidian快读',
      },
      (props) => <WorkspaceShell {...props} />,
    ),
  )
  ctx.effect(
    () => () => {
      disposeTab?.()
    },
    'pkw: workspace tab',
  )

  // 2. 右栏常驻快捷面板（像时钟面板那样随时点开）。
  // 守卫：sidebarRightTabs 服务依赖 package.json 的 dsh.client.inject 声明，
  // 该声明的变更在 GUI 重启后才保证生效——服务缺失时优雅降级，不拖垮整个插件。
  const hasRightSidebar = ctx.sidebarRightTabs && typeof ctx.sidebarRightTabs.register === 'function'
  if (hasRightSidebar) {
    ctx.effect(
      () =>
        ctx.sidebarRightTabs.register({
          id: QUICK_ID,
          kind: QUICK_KIND,
          priority: 'extension',
          title: () => 'Obsidian快读',
          guide: [
            {
              id: QUICK_ID,
              order: 10,
              title: () => 'Obsidian快读',
              description: () => '时间 / 后端状态 / 快捷操作',
              icon: QuickIcon,
            },
          ],
        }),
      'pkw: right tab type',
    )
    ctx.effect(
      () =>
        ctx.slots.inject('sidebar.right.pane.tab', () =>
          ctx.slots.register(
            {
              name: 'sidebar.right.pane.tab',
              key: QUICK_ID,
              inject: (sessionId) => ({ sessionId }),
            },
            (props) => <QuickPanel {...props} />,
          ),
        ),
      'pkw: right pane body',
    )
  } else if (window.console && console.log) {
    console.log('[pkw] sidebarRightTabs unavailable (needs GUI restart for package.json change)')
  }

  // 3. 会话标题旁入口按钮：直接打开右栏快捷面板。
  let disposeHeader
  disposeHeader = ctx.slots.inject('conversation.session.header.actions', () =>
    ctx.slots.register(
      {
        name: 'conversation.session.header.actions',
        id: 'pkw-open-workspace',
        order: 90,
        inject: () => ({
          openQuick: () => {
            if (ctx.sidebarRight && typeof ctx.sidebarRight.openTab === 'function') ctx.sidebarRight.openTab(QUICK_KIND)
          },
        }),
      },
      (props) => <HeaderButton {...props} />,
    ),
  )
  ctx.effect(
    () => () => {
      disposeHeader?.()
    },
    'pkw: header button',
  )

  // 4. 左侧导航常驻入口（插件 / 自动化任务 下方）：sidebar.panellist 行 + main 面板。
  // 参照 dshmarket 的既有实现：注册 main 面板（key=id）与同 id 的侧栏行，
  // 点击行由宿主切换并整页渲染该面板。
  const PANEL_ID = 'pkw-workspace-panel'
  let layoutService: any = null
  // layout 是宿主布局服务：存在时用于在卸载时把选中面板复位，缺失时安全降级。
  if (typeof ctx.inject === 'function') {
    ctx.inject(['layout'], (scoped: any) => {
      layoutService = scoped.layout
    })
  }
  ctx.effect(() => {
    const offPanel = ctx.slots.register(
      {
        name: 'main',
        key: PANEL_ID,
        inject: () => ({}),
      },
      () => (
        <div className="pkw-mainhost">
          <WorkspaceShell />
        </div>
      ),
    )
    const offRow = ctx.slots.register(
      {
        name: 'sidebar.panellist',
        id: PANEL_ID,
        order: 1,
        label: () => 'Obsidian快读',
      },
      (owner: any) => <QuickIcon size={owner?.size ?? 16} />,
    )
    return () => {
      try {
        if (layoutService?.panelInfo?.getSnapshot?.()?.activePanelId === PANEL_ID) layoutService.selectPanel?.(null)
      } catch { /* layout 服务缺失时忽略 */ }
      if (typeof offRow === 'function') offRow()
      if (typeof offPanel === 'function') offPanel()
    }
  }, 'pkw: sidebar entry')
}
