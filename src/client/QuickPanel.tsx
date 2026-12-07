import { useEffect, useState } from 'react'
import { fetchHostStatus, restartBackend } from './api'
import type { HostStatus } from './api'
import { SunIcon } from './icons'

function pad(n: number): string {
  return n < 10 ? `0${n}` : String(n)
}

const WEEKDAYS = ['日', '一', '二', '三', '四', '五', '六']

/** 右栏常驻快捷面板：时钟 + 后端状态 + 重启（随时点开可见）。 */
export function QuickPanel(_props: Record<string, unknown>) {
  const [now, setNow] = useState(() => new Date())
  const [status, setStatus] = useState<HostStatus | null>(null)
  const [reachable, setReachable] = useState(true)
  const [restarting, setRestarting] = useState(false)

  useEffect(() => {
    const timer = setInterval(() => setNow(new Date()), 1000)
    return () => clearInterval(timer)
  }, [])

  useEffect(() => {
    let cancelled = false
    const load = async () => {
      try {
        const next = await fetchHostStatus()
        if (!cancelled) {
          setStatus(next)
          setReachable(true)
        }
      } catch {
        if (!cancelled) setReachable(false)
      }
    }
    void load()
    const timer = setInterval(load, 3000)
    return () => {
      cancelled = true
      clearInterval(timer)
    }
  }, [])

  const state: 'ready' | 'starting' | 'down' = !reachable
    ? 'down'
    : status?.status === 'ready'
      ? 'ready'
      : status?.status === 'starting'
        ? 'starting'
        : 'down'

  const onRestart = async () => {
    setRestarting(true)
    try {
      await restartBackend()
    } catch {
      /* 轮询会刷新为失败态 */
    }
    setTimeout(() => setRestarting(false), 1200)
  }

  return (
    <div className="pkw-quick">
      <div className="pkw-quick-clock">
        <span className="pkw-quick-hm">
          {pad(now.getHours())}:{pad(now.getMinutes())}
        </span>
        <span className="pkw-quick-sec">{pad(now.getSeconds())}</span>
      </div>
      <div className="pkw-quick-date">
        {now.getFullYear()} 年 {now.getMonth() + 1} 月 {now.getDate()} 日 · 星期{WEEKDAYS[now.getDay()]}
      </div>
      <div className={`pkw-quick-status st-${state}`}>
        <span className="pkw-dot" />
        <span>
          {state === 'ready'
            ? `后端就绪 :${status?.port ?? ''}`
            : state === 'starting'
              ? '后端启动中…'
              : '后端离线'}
        </span>
        {state !== 'ready' ? (
          <button type="button" className="pkw-btn subtle" onClick={onRestart} disabled={restarting}>
            {restarting ? '重启中…' : '重启'}
          </button>
        ) : null}
      </div>
      {state === 'down' && status?.lastError ? <div className="pkw-quick-error">{status.lastError}</div> : null}
      <div className="pkw-quick-note">完整功能：会话顶部标签栏 →「Obsidian快读」</div>
    </div>
  )
}

/** 右栏标签与引导卡片用的图标（内联 SVG，随主题着色；size 供左侧栏行使用）。 */
/**
 * 插件图标（左栏入口行 / 右栏 tab / 主面板）。
 * 用户规格 0.17.4：改为「太阳」——统一走 `icons.SunIcon`，避免多处重复定义。
 */
export function QuickIcon(props: { size?: number }) {
  return <SunIcon size={props?.size ?? 18} />
}
