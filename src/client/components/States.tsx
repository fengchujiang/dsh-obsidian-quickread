import type { ReactNode } from 'react'

/** Fluent 2 风格状态：加载 / 空 / 错误 / 成功。统一四态，全模块复用。 */

export function Loading({ label = '加载中…' }: { label?: string }) {
  return (
    <div className="pkw-state pkw-state-loading" role="status" aria-live="polite">
      <span className="pkw-spinner" />
      <span>{label}</span>
    </div>
  )
}

export function Empty({ icon = '📭', title = '暂无内容', note }: { icon?: string; title?: string; note?: string }) {
  return (
    <div className="pkw-state pkw-state-empty">
      <div className="pkw-state-icon">{icon}</div>
      <div className="pkw-state-title">{title}</div>
      {note ? <div className="pkw-state-note">{note}</div> : null}
    </div>
  )
}

export function ErrorBox({ message, onRetry }: { message: string; onRetry?: () => void }) {
  return (
    <div className="pkw-state pkw-state-error" role="alert">
      <div className="pkw-state-icon">⚠️</div>
      <div className="pkw-state-title">{message}</div>
      {onRetry ? (
        <button type="button" className="pkw-btn subtle" onClick={onRetry}>
          重试
        </button>
      ) : null}
    </div>
  )
}

export function SuccessBanner({ message, onClose }: { message: string; onClose?: () => void }) {
  return (
    <div className="pkw-state pkw-state-success" role="status">
      <div className="pkw-state-icon">✅</div>
      <div className="pkw-state-title">{message}</div>
      {onClose ? (
        <button type="button" className="pkw-btn subtle" onClick={onClose}>
          知道了
        </button>
      ) : null}
    </div>
  )
}

/** 页面通用外壳：标题栏（含返回）+ 内容区。 */
export function PageShell(props: {
  title: string
  subtitle?: string
  back?: boolean
  onBack?: () => void
  actions?: ReactNode
  children: ReactNode
}) {
  return (
    <div className="pkw-page">
      <div className="pkw-page-head">
        <div className="pkw-page-head-left">
          {props.back ? (
            <button type="button" className="pkw-btn toolbtn" onClick={props.onBack}>
              ← 返回
            </button>
          ) : null}
          <div>
            <h2>{props.title}</h2>
            {props.subtitle ? <div className="pkw-page-sub">{props.subtitle}</div> : null}
          </div>
        </div>
        {props.actions ? <div className="pkw-page-actions">{props.actions}</div> : null}
      </div>
      {props.children}
    </div>
  )
}
