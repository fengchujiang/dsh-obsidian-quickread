import { useEffect, useState } from 'react'
import { fetchHostStatus } from './api'
import type { HostStatus } from './api'
import { SunIcon } from './icons'

/**
 * 会话标题旁入口按钮：点击直接打开右栏「工作台」快捷面板
 * （openQuick 由 slot 的 inject 闭包注入，走 ctx.sidebarRight.openTab）。
 */
export function HeaderButton(props: Record<string, unknown>) {
  const [ready, setReady] = useState<boolean | null>(null)

  useEffect(() => {
    let cancelled = false
    const load = async () => {
      try {
        const status: HostStatus = await fetchHostStatus()
        if (!cancelled) setReady(status.status === 'ready')
      } catch {
        if (!cancelled) setReady(false)
      }
    }
    void load()
    const timer = setInterval(load, 4000)
    return () => {
      cancelled = true
      clearInterval(timer)
    }
  }, [])

  const openQuick = typeof props.openQuick === 'function' ? (props.openQuick as () => void) : null

  return (
    <button
      type="button"
      className="pkw-header-btn"
      title={ready === null ? 'Obsidian快读' : ready ? 'Obsidian快读（后端就绪）' : 'Obsidian快读（后端离线）'}
      onClick={() => {
        if (openQuick) {
          openQuick()
          return
        }
        window.dispatchEvent(new CustomEvent('pkw:focus-workspace'))
        window.alert('请展开右侧栏选择「工作台」面板，或在会话顶部标签栏点击「工作台」标签。')
      }}
    >
      <SunIcon />
      <span>Obsidian快读</span>
      {ready === false ? <span className="pkw-header-dot down" /> : null}
    </button>
  )
}
