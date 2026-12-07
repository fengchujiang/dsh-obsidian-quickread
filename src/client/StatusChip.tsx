import { useEffect, useState } from 'react'
import { fetchHostStatus, restartBackend, type HostStatus } from './api'

/** 紧凑后端状态胶囊：Dashboard 顶栏使用，离线时可一键重启。 */
export function StatusChip() {
  const [status, setStatus] = useState<HostStatus | null>(null)
  const [reachable, setReachable] = useState(true)
  const [restarting, setRestarting] = useState(false)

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
    } catch { /* 轮询会刷新为失败态 */ }
    setTimeout(() => setRestarting(false), 1200)
  }

  return (
    <div className={`pkw-statuschip st-${state}`} role="status">
      <span className="pkw-dot" />
      <span>
        {state === 'ready'
          ? `后端就绪 :${status?.port ?? ''}`
          : state === 'starting'
            ? '后端启动中…'
            : '后端离线'}
      </span>
      {state !== 'ready' ? (
        <button type="button" className="pkw-linkbtn" onClick={onRestart} disabled={restarting}>
          {restarting ? '重启中…' : '重启'}
        </button>
      ) : null}
    </div>
  )
}
