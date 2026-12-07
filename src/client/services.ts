import { useCallback, useEffect, useState } from 'react'
import { apiPost, startBridgeFromHost } from './api'

/** 服务名 → 中文标签（用于顶栏提示文案）。 */
const SERVICE_LABELS: Record<string, string> = {
  obsidian: 'Obsidian',
  cli_bridge: 'CLI 桥',
  douyin: '抖音解析',
}

export interface StartServiceItem {
  name: string
  ok: boolean
  action: string
  detail: string
  manual_action?: string
}

export interface StartServicesResult {
  ok: boolean
  services: StartServiceItem[]
  started: string[]
  already: string[]
  failed: StartServiceItem[]
  manual_actions?: { service: string; action: string; path: string }[]
  repair?: { state: string; bat_path: string; bat_exists: boolean; steps: string[] } | null
}

/**
 * 「手动启动」：一键拉起 Obsidian + CLI 桥 + 抖音解析（0.20.0）。
 *
 * 设计要点：
 * - **默认开机不自启任何服务**，全部由本按钮触发；
 * - 调用后端 `/links/start-services`，后端会静默 spawn（无黑窗、无 pause、无确认弹窗）；
 * - 若 CLI 桥报 `cli_unavailable`，**再请宿主半边**（DSH 主进程，Node）重拉一次桥：
 *   后端是 Python，它派生的桥继承了受限 Job，调不通 Obsidian CLI；
 *   宿主用 `node:child_process.spawn(detached)` 派生的桥则不受此限制（实测 CLI 可用）。
 *   宿主拉起后再回到后端复核一次，成功即整体 OK。
 * - 返回逐服务状态，供顶栏展示「成功 / 部分成功 / 失败」；
 * - 失败时把后端给出的可照做步骤透出。
 */
export function useStartServices() {
  const [starting, setStarting] = useState(false)
  const [result, setResult] = useState<StartServicesResult | null>(null)
  const [message, setMessage] = useState<string | null>(null)
  /** 成功用 ok 样式、失败用 err 样式（避免用户把成功提示当成报错）。 */
  const [kind, setKind] = useState<'ok' | 'err'>('ok')

  const start = useCallback(async () => {
    if (starting) return null
    setStarting(true)
    setMessage('正在启动服务（Obsidian → CLI 桥 → 抖音解析）…')
    setKind('ok')
    try {
      let r = await apiPost<StartServicesResult>('/links/start-services')

      // CLI 桥调不通 → 让宿主(DSH 主进程)重拉一次，再复核
      const bridgeFailed = r.services.some(
        (s) => s.name === 'cli_bridge' && !s.ok && s.action === 'cli_unavailable',
      )
      if (bridgeFailed) {
        setMessage('CLI 桥受限，正在由宿主重启桥…')
        let hostOk = false
        try {
          // 注意：必须用 startBridgeFromHost()（绝对路径 /pkw/host/...），
          // 不能用 apiPost('/host/...')——那是后端前缀，会 404。
          const h = await startBridgeFromHost()
          hostOk = h.ok === true
        } catch (e) {
          hostOk = false
          // 宿主端点不可用（旧版宿主半边）：保留后端结果，继续走手动兜底
        }
        if (hostOk) {
          // 等桥起来并答上 CLI（宿主 spawn 后通常 2-4s 就绪）
          for (let i = 0; i < 6; i += 1) {
            await new Promise((r2) => setTimeout(r2, 1200))
            const retry = await apiPost<StartServicesResult>('/links/start-services')
            const b = retry.services.find((s) => s.name === 'cli_bridge')
            if (b?.ok) {
              r = retry
              break
            }
          }
        }
      }

      setResult(r)
      if (r.ok) {
        const parts: string[] = []
        if (r.started.length) {
          parts.push(`已启动 ${r.started.map((n) => SERVICE_LABELS[n] || n).join('、')}`)
        }
        if (r.already.length) {
          parts.push(`${r.already.map((n) => SERVICE_LABELS[n] || n).join('、')} 已在运行`)
        }
        setKind('ok')
        setMessage(parts.join('；') || '全部服务已就绪')
      } else {
        const failed = r.failed.map((f) => SERVICE_LABELS[f.name] || f.name).join('、')
        setKind('err')
        // 逐条列出失败原因（比一句话更有用）
        const reasons = r.failed
          .map((f) => `${SERVICE_LABELS[f.name] || f.name}：${f.detail}`)
          .join(' ｜ ')
        setMessage(`${failed} 未能启动 — ${reasons}`)
      }
      return r
    } catch (e) {
      setKind('err')
      setMessage(`启动失败：${(e as Error).message}`)
      return null
    } finally {
      setStarting(false)
    }
  }, [starting])

  return { start, starting, result, message, kind, clear: useCallback(() => setMessage(null), []) }
}

/** 提示 6 秒后自动消失（成功态）；错误态保留到用户下次操作。 */
export function useAutoClear(message: string | null, kind: 'ok' | 'err', clear: () => void) {
  useEffect(() => {
    if (!message || kind !== 'ok') return
    const t = setTimeout(clear, 6000)
    return () => clearTimeout(t)
  }, [message, kind, clear])
}
