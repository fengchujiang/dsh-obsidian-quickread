import { useCallback, useEffect, useRef, useState } from 'react'
import { apiGet, apiPost, apiPut, openLinkNote } from '../api'
import { BookIcon, PlusIcon, SparkleIcon } from '../icons'

/** 知识归纳（改版）：原文 + Obsidian 笔记选择 → 后台知识专题任务。 */

interface NoteRow {
  path: string
  title: string
  folder: string
  tags: string[]
  ctime: string
  mtime: string
  created_field: string
  has_source: boolean
  source_count: number
  words: number
}

interface NotesResp {
  notes: NoteRow[]
  total: number
  folders: string[]
  tags: string[]
  with_source: number
}

interface QuickResp {
  range: string
  notes: NoteRow[]
  total: number
  with_source: number
  without_source: number
  source_count: number
}

interface JobOutput {
  kind: string
  title: string
  path: string
  status: string
  error?: string
}

interface Job {
  id: string
  mode: string
  status: 'pending' | 'running' | 'success' | 'partial_success' | 'failed' | 'cancelled'
  stage: string
  progress: number
  error?: string
  outputs: JobOutput[]
  note_paths: string[]
  created_at: string
  finished_at?: string
  elapsed_seconds?: number
}

const MODE_LABEL: Record<string, string> = {
  manual: '手动', today: '今天', '7d': '近7天', '30d': '近30天',
}

/** 用户规格：界面只显示三种最终状态（生成中/成功/失败）。 */
function displayStatus(j: Job): { label: string; cls: string } {
  if (j.status === 'pending' || j.status === 'running') return { label: '生成中', cls: 'run' }
  if (j.status === 'success' || j.status === 'partial_success') return { label: '成功', cls: 'ok' }
  return { label: '失败', cls: 'err' }
}

function fmtElapsed(sec?: number): string {
  const s = Math.max(0, Math.round(sec || 0))
  const m = Math.floor(s / 60)
  return m > 0 ? `${m}分${s % 60}秒` : `${s}秒`
}

function fmtTime(s: string): string {
  return (s || '').replace('T', ' ').slice(5, 16)
}

/* ---------- 笔记选择弹窗 ---------- */

function NotePicker({ onConfirm, onClose }: {
  onConfirm: (paths: string[]) => void
  onClose: () => void
}) {
  const [data, setData] = useState<NotesResp | null>(null)
  const [q, setQ] = useState('')
  const [folder, setFolder] = useState('')
  const [tag, setTag] = useState('')
  const [srcFilter, setSrcFilter] = useState('')
  const [sort, setSort] = useState('mtime')
  const [sel, setSel] = useState<Set<string>>(new Set())
  const [loading, setLoading] = useState(true)

  const load = useCallback(async () => {
    setLoading(true)
    try {
      const p = new URLSearchParams()
      if (q) p.set('q', q)
      if (folder) p.set('folder', folder)
      if (tag) p.set('tag', tag)
      if (srcFilter) p.set('has_source', srcFilter)
      if (sort) p.set('sort', sort)
      setData(await apiGet<NotesResp>(`/knowledge/notes?${p}`))
    } catch { /* ignore */ }
    setLoading(false)
  }, [q, folder, tag, srcFilter, sort])

  useEffect(() => { void load() }, [load])

  const toggle = (path: string) => {
    setSel((prev) => {
      const next = new Set(prev)
      if (next.has(path)) next.delete(path)
      else next.add(path)
      return next
    })
  }

  const selectAll = () => {
    if (!data) return
    setSel(new Set(data.notes.map((n) => n.path)))
  }

  return (
    <div className="pkw-modal-mask" onClick={onClose}>
      <div className="pkw-modal" onClick={(e) => e.stopPropagation()}>
        <div className="pkw-modal-head">
          <span>选择 Obsidian 笔记</span>
          <button type="button" className="pkw-btn subtle sm" onClick={onClose}>✕</button>
        </div>
        <div className="pkw-np-filters">
          <input className="pkw-input" placeholder="搜索标题或路径…" value={q}
            onChange={(e) => setQ(e.target.value)} />
          <select className="pkw-input" value={folder} onChange={(e) => setFolder(e.target.value)}>
            <option value="">全部文件夹</option>
            {(data?.folders || []).map((f) => <option key={f} value={f}>{f}</option>)}
          </select>
          <select className="pkw-input" value={tag} onChange={(e) => setTag(e.target.value)}>
            <option value="">全部标签</option>
            {(data?.tags || []).map((t) => <option key={t} value={t}>{t}</option>)}
          </select>
          <select className="pkw-input" value={srcFilter} onChange={(e) => setSrcFilter(e.target.value)}>
            <option value="">全部来源</option>
            <option value="1">有 source</option>
            <option value="0">无 source</option>
          </select>
          <select className="pkw-input" value={sort} onChange={(e) => setSort(e.target.value)}>
            <option value="mtime">按修改时间</option>
            <option value="ctime">按创建时间</option>
            <option value="title">按标题</option>
          </select>
        </div>
        <div className="pkw-np-list">
          {loading ? (
            <div className="pkw-np-empty">加载中…</div>
          ) : !data || data.notes.length === 0 ? (
            <div className="pkw-np-empty">没有符合条件的笔记</div>
          ) : data.notes.map((n) => (
            <label key={n.path} className="pkw-np-row">
              <input type="checkbox" checked={sel.has(n.path)} onChange={() => toggle(n.path)} />
              <span className="pkw-np-title">{n.title || n.path}</span>
              <span className="pkw-np-folder">{n.folder}</span>
              <span className={`pkw-np-src ${n.has_source ? 'yes' : 'no'}`}>
                {n.has_source ? `source×${n.source_count}` : '无 source'}
              </span>
              <span className="pkw-np-date">{(n.mtime || '').slice(0, 10)}</span>
            </label>
          ))}
        </div>
        <div className="pkw-np-foot">
          <button type="button" className="pkw-btn subtle sm" onClick={selectAll}>全选当前</button>
          <button type="button" className="pkw-btn subtle sm"
            onClick={() => setSel(new Set())}>清空</button>
          <span className="pkw-np-count">已选 {sel.size} / {data?.total ?? 0} 篇</span>
          <button type="button" className="pkw-btn primary"
            disabled={sel.size === 0}
            onClick={() => { onConfirm(Array.from(sel)); onClose() }}>
            确认选择
          </button>
        </div>
      </div>
    </div>
  )
}

/* ---------- 快捷整理确认弹窗 ---------- */

function QuickConfirm({ range, data, onConfirm, onClose }: {
  range: string
  data: QuickResp
  onConfirm: (paths: string[]) => void
  onClose: () => void
}) {
  return (
    <div className="pkw-modal-mask" onClick={onClose}>
      <div className="pkw-modal" onClick={(e) => e.stopPropagation()}>
        <div className="pkw-modal-head">
          <span>{MODE_LABEL[range]}笔记（{data.total} 篇）</span>
          <button type="button" className="pkw-btn subtle sm" onClick={onClose}>✕</button>
        </div>
        <div className="pkw-quick-meta">
          有 source：<b>{data.with_source}</b> · 无 source：<b>{data.without_source}</b>
          · 原始资料共 <b>{data.source_count}</b> 条
        </div>
        <div className="pkw-np-list">
          {data.notes.map((n) => (
            <div key={n.path} className="pkw-np-row">
              <span className="pkw-np-title">{n.title || n.path}</span>
              <span className="pkw-np-date">{n.matched_date}</span>
              <span className={`pkw-np-src ${n.has_source ? 'yes' : 'no'}`}>
                {n.has_source ? `source×${n.source_count}` : '无 source'}
              </span>
            </div>
          ))}
        </div>
        <div className="pkw-np-foot">
          <button type="button" className="pkw-btn primary"
            disabled={data.notes.length === 0}
            onClick={() => { onConfirm(data.notes.map((n) => n.path)); onClose() }}>
            开始整理
          </button>
        </div>
      </div>
    </div>
  )
}

/* ---------- 主卡片 ---------- */

export function KnowledgeCard() {
  const [text, setText] = useState('')
  const [selected, setSelected] = useState<string[]>([])
  const [showPicker, setShowPicker] = useState(false)
  const [quickRange, setQuickRange] = useState<string | null>(null)
  const [quickData, setQuickData] = useState<QuickResp | null>(null)
  const [jobs, setJobs] = useState<Job[]>([])
  const [busy, setBusy] = useState(false)
  const [notice, setNotice] = useState<string | null>(null)
  /** 提示类型：ok=操作成功（绿色），err=失败（红色）。 */
  const [noticeKind, setNoticeKind] = useState<'ok' | 'err'>('err')
  const [showAllJobs, setShowAllJobs] = useState(false)
  // 卡片内联设置：整理模式 / 发散深度（与设置页同源，改动即保存）
  const [mode, setMode] = useState<'incremental' | 'fresh'>('incremental')
  const [depth, setDepth] = useState<'source_based' | 'external_enhanced'>('source_based')
  const [savingCfg, setSavingCfg] = useState(false)
  const taRef = useRef<HTMLTextAreaElement>(null)

  // 读取当前设置（首次加载同步）
  useEffect(() => {
    void (async () => {
      try {
        const r = await apiGet<{ values: Record<string, unknown> }>('/settings')
        const v = r.values || {}
        if (v['knowledge.mode'] === 'fresh' || v['knowledge.mode'] === 'incremental') {
          setMode(v['knowledge.mode'] as 'incremental' | 'fresh')
        }
        if (v['knowledge.depth'] === 'external_enhanced' || v['knowledge.depth'] === 'source_based') {
          setDepth(v['knowledge.depth'] as 'source_based' | 'external_enhanced')
        }
      } catch { /* 后端离线时保持默认值 */ }
    })()
  }, [])

  /** 保存单个设置项（立即生效，与设置页共享同一存储） */
  const saveSetting = async (key: string, value: string) => {
    setSavingCfg(true)
    try {
      await apiPut('/settings', { values: { [key]: value } })
    } catch (e) {
      setNoticeKind('err')
      setNotice(`保存失败：${(e as Error).message}`)
    } finally {
      setSavingCfg(false)
    }
  }

  const changeMode = (v: 'incremental' | 'fresh') => {
    setMode(v)
    void saveSetting('knowledge.mode', v)
  }
  const changeDepth = (v: 'source_based' | 'external_enhanced') => {
    setDepth(v)
    void saveSetting('knowledge.depth', v)
  }

  const loadJobs = useCallback(async () => {
    try {
      const r = await apiGet<{ jobs: Job[] }>('/knowledge/jobs?limit=20')
      setJobs(r.jobs)
    } catch { /* ignore */ }
  }, [])

  useEffect(() => {
    void loadJobs()
    const t = setInterval(loadJobs, 3000)
    return () => clearInterval(t)
  }, [loadJobs])

  const loadQuick = async (range: string) => {
    setBusy(true)
    try {
      setQuickData(await apiGet<QuickResp>(`/knowledge/quick-range?range=${range}`))
      setQuickRange(range)
    } catch (e) {
      setNoticeKind('err')
      setNotice((e as Error).message)
    } finally {
      setBusy(false)
    }
  }

  const createJob = async (mode: string, raw: string, paths: string[], force = false) => {
    setBusy(true)
    setNotice(null)
    try {
      await apiPost('/knowledge/jobs', { mode, raw_text: raw, note_paths: paths, force })
      setText('')
      setSelected([])
      await loadJobs()
      setNotice(null)
    } catch (e) {
      setNoticeKind('err')
      setNotice((e as Error).message)
    } finally {
      setBusy(false)
    }
  }

  const retryJob = async (id: string) => {
    setBusy(true)
    try { await apiPost(`/knowledge/jobs/${id}/retry`); await loadJobs() }
    catch (e) { setNoticeKind('err'); setNotice((e as Error).message) }
    finally { setBusy(false) }
  }

  const cancelJob = async (id: string) => {
    setBusy(true)
    try { await apiPost(`/knowledge/jobs/${id}/cancel`); await loadJobs() }
    catch (e) { setNoticeKind('err'); setNotice((e as Error).message) }
    finally { setBusy(false) }
  }

  const openInObsidian = (path: string) => {
    void openLinkNote(path).catch(() => { /* 静默 */ })
  }

  const canStart = (text.trim().length > 0 || selected.length > 0) && !busy
  // 列表条数上限（用户规格）：默认 2 条，展开后最多 10 条
  const JOBS_COLLAPSED = 2
  const JOBS_EXPANDED = 10
  const visibleJobs = jobs.slice(0, showAllJobs ? JOBS_EXPANDED : JOBS_COLLAPSED)

  return (
    <section className="pkw-card">
      <div className="pkw-card-head">
        <span className="pkw-card-icon"><BookIcon /></span>
        <h2>知识归纳</h2>
        <div className="pkw-card-actions">
          <span className="pkw-know-hint">原文 + 笔记 → 知识专题</span>
        </div>
      </div>

      {/* 原文输入（紧凑） */}
      <textarea
        ref={taRef}
        className="pkw-textarea pkw-know-ta"
        rows={3}
        placeholder="粘贴需要整理的原始内容（可选），或从下方选择 Obsidian 笔记…"
        value={text}
        onChange={(e) => setText(e.target.value)}
      />

      {/* 笔记选择 + 快捷整理（同一行，紧凑） */}
      <div className="pkw-know-toolbar">
        <button type="button" className="pkw-btn subtle sm"
          onClick={() => setShowPicker(true)}>
          <PlusIcon /> 选择笔记
        </button>
        {selected.length > 0 && (
          <span className="pkw-know-selcount">已选 {selected.length} 篇</span>
        )}
        <span className="pkw-know-quick-label">快捷：</span>
        <button type="button" className="pkw-btn subtle sm" disabled={busy}
          onClick={() => void loadQuick('today')}>今天</button>
        <button type="button" className="pkw-btn subtle sm" disabled={busy}
          onClick={() => void loadQuick('7d')}>7天</button>
        <button type="button" className="pkw-btn subtle sm" disabled={busy}
          onClick={() => void loadQuick('30d')}>30天</button>
        {/* L1 主按钮：与「链接收藏·开始处理」同层级（design.md §4.1） */}
        <button type="button" className="pkw-btn primary pkw-know-start"
          disabled={!canStart}
          onClick={() => void createJob('manual', text, selected)}>
          <SparkleIcon /> {busy ? '提交中…' : '开始整理'}
        </button>
      </div>

      {/* 内联设置：整理模式 / 发散深度（与设置页同源，改动即保存） */}
      <div className="pkw-know-cfg">
        <span className="pkw-know-cfg-label">整理模式</span>
        <div className="pkw-seg">
          <button type="button" className={mode === 'incremental' ? 'active' : ''}
            disabled={savingCfg}
            onClick={() => changeMode('incremental')}
            title="识别之前的专题成果，只整理新增/变化内容并更新已有专题">
            增量整理
          </button>
          <button type="button" className={mode === 'fresh' ? 'active' : ''}
            disabled={savingCfg}
            onClick={() => changeMode('fresh')}
            title="忽略历史，全部重新归纳">
            全新整理
          </button>
        </div>
        <span className="pkw-know-cfg-label">发散深度</span>
        <div className="pkw-seg">
          <button type="button" className={depth === 'source_based' ? 'active' : ''}
            disabled={savingCfg}
            onClick={() => changeDepth('source_based')}
            title="以原始资料总结为主，增加交叉分析与知识扩展">
            以原资料为主
          </button>
          <button type="button" className={depth === 'external_enhanced' ? 'active' : ''}
            disabled={savingCfg}
            onClick={() => changeDepth('external_enhanced')}
            title="深入跨领域关联与机会发现，允许引入外部理论与案例">
            外部知识补充
          </button>
        </div>
      </div>
      {/* 提示：区分「选中成功」与「错误」（旧版统一红色，选中提示会被误认为报错） */}
      {notice ? (
        <div className={`pkw-know-notice${noticeKind === 'ok' ? ' ok' : ''}`}>{notice}</div>
      ) : null}

      {/* 任务列表 */}
      {jobs.length > 0 ? (
        <div className="pkw-know-jobs">
          <div className="pkw-know-jobs-head">
            <span>整理任务</span>
            {jobs.length > JOBS_COLLAPSED && (
              <button type="button" className="pkw-btn subtle sm"
                onClick={() => setShowAllJobs((v) => !v)}>
                {showAllJobs ? '收起' : `查看全部 ${Math.min(jobs.length, JOBS_EXPANDED)} 条`}
              </button>
            )}
          </div>
          {visibleJobs.map((j) => {
            const st = displayStatus(j)
            return (
              <div key={j.id} className="pkw-know-job">
                <div className="pkw-know-job-row">
                  <span className={`pkw-know-status ${st.cls}`}>{st.label}</span>
                  <span className="pkw-know-job-mode">{MODE_LABEL[j.mode] || j.mode}</span>
                  <span className="pkw-know-job-note-count">
                    {j.note_paths?.length ? `${j.note_paths.length} 篇` : '原文'}
                  </span>
                  <span className="pkw-know-job-time">{fmtTime(j.created_at)}</span>
                </div>
                {j.status === 'running' || j.status === 'pending' ? (
                  <div className="pkw-know-job-stage">
                    <span className="pkw-know-progress-bar">
                      <span style={{ width: `${Math.round((j.progress || 0) * 100)}%` }} />
                    </span>
                    <span className="pkw-know-stage-text">{j.stage || '准备中'}</span>
                    <span className="pkw-know-elapsed">总耗时 {fmtElapsed(j.elapsed_seconds)}</span>
                  </div>
                ) : null}
                {j.outputs && j.outputs.length > 0 ? (
                  <div className="pkw-know-job-outputs">
                    {j.outputs.map((o, i) => (
                      <span key={i} className="pkw-know-out ok">
                        <button type="button" className="pkw-know-out-link"
                          onClick={() => void openInObsidian(o.path)}>
                          {o.kind === 'article' ? '📄 知识归纳' : '🧠 思维导图'}
                        </button>
                      </span>
                    ))}
                  </div>
                ) : null}
                <div className="pkw-know-job-ops">
                  {(j.status === 'pending' || j.status === 'running') && (
                    <button type="button" className="pkw-btn subtle xs"
                      onClick={() => void cancelJob(j.id)}>取消</button>
                  )}
                  {j.status === 'failed' && (
                    <button type="button" className="pkw-btn subtle xs"
                      onClick={() => void retryJob(j.id)}>重试</button>
                  )}
                  {(j.status === 'success' || j.status === 'partial_success') && (
                    <span className="pkw-know-done-time">
                      完成 {fmtTime(j.finished_at || '')} · 耗时 {fmtElapsed(j.elapsed_seconds)}
                    </span>
                  )}
                </div>
              </div>
            )
          })}
        </div>
      ) : null}

      {/* 弹窗 */}
      {showPicker && (
        <NotePicker
          onConfirm={(paths) => {
            setSelected(paths)
            setShowPicker(false)
            if (paths.length > 0) {
              // 明确告知下一步（旧版确认后无任何反馈，用户以为流程中断）
              setNoticeKind('ok')
              setNotice(`已选择 ${paths.length} 篇笔记，点右侧「开始整理」即可生成知识专题`)
            }
          }}
          onClose={() => setShowPicker(false)}
        />
      )}
      {quickRange && quickData && (
        <QuickConfirm
          range={quickRange}
          data={quickData}
          onConfirm={(paths) => void createJob(quickRange, '', paths)}
          onClose={() => setQuickRange(null)}
        />
      )}
    </section>
  )
}
