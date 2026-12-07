import { useCallback, useEffect, useRef, useState } from 'react'
import { apiGet, apiPost, apiPut } from '../api'
import { ClockIcon, PauseIcon, PlayIcon } from '../icons'

/** 服务端返回的番茄钟状态（时间戳基准，前端只做本地插值显示）。 */
interface PomoState {
  active: boolean
  mode: 'focus' | 'short' | 'long'
  running: boolean
  paused: boolean
  remaining_seconds: number
  planned_seconds: number
  elapsed_seconds: number
  progress: number
  cycle_done: number
  session_id: string | null
  just_finished?: string
  config: { focus: number; short: number; long: number; long_interval: number; notify: boolean; sound: boolean }
}

interface PomoStats {
  period: string
  focus_done: number
  focus_minutes: number
  interrupted: number
  avg_minutes: number
  by_day: { date: string; count: number; seconds: number; interrupted: number }[]
}

const MODE_LABEL: Record<string, string> = { focus: '专注', short: '短休息', long: '长休息' }
const MODE_COLOR: Record<string, string> = { focus: '#3b82f6', short: '#2e9e5b', long: '#d99a1a' }

function fmt(sec: number): string {
  const s = Math.max(0, Math.round(sec))
  const m = Math.floor(s / 60)
  const r = s % 60
  return `${String(m).padStart(2, '0')}:${String(r).padStart(2, '0')}`
}

/** 圆形进度环（Fluent 风格描边环，progress 0–1）。 */
function Ring({ progress, color, size = 132 }: { progress: number; color: string; size?: number }) {
  const stroke = 7
  const r = (size - stroke) / 2
  const c = 2 * Math.PI * r
  const p = Math.max(0, Math.min(1, progress))
  return (
    <svg width={size} height={size} viewBox={`0 0 ${size} ${size}`} aria-hidden="true">
      <circle cx={size / 2} cy={size / 2} r={r} fill="none"
        stroke="var(--pkw-border)" strokeWidth={stroke} />
      <circle cx={size / 2} cy={size / 2} r={r} fill="none"
        stroke={color} strokeWidth={stroke} strokeLinecap="round"
        strokeDasharray={`${c}`}
        strokeDashoffset={`${c * (1 - p)}`}
        transform={`rotate(-90 ${size / 2} ${size / 2})`}
        style={{ transition: 'stroke-dashoffset 900ms linear, stroke 200ms ease' }} />
    </svg>
  )
}

function beep() {
  try {
    const Ctx = (window as any).AudioContext || (window as any).webkitAudioContext
    if (!Ctx) return
    const ctx = new Ctx()
    const osc = ctx.createOscillator()
    const gain = ctx.createGain()
    osc.type = 'sine'
    osc.frequency.value = 880
    gain.gain.setValueAtTime(0.0001, ctx.currentTime)
    gain.gain.exponentialRampToValueAtTime(0.25, ctx.currentTime + 0.02)
    gain.gain.exponentialRampToValueAtTime(0.0001, ctx.currentTime + 0.9)
    osc.connect(gain).connect(ctx.destination)
    osc.start()
    osc.stop(ctx.currentTime + 0.95)
    setTimeout(() => void ctx.close(), 1200)
  } catch { /* 音频不可用时静默 */ }
}

export function PomodoroCard() {
  const [state, setState] = useState<PomoState | null>(null)
  const [stats, setStats] = useState<PomoStats | null>(null)
  const [tick, setTick] = useState(0)          // 本地插值用的秒计数
  const [busy, setBusy] = useState(false)
  const [notice, setNotice] = useState<string | null>(null)
  const [showConfig, setShowConfig] = useState(false)
  const lastFinishRef = useRef<string | null>(null)

  const refresh = useCallback(async () => {
    try {
      const st = await apiGet<PomoState>('/pomodoro/state')
      setState(st)
      // 刚结束 → 通知 + 提示音（只触发一次）
      if (st.just_finished && st.just_finished !== lastFinishRef.current) {
        lastFinishRef.current = st.just_finished
        if (st.config.sound) beep()
        if (st.config.notify && typeof Notification !== 'undefined') {
          if (Notification.permission === 'granted') {
            new Notification('Obsidian快读 · 番茄钟', {
              body: `${MODE_LABEL[st.just_finished] || ''}阶段结束，下一阶段：${MODE_LABEL[st.mode] || ''}`,
            })
          } else if (Notification.permission !== 'denied') {
            void Notification.requestPermission()
          }
        }
      }
    } catch { /* 后端离线由顶栏状态胶囊提示 */ }
  }, [])

  const refreshStats = useCallback(async () => {
    try { setStats(await apiGet<PomoStats>('/pomodoro/stats?period=day')) } catch { /* ignore */ }
  }, [])

  // 服务端为准：每 5s 拉取一次真实状态（前端 1s 本地插值）
  useEffect(() => {
    void refresh()
    void refreshStats()
    const t = setInterval(refresh, 5000)
    const t2 = setInterval(refreshStats, 30000)
    return () => { clearInterval(t); clearInterval(t2) }
  }, [refresh, refreshStats])

  useEffect(() => {
    const t = setInterval(() => setTick((n) => n + 1), 1000)
    return () => clearInterval(t)
  }, [])

  // 本地插值：运行中每秒减 1（仅用于显示，真实值每 5s 校正）
  const localRemaining = (() => {
    if (!state) return 0
    if (!state.running) return state.remaining_seconds
    return Math.max(0, state.remaining_seconds - tick)
  })()
  const localProgress = state
    ? (state.planned_seconds ? 1 - localRemaining / state.planned_seconds : 0)
    : 0

  const act = async (path: string, body?: unknown) => {
    setBusy(true)
    setNotice(null)
    try {
      const st = body === undefined
        ? await apiPost<PomoState>(`/pomodoro/${path}`)
        : await apiPost<PomoState>(`/pomodoro/${path}`, body)
      setState(st)
      setTick(0)
      void refreshStats()
    } catch (e) {
      setNotice((e as Error).message)
    } finally {
      setBusy(false)
    }
  }

  const saveConfig = async (patch: Record<string, unknown>) => {
    try {
      await apiPut('/pomodoro/config', patch)
      await refresh()
    } catch (e) {
      setNotice((e as Error).message)
    }
  }

  const mode = state?.mode || 'focus'
  const color = MODE_COLOR[mode] || MODE_COLOR.focus
  const cfg = state?.config

  return (
    <section className="pkw-card">
      <div className="pkw-card-head">
        <span className="pkw-card-icon"><ClockIcon /></span>
        <h2>番茄时钟</h2>
        <div className="pkw-card-actions">
          <span className="pkw-know-hint">
            已完成 {state?.cycle_done ?? 0} 个{cfg ? ` · 长休每 ${cfg.long_interval} 个` : ''}
          </span>
          <button type="button" className="pkw-btn subtle sm" onClick={() => setShowConfig((v) => !v)}>
            {showConfig ? '收起设置' : '设置'}
          </button>
        </div>
      </div>

      <div className="pkw-pomo-main">
        <div className="pkw-pomo-ring">
          <Ring progress={localProgress} color={color} />
          <div className="pkw-pomo-ring-text">
            <div className="pkw-pomo-clock">{fmt(localRemaining)}</div>
            <div className="pkw-pomo-mode" style={{ color }}>
              {MODE_LABEL[mode]}{state?.paused ? ' · 已暂停' : state?.running ? ' · 进行中' : ' · 待开始'}
            </div>
          </div>
        </div>

        <div className="pkw-pomo-side">
          <div className="pkw-pomo-actions">
            {!state?.active ? (
              <button type="button" className="pkw-btn primary" disabled={busy}
                onClick={() => void act('start')}>
                <PlayIcon /> 开始{MODE_LABEL[mode]}
              </button>
            ) : state.paused ? (
              <button type="button" className="pkw-btn primary" disabled={busy}
                onClick={() => void act('resume')}>
                <PlayIcon /> 继续
              </button>
            ) : (
              <button type="button" className="pkw-btn primary" disabled={busy}
                onClick={() => void act('pause')}>
                <PauseIcon /> 暂停
              </button>
            )}
            <button type="button" className="pkw-btn subtle sm" disabled={busy || !state?.active}
              onClick={() => void act('skip')}>
              跳过
            </button>
            <button type="button" className="pkw-btn subtle sm danger" disabled={busy || !state?.active}
              onClick={() => void act('reset')}>
              重置
            </button>
          </div>
          <div className="pkw-pomo-stats">
            今日：完成 <b>{stats?.focus_done ?? 0}</b> 个 · 专注 <b>{stats?.focus_minutes ?? 0}</b> 分钟
            {stats?.interrupted ? ` · 中断 ${stats.interrupted} 次` : ''}
            {stats?.avg_minutes ? ` · 平均 ${stats.avg_minutes} 分钟` : ''}
          </div>
          {notice ? <div className="pkw-link-notice">{notice}</div> : null}
        </div>
      </div>

      {showConfig && cfg ? (
        <div className="pkw-pomo-config">
          {([
            ['focus', '专注', 1, 180],
            ['short', '短休息', 1, 60],
            ['long', '长休息', 1, 120],
            ['long_interval', '长休间隔', 2, 12],
          ] as const).map(([key, label, min, max]) => (
            <label key={key} className="pkw-pomo-field">
              <span>{label}</span>
              <input className="pkw-input" type="number" min={min} max={max}
                defaultValue={(cfg as any)[key]}
                onBlur={(e) => {
                  const v = Number(e.target.value)
                  if (Number.isFinite(v) && v >= min && v <= max && v !== (cfg as any)[key]) {
                    void saveConfig({ [key]: v })
                  }
                }} />
              <span className="pkw-pomo-unit">{key === 'long_interval' ? '个' : '分钟'}</span>
            </label>
          ))}
          <label className="pkw-pomo-field">
            <span>系统通知</span>
            <input type="checkbox" checked={cfg.notify}
              onChange={(e) => void saveConfig({ notify: e.target.checked })} />
          </label>
          <label className="pkw-pomo-field">
            <span>提示音</span>
            <input type="checkbox" checked={cfg.sound}
              onChange={(e) => void saveConfig({ sound: e.target.checked })} />
          </label>
        </div>
      ) : null}
    </section>
  )
}
