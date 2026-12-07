import { useEffect, useRef, useState } from 'react'
import { apiGet, apiPost, openLinkNote } from '../api'
import { ChartIcon, FileIcon, PlusIcon } from '../icons'

/**
 * Dataview 可视化查询卡（用户拍板规格）：
 * - 条件行：文件夹（属于/不属于）/ 标签（包含/不包含）/ 文件名称（包含/不包含/等于）/
 *   创建时间·修改时间（今天/最近7天/30天/90天/自定义）/ 自定义字段（Vault frontmatter 自动识别）
 * - 条件关系：AND / OR
 * - 结果：只显示生成的笔记名称 + 状态（成功/失败）；笔记名默认「Dataview查询+时间戳」
 */

interface Meta {
  total: number
  tags: string[]
  folders: string[]
  statuses: string[]
  fields: string[]
}

type CondType = 'folder' | 'tag' | 'filename' | 'ctime' | 'mtime' | 'field'

interface Cond {
  id: number
  type: CondType
  folders: string[]
  folderMode: 'in' | 'notin'
  tags: string[]
  tagMode: 'in' | 'notin'
  filename: string
  filenameMode: 'contains' | 'notcontains' | 'equals'
  range: 'today' | 'week' | 'd30' | 'd90' | 'custom'
  start: string
  end: string
  fieldName: string
  fieldOp: 'contains' | 'equals' | 'exists'
  fieldValue: string
}

const TYPE_LABEL: Record<CondType, string> = {
  folder: '文件夹', tag: '标签', filename: '文件名称',
  ctime: '创建时间', mtime: '修改时间', field: '自定义字段',
}

const RANGE_LABEL: Record<string, string> = {
  today: '今天', week: '最近7天', d30: '最近30天', d90: '最近90天', custom: '自定义',
}

let _id = 0
function newCond(type: CondType): Cond {
  _id += 1
  return { id: _id, type, folders: [], folderMode: 'in', tags: [], tagMode: 'in',
           filename: '', filenameMode: 'contains', range: 'week', start: '', end: '',
           fieldName: '', fieldOp: 'contains', fieldValue: '' }
}

function condToLeaf(c: Cond): Record<string, unknown> | null {
  switch (c.type) {
    case 'folder':
      return c.folders.length ? { type: 'folder', values: c.folders,
        mode: c.folderMode === 'in' ? 'include' : 'exclude' } : null
    case 'tag':
      return c.tags.length ? { type: 'tag', values: c.tags,
        mode: c.tagMode === 'in' ? 'include' : 'exclude' } : null
    case 'filename':
      return c.filename.trim() ? { type: 'filename', value: c.filename.trim(),
        op: c.filenameMode } : null
    case 'ctime':
    case 'mtime':
      if (c.range === 'custom' && !c.start && !c.end) return null
      return { type: 'time', field: c.type, range: c.range, start: c.start, end: c.end }
    case 'field':
      if (!c.fieldName || (c.fieldOp !== 'exists' && !c.fieldValue.trim())) return null
      return { type: 'field', name: c.fieldName, op: c.fieldOp, value: c.fieldValue.trim() }
  }
}

interface Result { ok: boolean; name: string; path?: string; error?: string }

export function DataviewCard() {
  const [meta, setMeta] = useState<Meta | null>(null)
  const [conds, setConds] = useState<Cond[]>([])
  const [logic, setLogic] = useState<'AND' | 'OR'>('AND')
  const [busy, setBusy] = useState(false)
  const [notice, setNotice] = useState<string | null>(null)
  const [result, setResult] = useState<Result | null>(null)
  const addMenuRef = useRef<HTMLDivElement>(null)

  useEffect(() => {
    void (async () => {
      try { setMeta(await apiGet('/dataview/meta')) } catch { setMeta(null) }
    })()
  }, [])

  const addCond = (type: CondType) => {
    setConds((prev) => [...prev, newCond(type)])
  }

  const updateCond = (id: number, patch: Partial<Cond>) => {
    setConds((prev) => prev.map((c) => (c.id === id ? { ...c, ...patch } : c)))
  }

  const removeCond = (id: number) => setConds((prev) => prev.filter((c) => c.id !== id))

  const buildTree = () => {
    const leaves = conds.map(condToLeaf).filter(Boolean)
    if (leaves.length === 0) return null
    if (leaves.length === 1) return leaves[0]
    return { op: logic, children: leaves }
  }

  const conditionSummary = () => {
    const parts = conds.map((c) => {
      const mode = ('folderMode' in c && c.folderMode) || ('tagMode' in c && c.tagMode)
      const rel = (c.type === 'folder') ? (c.folderMode === 'in' ? '属于' : '不属于')
        : (c.type === 'tag') ? (c.tagMode === 'in' ? '包含' : '不包含')
        : (c.type === 'filename') ? ({ contains: '包含', notcontains: '不包含', equals: '等于' } as Record<string, string>)[c.filenameMode]
        : ''
      switch (c.type) {
        case 'folder': return `文件夹${rel} ${c.folders.join('/') || '(未选)'}`
        case 'tag': return `标签${rel} ${c.tags.map((t) => '#' + t).join('/') || '(未选)'}`
        case 'filename': return `文件名称${rel} "${c.filename || '(未填)'}"`
        case 'ctime': return `创建时间 ${RANGE_LABEL[c.range] || ''}${c.range === 'custom' ? ` ${c.start}~${c.end}` : ''}`
        case 'mtime': return `修改时间 ${RANGE_LABEL[c.range] || ''}${c.range === 'custom' ? ` ${c.start}~${c.end}` : ''}`
        case 'field': return `字段 ${c.fieldName} ${c.fieldOp === 'exists' ? '存在' : `${c.fieldOp} "${c.fieldValue}"`}`
      }
    })
    return parts.join(` ${logic} `)
  }

  const onCreate = async () => {
    if (conds.length === 0) { setNotice('请先添加至少一个筛选条件'); return }
    setBusy(true)
    setNotice(null)
    setResult(null)
    try {
      const r = await apiPost<{ note_path: string; name: string }>('/dataview/note', {
        name: '',  // 后端生成「Dataview查询+时间戳」
        description: conditionSummary(),
        tree: buildTree(),
        sort_field: 'mtime',
        sort_dir: 'DESC',
        condition_summary: conditionSummary(),
      })
      setResult({ ok: true, name: r.name, path: r.note_path })
      void openLinkNote(r.note_path).catch(() => {})
    } catch (e) {
      setResult({ ok: false, name: 'Dataview查询', error: (e as Error).message })
    } finally {
      setBusy(false)
    }
  }

  const renderCond = (c: Cond) => (
    <div key={c.id} className="pkw-cf-row">
      <span className="pkw-cf-type">{TYPE_LABEL[c.type]}</span>
      {c.type === 'folder' || c.type === 'tag' ? (
        <>
          <select className="pkw-input pkw-cf-mode"
            value={c.type === 'folder' ? c.folderMode : c.tagMode}
            onChange={(e) => updateCond(c.id, c.type === 'folder'
              ? { folderMode: e.target.value as 'in' | 'notin' }
              : { tagMode: e.target.value as 'in' | 'notin' })}>
            <option value="in">{c.type === 'folder' ? '属于' : '包含'}</option>
            <option value="notin">{c.type === 'folder' ? '不属于' : '不包含'}</option>
          </select>
          {c.type === 'folder' ? (
            <select className="pkw-input pkw-cf-val" multiple={false} size={1}
              value={c.folders[0] || ''}
              onChange={(e) => updateCond(c.id, { folders: e.target.value ? [e.target.value] : [] })}>
              <option value="">选择文件夹…</option>
              {(meta?.folders || []).map((f) => (
                <option key={f} value={f}>{f}</option>
              ))}
            </select>
          ) : (
            <div className="pkw-chips pkw-cf-chips">
              {(meta?.tags || []).slice(0, 10).map((t) => {
                const clean = t.replace(/^#/, '')
                return (
                  <button key={t} type="button"
                    className={`pkw-chip pkw-chip-btn${c.tags.includes(clean) ? ' sel' : ''}`}
                    onClick={() => updateCond(c.id, {
                      tags: c.tags.includes(clean) ? c.tags.filter((x) => x !== clean) : [...c.tags, clean],
                    })}>
                    {t}
                  </button>
                )
              })}
            </div>
          )}
        </>
      ) : null}
      {c.type === 'filename' ? (
        <>
          <select className="pkw-input pkw-cf-mode" value={c.filenameMode}
            onChange={(e) => updateCond(c.id, { filenameMode: e.target.value as Cond['filenameMode'] })}>
            <option value="contains">包含</option>
            <option value="notcontains">不包含</option>
            <option value="equals">等于</option>
          </select>
          <input className="pkw-input pkw-cf-val" value={c.filename}
            onChange={(e) => updateCond(c.id, { filename: e.target.value })}
            placeholder="文件名关键字" />
        </>
      ) : null}
      {c.type === 'ctime' || c.type === 'mtime' ? (
        <>
          <select className="pkw-input pkw-cf-mode" value={c.range}
            onChange={(e) => updateCond(c.id, { range: e.target.value as Cond['range'] })}>
            {Object.entries(RANGE_LABEL).map(([k, v]) => (
              <option key={k} value={k}>{v}</option>
            ))}
          </select>
          {c.range === 'custom' ? (
            <>
              <input type="date" className="pkw-input pkw-cf-date" value={c.start}
                onChange={(e) => updateCond(c.id, { start: e.target.value })} />
              <span className="pkw-cf-sep">~</span>
              <input type="date" className="pkw-input pkw-cf-date" value={c.end}
                onChange={(e) => updateCond(c.id, { end: e.target.value })} />
            </>
          ) : null}
        </>
      ) : null}
      {c.type === 'field' ? (
        <>
          <select className="pkw-input pkw-cf-mode" value={c.fieldName}
            onChange={(e) => updateCond(c.id, { fieldName: e.target.value })}>
            <option value="">选择字段…</option>
            {(meta?.fields || []).map((f) => (
              <option key={f} value={f}>{f}</option>
            ))}
          </select>
          <select className="pkw-input pkw-cf-mode" value={c.fieldOp}
            onChange={(e) => updateCond(c.id, { fieldOp: e.target.value as Cond['fieldOp'] })}>
            <option value="contains">包含</option>
            <option value="equals">等于</option>
            <option value="exists">存在</option>
          </select>
          {c.fieldOp !== 'exists' ? (
            <input className="pkw-input pkw-cf-val" value={c.fieldValue}
              onChange={(e) => updateCond(c.id, { fieldValue: e.target.value })}
              placeholder="字段值" />
          ) : null}
        </>
      ) : null}
      <button type="button" className="pkw-btn subtle sm" title="删除此条件"
        onClick={() => removeCond(c.id)}>✕</button>
    </div>
  )

  return (
    <section className="pkw-card">
      <div className="pkw-card-head">
        <span className="pkw-card-icon"><ChartIcon /></span>
        <h2>Dataview 可视化查询</h2>
        <div className="pkw-card-actions">
          <span className="pkw-know-hint">{meta ? `索引 ${meta.total} 篇 · 字段 ${meta.fields.length} 个` : '索引加载中…'}</span>
        </div>
      </div>

      <div className="pkw-cf-zone">
        {conds.length > 1 ? (
          <div className="pkw-field-row">
            <span className="pkw-field-label">条件关系</span>
            <div className="pkw-seg">
              <button type="button" className={logic === 'AND' ? 'active' : ''}
                onClick={() => setLogic('AND')}>AND（全部满足）</button>
              <button type="button" className={logic === 'OR' ? 'active' : ''}
                onClick={() => setLogic('OR')}>OR（任一满足）</button>
            </div>
          </div>
        ) : null}
        {conds.map(renderCond)}
        <div className="pkw-cf-add" ref={addMenuRef}>
          <span className="pkw-btn subtle sm pkw-cf-add-label"><PlusIcon /> 添加条件：</span>
          {(Object.keys(TYPE_LABEL) as CondType[]).map((t) => (
            <button key={t} type="button" className="pkw-btn subtle sm" onClick={() => addCond(t)}>
              {TYPE_LABEL[t]}
            </button>
          ))}
        </div>
      </div>

      <div className="pkw-know-actions">
        <button type="button" className="pkw-btn primary" onClick={onCreate} disabled={busy}>
          <FileIcon /> {busy ? '生成中…' : '生成查询笔记'}
        </button>
        <span className="pkw-know-hint">笔记名默认「Dataview查询+时间戳」，写入 05_Dashboards</span>
      </div>

      {notice ? <div className="pkw-link-notice">{notice}</div> : null}

      {result ? (
        <div className={`pkw-know-preview-row pkw-know-result ${result.ok ? 'ok' : 'err'}`}>
          <span className="pkw-preview-title">{result.name}</span>
          <span className={`pkw-tst ${result.ok ? 'ok' : 'err'}`}>
            {result.ok ? '成功' : '失败'}
          </span>
          {result.ok ? (
            <>
              <span className="pkw-know-path">{result.path}</span>
              <button type="button" className="pkw-btn subtle sm"
                onClick={() => void openLinkNote(result.path || '').catch((e) => setNotice((e as Error).message))}>
                打开笔记
              </button>
            </>
          ) : (
            <span className="pkw-know-fail-err">{result.error}</span>
          )}
        </div>
      ) : null}
    </section>
  )
}
