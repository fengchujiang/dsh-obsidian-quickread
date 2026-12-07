import { useEffect, useLayoutEffect, useMemo, useRef, useState } from 'react'
import {
  fetchSettings,
  saveSettings,
  type SettingSpec,
  type SettingsResponse,
} from '../api'
import { ErrorBox, Loading, PageShell, SuccessBanner } from '../components/States'

const CATEGORY_LABELS: Record<string, string> = {
  general: '基础设置',
  obsidian: 'Obsidian 设置',
  ai: 'AI 设置',
  links: '链接收藏设置',
  weather: '天气设置',
  pomodoro: '番茄时钟设置',
  data: '数据管理',
}

const CATEGORY_ORDER = ['general', 'obsidian', 'ai', 'links', 'weather', 'pomodoro', 'data']

type FieldValue = string | number | boolean | null

/**
 * 字段标签 + 帮助图标（design.md §4.11）。
 *
 * 气泡用 **React Portal 渲染到 document.body** + `position: fixed` 定位：
 * 设置抽屉是滚动容器（overflow-y:auto），任何 absolute 定位的气泡都会被裁切
 * （之前就出现过"教程文字被遮挡"）。Portal 让气泡脱离所有祖先的 overflow/stacking 上下文，
 * 再根据按钮的 getBoundingClientRect 计算位置，并在靠近视口边缘时自动翻转/夹紧。
 */
function HelpTip({ text, anchorRect }: { text: string; anchorRect: DOMRect | null }) {
  const tipRef = useRef<HTMLDivElement>(null)

  // 先渲染到不可见位置量高，再决定放上方还是下方（靠近视口顶部就翻到下方）
  useLayoutEffect(() => {
    if (!anchorRect || !tipRef.current) return
    const tip = tipRef.current.getBoundingClientRect()
    const gap = 8
    const margin = 8
    let top = anchorRect.top - tip.height - gap
    let placement = 'top'
    if (top < margin) {
      placement = 'bottom'
      top = anchorRect.bottom + gap
    }
    if (top + tip.height > window.innerHeight - margin) {
      top = Math.max(margin, window.innerHeight - tip.height - margin)
    }
    let left = anchorRect.left + anchorRect.width / 2 - tip.width / 2
    left = Math.max(margin, Math.min(left, window.innerWidth - tip.width - margin))
    const el = tipRef.current
    el.style.top = `${top}px`
    el.style.left = `${left}px`
    el.dataset.placement = placement
    el.style.visibility = 'visible'
  }, [anchorRect, text])

  return (
    <div
      ref={tipRef}
      className="pkw-help-tip pkw-help-tip--fixed"
      role="tooltip"
      style={{ visibility: 'hidden' }}
    >
      {text}
    </div>
  )
}

function FieldLabel({
  label,
  help,
  sensitive,
}: {
  label: string
  help?: string
  sensitive?: boolean
}) {
  const [open, setOpen] = useState(false)
  const [anchor, setAnchor] = useState<DOMRect | null>(null)
  const btnRef = useRef<HTMLButtonElement>(null)
  const hasHelp = Boolean(help && help.trim())

  const show = () => {
    if (btnRef.current) setAnchor(btnRef.current.getBoundingClientRect())
    setOpen(true)
  }
  const hide = () => setOpen(false)

  // 滚动/窗口变化时关闭气泡（避免气泡与按钮位置脱节）
  useEffect(() => {
    if (!open) return
    const onScroll = () => setOpen(false)
    window.addEventListener('scroll', onScroll, true)
    window.addEventListener('resize', onScroll)
    return () => {
      window.removeEventListener('scroll', onScroll, true)
      window.removeEventListener('resize', onScroll)
    }
  }, [open])

  return (
    <div className="pkw-field-label pkw-field-label-help">
      <span>{label}</span>
      {sensitive ? (
        <span className="pkw-sensitive-badge" title="敏感字段，保存后不会回显原值">
          敏感
        </span>
      ) : null}
      {hasHelp ? (
        <span className="pkw-help">
          <button
            ref={btnRef}
            type="button"
            className="pkw-help-btn"
            aria-label={`${label} 的帮助说明`}
            aria-expanded={open}
            onMouseEnter={show}
            onMouseLeave={hide}
            onFocus={show}
            onBlur={hide}
            onClick={(e) => {
              e.preventDefault()
              if (open) hide()
              else show()
            }}
          >
            ?
          </button>
          {open && help ? <HelpTip text={help} anchorRect={anchor} /> : null}
        </span>
      ) : null}
    </div>
  )
}

/** 按 spec 渲染单个设置字段。 */
function FieldRow({
  keyName,
  spec,
  value,
  onChange,
}: {
  keyName: string
  spec: SettingSpec
  value: unknown
  onChange: (v: FieldValue) => void
}) {
  const label = keyName.split('.').pop() || keyName
  const sensitive = spec.sensitive
  const help = spec.help
  const set = value === undefined ? false : value !== null && value !== '' && value !== false

  if (spec.type === 'bool') {
    return (
      <div className="pkw-fieldrow">
        <FieldLabel label={label} help={help} />
        <label className="pkw-switch">
          <input
            type="checkbox"
            checked={value === true}
            onChange={(e) => onChange(e.target.checked)}
          />
          <span>{value === true ? '已开启' : '已关闭'}</span>
        </label>
      </div>
    )
  }

  if (spec.type === 'int' || spec.type === 'float') {
    return (
      <div className="pkw-fieldrow">
        <FieldLabel label={label} help={help} />
        <input
          className="pkw-input"
          type="number"
          step={spec.type === 'float' ? 0.1 : 1}
          value={value === undefined || value === null ? '' : String(value)}
          onChange={(e) => onChange(e.target.value === '' ? null : Number(e.target.value))}
        />
      </div>
    )
  }

  if (spec.options && spec.options.length > 0) {
    return (
      <div className="pkw-fieldrow">
        <FieldLabel label={label} help={help} />
        <select
          className="pkw-input"
          value={value === undefined ? '' : String(value)}
          onChange={(e) => onChange(e.target.value)}
        >
          {spec.options.map((opt) => (
            <option key={opt} value={opt}>
              {opt}
            </option>
          ))}
        </select>
      </div>
    )
  }

  if (spec.type === 'json') {
    return (
      <div className="pkw-fieldrow">
        <FieldLabel label={label} help={help} />
        <textarea
          className="pkw-textarea"
          rows={4}
          value={value === undefined || value === null ? '' : JSON.stringify(value, null, 2)}
          onChange={(e) => onChange(e.target.value)}
        />
      </div>
    )
  }

  // string / sensitive
  return (
    <div className="pkw-fieldrow">
      <FieldLabel label={label} help={help} sensitive={sensitive} />
      <input
        className="pkw-input"
        type={sensitive ? 'password' : 'text'}
        placeholder={set ? '已保存（不回显原值）' : '未配置'}
        value={sensitive ? '' : value === undefined || value === null ? '' : String(value)}
        onChange={(e) => onChange(e.target.value)}
      />
    </div>
  )
}

/** 数据管理（Phase 2 占位：备份/恢复/清理/日志查看）。 */
function DataSection() {
  return (
    <div className="pkw-section">
      <div className="pkw-fieldrow">
        <div className="pkw-field-label">备份 / 恢复</div>
        <div className="pkw-hint">
          配置备份与恢复将在后续阶段接入（导出 SQLite 配置档）。
        </div>
      </div>
      <div className="pkw-fieldrow">
        <div className="pkw-field-label">任务历史清理</div>
        <div className="pkw-hint">在链接收藏模块中按状态批量清理。</div>
      </div>
      <div className="pkw-fieldrow">
        <div className="pkw-field-label">缓存清理</div>
        <div className="pkw-hint">临时文件与缓存清理随模块功能交付。</div>
      </div>
      <div className="pkw-fieldrow">
        <div className="pkw-field-label">日志查看</div>
        <div className="pkw-hint">后端日志：python-backend/data/logs/backend.log。</div>
      </div>
    </div>
  )
}

export function SettingsPage({ onBack }: { onBack: () => void }) {
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [data, setData] = useState<SettingsResponse | null>(null)
  const [values, setValues] = useState<Record<string, FieldValue>>({})
  const [tab, setTab] = useState('general')
  const [saving, setSaving] = useState(false)
  const [success, setSuccess] = useState<string | null>(null)

  const load = async () => {
    setLoading(true)
    setError(null)
    try {
      const res = await fetchSettings()
      setData(res)
      const init: Record<string, FieldValue> = {}
      for (const [key, spec] of Object.entries(res.spec)) {
        if (spec.sensitive) continue
        const v = res.values[key]
        init[key] = v === undefined || v === null ? '' : (v as FieldValue)
      }
      setValues(init)
    } catch (e) {
      setError((e as Error).message)
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    void load()
  }, [])

  const fields = useMemo(() => {
    if (!data) return []
    return Object.entries(data.spec)
      .filter(([, s]) => s.category === tab)
      .map(([key, spec]) => ({ key, spec }))
  }, [data, tab])

  const onChange = (key: string, v: FieldValue) => {
    setValues((prev) => ({ ...prev, [key]: v }))
    setSuccess(null)
  }

  const onSave = async () => {
    setSaving(true)
    setSuccess(null)
    try {
      const res = await saveSettings(values as Record<string, unknown>)
      const count = res.saved.length
      if (res.errors.length > 0) {
        setSuccess(`已保存 ${count} 项；${res.errors.length} 项存在错误，已忽略。`)
      } else {
        setSuccess(`已保存 ${count} 项设置。`)
      }
      await load()
    } catch (e) {
      setError((e as Error).message)
    } finally {
      setSaving(false)
    }
  }

  return (
    <PageShell title="设置" back onBack={onBack} actions={
      <button type="button" className="pkw-btn primary" onClick={onSave} disabled={saving || loading}>
        {saving ? '保存中…' : '保存设置'}
      </button>
    }>
      {loading ? (
        <Loading label="读取设置…" />
      ) : error && !data ? (
        <ErrorBox message={error} onRetry={load} />
      ) : (
        <>
          {success ? <SuccessBanner message={success} onClose={() => setSuccess(null)} /> : null}
          <div className="pkw-tabs">
            {CATEGORY_ORDER.map((cat) => (
              <button
                key={cat}
                type="button"
                className={`pkw-tab${tab === cat ? ' active' : ''}`}
                onClick={() => setTab(cat)}
              >
                {CATEGORY_LABELS[cat] ?? cat}
              </button>
            ))}
          </div>
          <div className="pkw-section">
            {tab === 'data' ? (
              <DataSection />
            ) : (
              fields.map(({ key, spec }) => (
                <FieldRow
                  key={key}
                  keyName={key}
                  spec={spec}
                  value={values[key]}
                  onChange={(v) => onChange(key, v)}
                />
              ))
            )}
          </div>
        </>
      )}
    </PageShell>
  )
}
