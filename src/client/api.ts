/** 前后端 API 契约（Phase 2 范围：宿主状态 + 反代包络）。 */

export interface HostStatus {
  status: 'stopped' | 'starting' | 'ready' | 'down'
  port: number
  pid: number | null
  restarts: number
  lastError: string | null
  startedAt: string | null
  readyAt: string | null
  lastHealthAt: string | null
  backendDir: string
  pythonExecutable: string
}

export interface PkwEnvelope<T> {
  ok: boolean
  data?: T
  error?: { code: string; message: string; details?: unknown }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(path, init)
  const body = (await res.json().catch(() => null)) as PkwEnvelope<T> | null
  if (!body) throw new Error(`HTTP ${res.status}（响应不是 JSON 包络）`)
  if (!body.ok) {
    const message = body.error ? `${body.error.message}（${body.error.code}）` : `HTTP ${res.status}`
    throw new Error(message)
  }
  return body.data as T
}

/** 宿主本地端点：后端进程状态。 */
export function fetchHostStatus(): Promise<HostStatus> {
  return request<HostStatus>('/pkw/host/status')
}

/** 宿主本地端点：重启后端进程。 */
export function restartBackend(): Promise<{ restarting: boolean }> {
  return request<{ restarting: boolean }>('/pkw/host/restart', { method: 'POST' })
}

/** 读取后端进程输出（诊断用）。stream: stdout | stderr。 */
export function fetchHostLogs(stream: 'stdout' | 'stderr', offset: number): Promise<{ text: string; nextOffset: number; lossy: boolean; note?: string }> {
  return request(`/pkw/host/logs?stream=${stream}&offset=${offset}`)
}

/**
 * 宿主本地端点：由 **DSH 主进程（Node）** 直接拉起 CLI 桥（0.20.1）。
 *
 * ⚠️ 必须用 `request` 而不是 `apiPost`：`apiPost` 会自动拼 `/pkw/api/v1` 前缀，
 * 那样会打到 Python 后端（没有该路由 → 404），宿主永远不会被调用。
 *
 * 宿主会在 spawn 前先杀掉占用 8795 的旧桥（后端拉的那个 CLI 不通的坏桥），
 * 因此返回 `killedStale` 表示替换掉几个旧进程。
 */
export function startBridgeFromHost(): Promise<{
  ok: boolean
  pid: number | null
  python: string
  killedStale?: number
}> {
  return request('/pkw/host/start-bridge', { method: 'POST' })
}

/** 后端业务 API（经宿主反代，Token 由宿主自动附加）。 */
export async function apiGet<T>(path: string): Promise<T> {
  return request<T>(`/pkw/api/v1${path}`)
}

export async function apiPost<T>(path: string, payload?: unknown): Promise<T> {
  return request<T>(`/pkw/api/v1${path}`, {
    method: 'POST',
    headers: { 'content-type': 'application/json' },
    body: payload === undefined ? undefined : JSON.stringify(payload),
  })
}

export async function apiPut<T>(path: string, payload: unknown): Promise<T> {
  return request<T>(`/pkw/api/v1${path}`, {
    method: 'PUT',
    headers: { 'content-type': 'application/json' },
    body: JSON.stringify(payload),
  })
}

export async function apiDelete<T>(path: string): Promise<T> {
  return request<T>(`/pkw/api/v1${path}`, { method: 'DELETE' })
}

/* ---- 设置中心 ---- */

export interface SettingSpec {
  type: 'string' | 'int' | 'float' | 'bool' | 'json'
  category: string
  sensitive: boolean
  default?: unknown
  options?: string[]
  /** 字段帮助文案（悬停 ⓘ 显示如何获取/如何填写） */
  help?: string
}

export interface SettingsPayload {
  values: Record<string, unknown>
}

export interface SettingsResponse {
  values: Record<string, unknown>
  spec: Record<string, SettingSpec>
}

export interface SettingsSaveResponse {
  saved: string[]
  errors: string[]
  masked: Record<string, unknown>
}

export function fetchSettings(): Promise<SettingsResponse> {
  return apiGet<SettingsResponse>('/settings')
}

export function saveSettings(values: Record<string, unknown>): Promise<SettingsSaveResponse> {
  return apiPut<SettingsSaveResponse>('/settings', { values })
}

/* ---- 链接收藏 ---- */

export type LinkState = 'queued' | 'running' | 'done' | 'duplicate' | 'error'

export interface LinkTask {
  id: string
  url: string
  url_norm?: string
  platform: string
  state: LinkState
  stage: string | null
  progress: number
  title: string | null
  note_path: string | null
  error: string | null
  manual: number
  retry_count: number
  tags: string | null
  images_count?: number
  created_at: string
  finished_at: string | null
}

export interface LinkTaskDetail extends LinkTask {
  logs?: { level: string; ts: string; message: string }[]
}

export interface LinksStatus {
  cli_ok: boolean | null
  cli_msg: string
  ai_key_set: boolean
  sessdata_set: boolean
  douyin_cookie_set: boolean
  douyin_api_ok: boolean
  xhs_cookie_set: boolean
  vault: string
  vault_path: string
  archive_dir: string
}

export interface SubmitResult {
  added: { id: string; url: string; platform: string }[]
  skipped: { url: string; reason: string }[]
}

export function submitLinks(rawText: string): Promise<SubmitResult> {
  return apiPost<SubmitResult>('/links/submit', { raw_text: rawText })
}

export function fetchLinkTasks(state?: string, limit = 100): Promise<{ tasks: LinkTask[] }> {
  const q = state ? `?state=${encodeURIComponent(state)}&limit=${limit}` : `?limit=${limit}`
  return apiGet<{ tasks: LinkTask[] }>(`/links/tasks${q}`)
}

export function fetchLinkTaskDetail(id: string): Promise<LinkTaskDetail> {
  return apiGet<LinkTaskDetail>(`/links/tasks/${id}`)
}

export function retryLinkTask(id: string): Promise<{ retried: boolean }> {
  return apiPost<{ retried: boolean }>(`/links/tasks/${id}/retry`)
}

export function deleteLinkTask(id: string): Promise<{ deleted: boolean }> {
  return apiDelete<{ deleted: boolean }>(`/links/tasks/${id}`)
}

export function clearLinks(scope: 'finished' | 'manual' | 'all'): Promise<{ deleted: number }> {
  return apiPost<{ deleted: number }>('/links/clear', { scope })
}

export function fetchLinksStatus(): Promise<LinksStatus> {
  return apiGet<LinksStatus>('/links/status')
}

export function openLinkNote(path: string): Promise<{ opened: string }> {
  return apiPost<{ opened: string }>('/links/open', { path })
}

/* ---- 知识归纳 ---- */

export interface KnowledgeTask {
  id: string
  source_type: 'text' | 'url' | 'file'
  source_ref: string | null
  raw_content: string | null
  result_md: string | null
  status: 'draft' | 'preview' | 'written'
  title: string | null
  tags: string | null
  folder: string | null
  created_at: string
  updated_at: string
}

export interface KnowledgeWriteResult {
  note_path: string
  folder: string
  title: string
}

export function createKnowledgeFromText(content: string, title?: string): Promise<KnowledgeTask> {
  return apiPost<KnowledgeTask>('/knowledge/tasks/text', { content, title: title || '' })
}

export function createKnowledgeFromUrl(url: string): Promise<KnowledgeTask> {
  return apiPost<KnowledgeTask>('/knowledge/tasks/url', { url })
}

export function createKnowledgeFromFile(file: File): Promise<KnowledgeTask> {
  const form = new FormData()
  form.append('file', file)
  return request<KnowledgeTask>('/pkw/api/v1/knowledge/tasks/file', { method: 'POST', body: form })
}

export function organizeKnowledge(taskId: string): Promise<KnowledgeTask> {
  return apiPost<KnowledgeTask>(`/knowledge/tasks/${taskId}/organize`, {})
}

export function writeKnowledge(taskId: string, folder: string, title: string): Promise<KnowledgeWriteResult> {
  return apiPost<KnowledgeWriteResult>(`/knowledge/tasks/${taskId}/write`, { folder, title })
}

export function testAiConnection(): Promise<{ ok: boolean; latency_ms?: number; reply?: string; error?: string }> {
  return apiPost<{ ok: boolean; latency_ms?: number; reply?: string; error?: string }>('/settings/test/ai', {})
}
