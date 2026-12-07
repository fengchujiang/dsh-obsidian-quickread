import { useEffect, useState } from 'react'
import { fetchHostStatus, restartBackend, type HostStatus } from './api'

/** 后端状态轮询：2s 间隔；网络失败视作 down（横幅可恢复）。 */
export function useHostStatus(): { status: HostStatus | null; reachable: boolean; refresh: () => void } {
  const [status, setStatus] = useState<HostStatus | null>(null)
  const [reachable, setReachable] = useState(true)
  const [tick, setTick] = useState(0)

  useEffect(() => {
    let cancelled = false
    const load = async () => {
      try {
        const next = await fetchHostStatus()
        if (cancelled) return
        setStatus(next)
        setReachable(true)
      } catch {
        if (cancelled) return
        setReachable(false)
      }
    }
    void load()
    const timer = setInterval(load, 2000)
    return () => {
      cancelled = true
      clearInterval(timer)
    }
  }, [tick])

  return { status, reachable, refresh: () => setTick((n) => n + 1) }
}

/** 状态横幅：ready=绿色 / starting=蓝色 / down=红色 + 重启按钮。 */
export function BackendBanner() {
  const { status, reachable, refresh } = useHostStatus()
  const [restarting, setRestarting] = useState(false)

  const effective: 'ready' | 'starting' | 'down' = !reachable
    ? 'down'
    : (status?.status === 'ready' ? 'ready' : status?.status === 'starting' ? 'starting' : 'down')

  const onRestart = async () => {
    setRestarting(true)
    try {
      await restartBackend()
    } catch {
      /* 横幅会随轮询更新为失败态 */
    }
    setTimeout(refresh, 300)
    setTimeout(() => setRestarting(false), 1200)
  }

  if (effective === 'ready') {
    return (
      <div className="pkw-banner st-ready" role="status">
        <span className="pkw-dot" />
        <span>后端就绪 · 127.0.0.1:{status?.port ?? '—'}</span>
        {status?.restarts ? <span className="pkw-banner-meta">已重启 {status.restarts} 次</span> : null}
      </div>
    )
  }

  if (effective === 'starting') {
    return (
      <div className="pkw-banner st-starting" role="status">
        <span className="pkw-dot" />
        <span>后端启动中…（健康检查轮询）</span>
        <button type="button" className="pkw-btn subtle" onClick={onRestart} disabled={restarting}>
          强制重启
        </button>
      </div>
    )
  }

  return (
    <div className="pkw-banner st-down" role="alert">
      <span className="pkw-dot" />
      <span className="pkw-banner-msg">
        后端离线{status?.lastError ? `：${status.lastError}` : '（无法连接插件宿主路由）'}
      </span>
      <button type="button" className="pkw-btn primary" onClick={onRestart} disabled={restarting}>
        {restarting ? '重启中…' : '重启后端'}
      </button>
    </div>
  )
}
