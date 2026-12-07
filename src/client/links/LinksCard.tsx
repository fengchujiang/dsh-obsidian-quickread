import { useEffect, useRef, useState } from 'react'
import {
  submitLinks,
  fetchLinkTasks,
  fetchLinkTaskDetail,
  retryLinkTask,
  deleteLinkTask,
  clearLinks,
  fetchLinksStatus,
  openLinkNote,
  type LinkTask,
  type LinkTaskDetail,
  type LinksStatus,
} from '../api'
import { LinkIcon, PlusIcon, OpenIcon, CopyIcon } from '../icons'

const PLATFORM_ICONS: Record<string, string> = {
  bilibili: '📺',
  weixin: '💬',
  xiaohongshu: '📕',
  douyin: '🎵',
  youtube: '▶️',
  webpage: '🌐',
}

function StateChip({ t }: { t: LinkTask }) {
  let cls = 'unset'
  let label = t.state
  if (t.state === 'queued') { cls = 'unset'; label = '等待处理' }
  else if (t.state === 'running') { cls = 'run'; label = t.stage || '处理中' }
  else if (t.state === 'done') { cls = t.manual ? 'warn' : 'ok'; label = t.manual ? '链接卡片' : '已收藏' }
  else if (t.state === 'duplicate') { cls = 'warn'; label = '重复' }
  else if (t.state === 'error') { cls = 'err'; label = '失败' }
  return <span className={`pkw-tst ${cls}`}>{label}</span>
}

function StatusChips({ status, onOpenSettings }: { status: LinksStatus | null; onOpenSettings: () => void }) {
  if (!status) return <div className="pkw-cfgchips"><span className="pkw-tst unset">状态加载中…</span></div>
  const chip = (level: 'ok' | 'warn' | 'err' | 'unset', label: string) => (
    <button key={label} type="button" className={`pkw-tst ${level} pkw-cfgchip`} onClick={onOpenSettings} title="点击打开设置">
      {label}
    </button>
  )
  return (
    <div className="pkw-cfgchips">
      {chip(status.cli_ok ? 'ok' : 'err', status.cli_ok ? 'Obsidian CLI ✓' : 'Obsidian CLI ✗')}
      {chip(status.ai_key_set ? 'ok' : 'unset', status.ai_key_set ? 'AI Key ✓' : 'AI Key 未配置')}
      {chip(status.sessdata_set ? 'ok' : 'unset', status.sessdata_set ? 'SESSDATA ✓' : 'SESSDATA 未配置')}
      {chip(
        status.douyin_cookie_set ? (status.douyin_api_ok ? 'ok' : 'warn') : 'unset',
        status.douyin_cookie_set ? (status.douyin_api_ok ? '抖音 ✓' : '抖音 解析服务未启动') : '抖音 未配置',
      )}
      {chip(status.xhs_cookie_set ? 'ok' : 'unset', status.xhs_cookie_set ? '小红书 ✓' : '小红书 未配置')}
      {chip(status.vault_path ? 'ok' : 'err', status.vault ? `Vault：${status.vault}` : 'Vault 未配置')}
    </div>
  )
}

export function LinksCard() {
  const [tasks, setTasks] = useState<LinkTask[]>([])
  const [status, setStatus] = useState<LinksStatus | null>(null)
  const [text, setText] = useState('')
  const [submitting, setSubmitting] = useState(false)
  const [notice, setNotice] = useState<string | null>(null)
  const [detail, setDetail] = useState<LinkTaskDetail | null>(null)
  const [busyId, setBusyId] = useState<string | null>(null)
  const [showAll, setShowAll] = useState(false)
  // 列表条数上限（用户规格）：默认 2 条，展开后最多 9 条
  const TASKS_COLLAPSED = 2
  const TASKS_EXPANDED = 9
  const esRef = useRef<EventSource | null>(null)

  const openSettings = () => window.dispatchEvent(new CustomEvent('pkw:open-settings'))

  /** 强制刷新状态（手动启动后调用，不等轮询）。 */
  const refreshStatus = async () => {
    try { setStatus(await fetchLinksStatus()) } catch { /* ignore */ }
  }
  const refreshTasks = async () => {
    try { const r = await fetchLinkTasks(undefined, 100); setTasks(r.tasks) } catch { /* ignore */ }
  }

  // SSE 实时更新 + 轮询兜底
  useEffect(() => {
    const es = new EventSource('/pkw/api/v1/links/events')
    esRef.current = es
    es.onmessage = (ev) => {
      try { setTasks(JSON.parse(ev.data) as LinkTask[]) } catch { /* ignore */ }
    }
    es.onerror = () => { /* 浏览器自动重连；轮询兜底继续工作 */ }
    const poll = setInterval(async () => {
      try {
        const r = await fetchLinkTasks(undefined, 100)
        setTasks(r.tasks)
      } catch { /* 后端离线由状态胶囊提示 */ }
    }, 4000)
    const statusTimer = setInterval(async () => {
      try { setStatus(await fetchLinksStatus()) } catch { /* ignore */ }
    }, 8000)
    void (async () => { try { setStatus(await fetchLinksStatus()) } catch { /* ignore */ } })()
    return () => { es.close(); clearInterval(poll); clearInterval(statusTimer) }
  }, [])

  const onOpenSettings = () => openSettings()

  const onSubmit = async () => {
    const raw = text.trim()
    if (!raw || submitting) return
    setSubmitting(true)
    setNotice(null)
    try {
      const res = await submitLinks(raw)
      setText('')
      const parts: string[] = []
      if (res.added.length) parts.push(`已提交 ${res.added.length} 个链接`)
      if (res.skipped.length) parts.push(`跳过 ${res.skipped.length} 个（${res.skipped[0].reason}）`)
      setNotice(parts.join('；') || '未识别到链接')
    } catch (e) {
      setNotice(`提交失败：${(e as Error).message}`)
    } finally {
      setSubmitting(false)
    }
  }

  const onRetry = async (id: string) => {
    setBusyId(id)
    try { await retryLinkTask(id) } catch (e) { setNotice((e as Error).message) } finally { setBusyId(null) }
  }

  const onDelete = async (id: string) => {
    setBusyId(id)
    try { await deleteLinkTask(id) } catch (e) { setNotice((e as Error).message) } finally { setBusyId(null) }
  }

  const onOpenNote = async (path: string) => {
    try { await openLinkNote(path) } catch (e) { setNotice((e as Error).message) }
  }

  const onClear = async () => {
    try { await clearLinks('finished') } catch (e) { setNotice((e as Error).message) }
  }

  const onDetail = async (id: string) => {
    try { setDetail(await fetchLinkTaskDetail(id)) } catch (e) { setNotice((e as Error).message) }
  }

  const counts = {
    done: tasks.filter((t) => t.state === 'done').length,
    active: tasks.filter((t) => t.state === 'queued' || t.state === 'running').length,
    failed: tasks.filter((t) => t.state === 'error').length,
  }

  return (
    <section className="pkw-card">
      <div className="pkw-card-head">
        <span className="pkw-card-icon"><LinkIcon /></span>
        <h2>链接收藏</h2>
        <div className="pkw-card-actions">
          <button type="button" className="pkw-btn subtle sm danger" onClick={onClear} title="清理已完成/失败/重复的任务记录">
            清理已完成
          </button>
          {/* 设置入口已统一到顶栏右上角齿轮；「手动启动」已提升为工作台级入口（顶栏）。
              卡片内不再放置这两个重复入口。 */}
        </div>
      </div>

      <StatusChips status={status} onOpenSettings={onOpenSettings} />

      <div className="pkw-link-input">
        <textarea
          className="pkw-textarea"
          rows={3}
          value={text}
          onChange={(e) => setText(e.target.value)}
          placeholder={'粘贴链接或分享文案，一行一个（支持 B站 / 公众号 / 小红书 / 抖音 / YouTube / 网页）'}
        />
        <button type="button" className="pkw-btn primary" onClick={onSubmit} disabled={submitting || !text.trim()}>
          <PlusIcon /> {submitting ? '提交中…' : '开始处理'}
        </button>
      </div>
      {notice ? <div className="pkw-link-notice">{notice}</div> : null}

      <div className="pkw-link-counts">
        <span className="pkw-tst ok">成功 {counts.done}</span>
        <span className="pkw-tst run">处理中 {counts.active}</span>
        <span className="pkw-tst err">失败 {counts.failed}</span>
      </div>

      {tasks.length === 0 ? (
        <div className="pkw-link-empty">
          <div className="pkw-link-empty-icon">🔗</div>
          <div>暂无任务 · 粘贴链接开始收藏</div>
        </div>
      ) : (
        <div className="pkw-tasklist">
          {(showAll ? tasks.slice(0, TASKS_EXPANDED) : tasks.slice(0, TASKS_COLLAPSED)).map((t) => (
            <div key={t.id} className="pkw-taskrow" onClick={() => void onDetail(t.id)}>
              <span className="pkw-taskrow-icon">{PLATFORM_ICONS[t.platform] || '🌐'}</span>
              <StateChip t={t} />
              <div className="pkw-taskrow-main">
                <div className="pkw-taskrow-title" title={t.title || t.url}>
                  {t.title || t.url}
                </div>
                {t.state === 'running' && t.stage ? (
                  <div className="pkw-taskrow-sub">{t.stage} · {Math.round(t.progress)}%</div>
                ) : null}
                {t.state === 'error' && t.error ? (
                  <div className="pkw-taskrow-sub pkw-taskrow-err" title={t.error}>{t.error}</div>
                ) : null}
                {t.tags ? (
                  <div className="pkw-taskrow-tags">
                    {JSON.parse(t.tags).map((tag: string) => (
                      <span key={tag} className="pkw-chip">#{tag}</span>
                    ))}
                  </div>
                ) : null}
              </div>
              <div className="pkw-taskrow-acts" onClick={(e) => e.stopPropagation()}>
                {t.state === 'done' && t.note_path ? (
                  <button type="button" className="pkw-btn subtle xs" title="在 Obsidian 中打开" onClick={() => void onOpenNote(t.note_path || '')}>
                    <OpenIcon /> 打开
                  </button>
                ) : null}
                {t.state === 'error' || (t.state === 'done' && t.manual) ? (
                  <button type="button" className="pkw-btn subtle xs" disabled={busyId === t.id} onClick={() => void onRetry(t.id)}>
                    重试
                  </button>
                ) : null}
                {t.state !== 'queued' && t.state !== 'running' ? (
                  <button type="button" className="pkw-btn subtle xs danger" disabled={busyId === t.id} onClick={() => void onDelete(t.id)}>
                    删除
                  </button>
                ) : null}
                <button
                  type="button"
                  className="pkw-btn subtle xs"
                  title="复制链接"
                  onClick={() => void navigator.clipboard?.writeText(t.url).catch(() => {})}
                >
                  <CopyIcon />
                </button>
              </div>
            </div>
          ))}
          {tasks.length > TASKS_COLLAPSED ? (
            <button type="button" className="pkw-btn subtle sm pkw-tasklist-more" onClick={() => setShowAll(!showAll)}>
              {showAll ? '收起历史' : `查看全部 ${Math.min(tasks.length, TASKS_EXPANDED)} 条记录`}
            </button>
          ) : null}
        </div>
      )}

      {detail ? (
        <div className="pkw-drawer-mask" onClick={() => setDetail(null)} role="presentation">
          <aside className="pkw-drawer" role="dialog" aria-label="任务详情" onClick={(e) => e.stopPropagation()}>
            <div className="pkw-detail-head">
              <h3>{detail.title || detail.url}</h3>
              <button type="button" className="pkw-btn subtle sm" onClick={() => setDetail(null)}>关闭</button>
            </div>
            <div className="pkw-detail-meta">
              <span>{PLATFORM_ICONS[detail.platform] || '🌐'} {detail.platform}</span>
              <span><StateChip t={detail} /></span>
              {detail.retry_count ? <span>重试 {detail.retry_count} 次</span> : null}
              {detail.images_count ? <span>配图 {detail.images_count} 张</span> : null}
              <span>{detail.created_at}</span>
            </div>
            <div className="pkw-detail-url">{detail.url}</div>
            {detail.note_path ? <div className="pkw-detail-note">📝 {detail.note_path}</div> : null}
            {detail.error ? <div className="pkw-detail-err">{detail.error}</div> : null}
            <div className="pkw-detail-logs">
              {(detail.logs || []).map((l, i) => (
                <div key={i} className={`pkw-detail-log ${l.level}`}>
                  <span className="pkw-log-ts">{l.ts}</span>
                  <span className={`pkw-log-lv ${l.level}`}>{l.level}</span>
                  <span className="pkw-log-msg">{l.message}</span>
                </div>
              ))}
            </div>
          </aside>
        </div>
      ) : null}
    </section>
  )
}
