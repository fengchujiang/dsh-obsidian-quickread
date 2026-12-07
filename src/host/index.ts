/**
 * Personal Knowledge Workspace — 宿主半边（Node 侧）。
 *
 * 职责（Phase 2）：
 *   1. 用 ctx.subprocess 托管 Python FastAPI 后端（pythonw.exe，Windows Job Object）；
 *   2. /api/health 健康轮询状态机（stopped/starting/ready/down）；
 *   3. 从后端 data/runtime.json 读取本机 Token（后端生成，宿主反代时附 Bearer 头，
 *      浏览器永远接触不到 Token；DSH subprocess env 会剥离含 KEY/TOKEN 字样的
 *      变量名，因此 Token 一律走文件交换，绝不走环境变量）；
 *   4. ctx.webServer 注册 /pkw prefix 路由：host/status、host/restart、host/logs
 *      为宿主本地端点，其余反代到 127.0.0.1:<port>（SSE 流式透传）；
 *   5. ctx.effect 包裹 terminate：插件停用/卸载时杀进程（subprocess 服务自身
 *      dispose 亦兜底）。
 *
 * 配置（apply 第二参 rawConfig，来自 profile cordis.patch.yml 的 config 块）：
 *   backendDir        Python 后端目录（null → 按仓库布局自动探测，见 detectBackendDir）
 *   backendPort       默认 8790
 *   pythonExecutable  覆盖解释器（null → <backendDir>/.venv/Scripts/pythonw.exe）
 *   autoStart         默认 true
 *   startTimeoutMs    健康轮询超时，默认 60000
 *   healthIntervalMs  就绪后巡检间隔，默认 5000
 *   graceMs           terminate 宽限，默认 8000
 */
import * as http from 'node:http'
import { existsSync, readFileSync } from 'node:fs'
import { join } from 'node:path'
import { spawn as nodeSpawn, execFileSync } from 'node:child_process'
import { fileURLToPath } from 'node:url'

export const name = 'obsidian-quickread'
/** cordis 限制：未声明的服务直接读会抛错。webServer 是 web-only 服务，走动态注入。 */
export const inject = ['subprocess']

/**
 * 插件根目录（本文件构建到 <root>/lib/index.js）。
 * 必须用 import.meta.url 而不是 __dirname —— 产物是 ESM。
 */
const PLUGIN_ROOT = fileURLToPath(new URL('..', import.meta.url))

/** 判定一个目录是不是真正的 Python 后端（不只看目录存在，避免空壳误判）。 */
function isBackendDir(dir) {
  try {
    return Boolean(dir) && existsSync(join(dir, 'app', 'main.py'))
  } catch {
    return false
  }
}

/**
 * 自动探测 python-backend 目录，覆盖两种仓库布局：
 *   - 发布布局：<root>/python-backend      （package.json 在仓库根）
 *   - 开发布局：<root>/../python-backend   （插件源码在 workspace/cordis-plugin 下）
 * 探测失败返回 null，由调用方报错（绝不静默回落到某个写死的绝对路径 ——
 * 那正是别人 clone 下来插件直接起不来的原因）。
 */
export function detectBackendDir() {
  const candidates = [
    join(PLUGIN_ROOT, 'python-backend'),
    join(PLUGIN_ROOT, '..', 'python-backend'),
    join(process.cwd(), 'python-backend'),
  ]
  return candidates.find(isBackendDir) ?? null
}

export const DEFAULTS = {
  backendDir: null,
  backendPort: 8790,
  pythonExecutable: null,
  autoStart: true,
  startTimeoutMs: 60000,
  healthIntervalMs: 5000,
  graceMs: 8000,
}

const BACKEND_PREFIX = '/pkw'
const HOST_STATUS = `${BACKEND_PREFIX}/host/status`
const HOST_RESTART = `${BACKEND_PREFIX}/host/restart`
const HOST_LOGS = `${BACKEND_PREFIX}/host/logs`
/** 由宿主（DSH 主进程）直接拉起 CLI 桥 —— 见 `startBridgeFromHost()` 注释。 */
const HOST_START_BRIDGE = `${BACKEND_PREFIX}/host/start-bridge`

function resolveConfig(raw) {
  const config = { ...DEFAULTS }
  for (const [key, value] of Object.entries(raw ?? {})) {
    if (!(key in DEFAULTS)) {
      console.warn(`[pkw-host] 未知配置项 "${key}"，已忽略`)
      continue
    }
    if (value !== null && value !== undefined) config[key] = value
  }
  if (!config.backendDir) {
    config.backendDir = detectBackendDir()
    if (!config.backendDir) {
      throw new Error(
        '[pkw-host] 找不到 python-backend 目录。请在 profile 的 cordis.patch.yml 里用 config.backendDir ' +
        '指向 python-backend 的绝对路径，或把本插件放在仓库根（backend 位于 <root>/python-backend）。',
      )
    }
  }
  return config
}

const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms))

function sendJson(res, status, body) {
  if (res.headersSent) return
  res.writeHead(status, { 'content-type': 'application/json; charset=utf-8' })
  res.end(JSON.stringify(body))
}

const ok = (data) => ({ ok: true, data })
const err = (code, message, details) => ({ ok: false, error: { code, message, ...(details ? { details } : {}) } })

function readBody(req, limitBytes = 10 << 20) {
  return new Promise((resolve, reject) => {
    const chunks = []
    let size = 0
    req.on('data', (chunk) => {
      size += chunk.length
      if (size > limitBytes) {
        reject(new Error('request body too large'))
        req.destroy()
        return
      }
      chunks.push(chunk)
    })
    req.on('end', () => {
      if (chunks.length === 0) return resolve(null)
      const text = Buffer.concat(chunks).toString('utf8')
      if (!text) return resolve(null)
      try { resolve(JSON.parse(text)) } catch { resolve(null) }
    })
    req.on('error', reject)
  })
}

export function apply(ctx, rawConfig = {}) {
  const config = resolveConfig(rawConfig)
  const state = {
    status: 'stopped',
    port: config.backendPort,
    pid: null,
    restarts: 0,
    lastError: null,
    startedAt: null,
    readyAt: null,
    lastHealthAt: null,
    token: null,
  }
  let handle = null
  let healthTimer = null
  let monitorTimer = null
  let startAbort = null
  let disposing = false

  const log = (...args) => console.log('[pkw-host]', ...args)

  function resolvePythonExecutable() {
    if (config.pythonExecutable) return config.pythonExecutable
    return join(config.backendDir, '.venv', 'Scripts', 'pythonw.exe')
  }

  /**
   * 由宿主（DSH 主进程 = Job 所有者）直接拉起 CLI 桥。
   *
   * **为什么必须由宿主做**：后端（Python）派生的任何子进程都继承 DSH 的受限 Job，
   * 桥虽然能监听 8795，但调不通 Obsidian CLI（`The CLI is unable to find Obsidian`）。
   * 已穷举验证全部失败：Popen（各种 creationflags）/ cmd start / DETACHED_PROCESS /
   * CREATE_BREAKAWAY_FROM_JOB / ShellExecuteW(.bat 与 .exe) / explorer.exe /
   * wscript / cscript / schtasks。反之，**不经过 Python 的派生**（如 pwsh
   * `Start-Process`）可以成功 —— 说明限制系于 Python 后端的作业/令牌，
   * 而 Electron 主进程用 node:child_process 直接 spawn 的子进程不受该限制。
   *
   * 只用系统 Python：桥依赖（无）与 Obsidian CLI 调用都走系统 Python，
   * venv 里的 pythonw 也可用，但统一按「系统 Python 优先 → venv 兜底」。
   */
  async function startBridgeFromHost() {
    const localAppData = process.env.LOCALAPPDATA ?? ''
    const candidates = [
      join(localAppData, 'Programs', 'Python', 'Python312', 'pythonw.exe'),
      join(localAppData, 'Programs', 'Python', 'Python312', 'python.exe'),
      join(config.backendDir, '.venv', 'Scripts', 'pythonw.exe'),
    ]
    const python = candidates.find((p) => p && existsSync(p))
    if (!python) {
      return { ok: false, detail: '未找到可用的 Python 解释器（桥需要系统 Python 3.12）' }
    }

    const scriptsDir = join(config.backendDir, '..', 'scripts')
    const bridge = join(scriptsDir, 'bridge_cli.py')
    if (!existsSync(bridge)) {
      return { ok: false, detail: `未找到桥脚本：${bridge}` }
    }

    // **必须先清掉占用 8795 的旧桥**：后端的 start-services 会先拉一个 python 桥
    // （它的 CLI 不通），它占着端口，宿主再拉的新桥就绑不上，结果仍然是坏桥。
    const killed = killPortListeners(8795)
    // 给 TIME_WAIT / 句柄释放留一点时间，避免新桥 bind 失败
    if (killed > 0) await new Promise((r) => setTimeout(r, 1500))

    try {
      const env = Object.fromEntries(
        Object.entries(process.env).filter(
          ([k, v]) => v !== undefined && !k.toUpperCase().startsWith('ELECTRON'),
        ),
      )
      const child = nodeSpawn(python, [bridge, '8795'], {
        cwd: scriptsDir,
        detached: true,
        stdio: 'ignore',
        windowsHide: true,
        env,
      })
      child.unref()
      log(`bridge spawned from host pid=${child.pid ?? '?'} (killed ${killed} stale)`)
      return {
        ok: true,
        pid: typeof child.pid === 'number' ? child.pid : null,
        python,
        killedStale: killed,
      }
    } catch (error) {
      return { ok: false, detail: String(error?.message ?? error) }
    }
  }

  /** 杀掉监听指定端口的进程，返回杀掉的个数（用于替换 CLI 不通的坏桥）。 */
  function killPortListeners(port) {
    let count = 0
    try {
      const out = execFileSync('netstat', ['-ano'], {
        encoding: 'utf8',
        windowsHide: true,
        timeout: 20000,
      })
      for (const line of out.split(/\r?\n/)) {
        if (!line.includes(`:${port}`) || !/LISTENING/i.test(line)) continue
        const pid = line.trim().split(/\s+/).pop()
        if (!pid || !/^\d+$/.test(pid) || Number(pid) === process.pid) continue
        try {
          execFileSync('taskkill', ['/F', '/PID', pid], {
            windowsHide: true,
            stdio: 'ignore',
            timeout: 15000,
          })
          count += 1
        } catch {
          /* 进程可能已退出 */
        }
      }
    } catch (error) {
      log('killPortListeners failed', String(error))
    }
    return count

  }

  function stopTimers() {
    if (healthTimer) { clearInterval(healthTimer); healthTimer = null }
    if (monitorTimer) { clearInterval(monitorTimer); monitorTimer = null }
  }

  function patchStatus(fields) {
    Object.assign(state, fields)
  }

  function readRuntimeToken() {
    try {
      const raw = readFileSync(join(config.backendDir, 'data', 'runtime.json'), 'utf8')
      const info = JSON.parse(raw)
      return typeof info?.token === 'string' && info.token ? info.token : null
    } catch {
      return null
    }
  }

  function probeHealth() {
    return new Promise((resolve) => {
      const req = http.get(
        { host: '127.0.0.1', port: config.backendPort, path: '/api/health', timeout: 3000 },
        (res) => {
          const good = res.statusCode === 200
          res.resume()
          resolve(good)
        },
      )
      req.on('timeout', () => { req.destroy(); resolve(false) })
      req.on('error', () => resolve(false))
    })
  }

  function startMonitor() {
    monitorTimer = setInterval(() => {
      void probeHealth().then((reachable) => {
        if (reachable) state.lastHealthAt = new Date().toISOString()
      })
    }, config.healthIntervalMs)
  }

  function spawnBackend() {
    if (handle) return Promise.resolve()
    const pythonExe = resolvePythonExecutable()
    if (!existsSync(pythonExe)) {
      patchStatus({
        status: 'down',
        lastError: `后端 Python 解释器不存在：${pythonExe}（请先运行 scripts/install.ps1 初始化虚拟环境）`,
      })
      return Promise.resolve()
    }
    patchStatus({ status: 'starting', lastError: null, startedAt: new Date().toISOString(), readyAt: null })
    handle = ctx.subprocess.spawn({
      argv: [
        pythonExe,
        '-m', 'uvicorn', 'app.main:app',
        '--host', '127.0.0.1',
        '--port', String(config.backendPort),
      ],
      cwd: config.backendDir,
      env: {
        PKW_PORT: String(config.backendPort),
        PKW_DATA_DIR: join(config.backendDir, 'data'),
        PYTHONUNBUFFERED: '1',
        PYTHONDONTWRITEBYTECODE: '1',
      },
      graceMs: config.graceMs,
      stdio: {
        stdin: 'ignore',
        stdout: { maxBytes: 1 << 20, spill: { maxBytes: 8 << 20 } },
        stderr: { maxBytes: 256 << 10, spill: { maxBytes: 8 << 20 } },
      },
    })
    patchStatus({ pid: typeof handle.pid === 'number' ? handle.pid : null })
    log(`backend spawning pid=${state.pid} port=${config.backendPort} exe=${pythonExe}`)

    handle.done.then(
      (result) => {
        if (disposing) return
        stopTimers()
        handle = null
        patchStatus({
          status: 'down',
          pid: null,
          token: null,
          lastError: `后端进程退出（exit=${result?.exitCode ?? '?'} signal=${result?.signal ?? '-'}）`,
        })
        log('backend exited', result)
      },
      (error) => {
        if (disposing) return
        stopTimers()
        handle = null
        patchStatus({ status: 'down', pid: null, token: null, lastError: `后端进程异常终止：${String(error)}` })
        log('backend crashed', error)
      },
    )

    startAbort = { cancelled: false }
    const abort = startAbort
    const deadline = Date.now() + config.startTimeoutMs
    const poll = async () => {
      while (!abort.cancelled && Date.now() < deadline) {
        const good = await probeHealth()
        if (abort.cancelled) return
        if (good) {
          patchStatus({ status: 'ready', token: readRuntimeToken(), readyAt: new Date().toISOString(), lastError: null })
          startMonitor()
          log('backend ready')
          return
        }
        if (state.status !== 'starting') return
        await sleep(1000)
      }
      if (!abort.cancelled && state.status === 'starting') {
        patchStatus({ status: 'down', lastError: `后端健康检查超时（${config.startTimeoutMs}ms）` })
      }
    }
    void poll()
    return Promise.resolve()
  }

  async function terminateBackend() {
    stopTimers()
    if (startAbort) startAbort.cancelled = true
    const h = handle
    if (!h) return
    handle = null
    try { h.terminate() } catch (error) { log('terminate error', error) }
    await Promise.race([h.done.catch(() => {}), sleep(10000)])
    patchStatus({ status: 'down', pid: null, token: null })
  }

  async function restartBackend() {
    await terminateBackend()
    state.restarts += 1
    await spawnBackend()
  }

  /** 卸载/停用兜底：杀进程（subprocess 服务 dispose 也会强杀托管进程）。 */
  ctx.effect(() => {
    if (config.autoStart) void spawnBackend()
    return () => terminateBackend()
  }, 'pkw: backend process')

  function hostStatus() {
    return {
      status: state.status,
      port: state.port,
      pid: state.pid,
      restarts: state.restarts,
      lastError: state.lastError,
      startedAt: state.startedAt,
      readyAt: state.readyAt,
      lastHealthAt: state.lastHealthAt,
      backendDir: config.backendDir,
      pythonExecutable: resolvePythonExecutable(),
    }
  }

  function readLogStream(streamName, offset) {
    if (!handle?.collected) return { text: '', nextOffset: 0, lossy: false, note: '后端未在运行，历史输出不可读（spill 缓冲随进程句柄存在）' }
    const stream = streamName === 'stderr' ? handle.collected.stderr : handle.collected.stdout
    if (!stream?.readFrom) return { text: '', nextOffset: offset, lossy: false, note: 'no stream' }
    return stream.readFrom(Number.isFinite(offset) ? offset : 0)
  }

  async function handleRequest(req, res) {
    const url = new URL(req.url ?? '/', 'http://localhost')
    const pathname = url.pathname
    try {
      if (pathname === HOST_STATUS && req.method === 'GET') {
        sendJson(res, 200, ok(hostStatus()))
        return
      }
      if (pathname === HOST_RESTART && req.method === 'POST') {
        if (state.status === 'starting') {
          sendJson(res, 409, err('PKW-1007', '后端正在启动中，请稍候'))
          return
        }
        sendJson(res, 200, ok({ restarting: true }))
        void restartBackend().catch((error) => log('restart failed', error))
        return
      }
      if (pathname === HOST_LOGS && req.method === 'GET') {
        const streamName = url.searchParams.get('stream') === 'stderr' ? 'stderr' : 'stdout'
        const offset = Number(url.searchParams.get('offset') ?? '0')
        const chunk = readLogStream(streamName, offset)
        sendJson(res, 200, ok({ stream: streamName, ...chunk }))
        return
      }
      if (pathname === HOST_START_BRIDGE && req.method === 'POST') {
        const result = await startBridgeFromHost()
        if (result.ok) sendJson(res, 200, ok(result))
        else sendJson(res, 500, err('PKW-1008', result.detail ?? '启动 CLI 桥失败'))
        return
      }
      if (pathname === BACKEND_PREFIX || pathname === `${BACKEND_PREFIX}/`) {
        sendJson(res, 404, err('PKW-1003', 'not found（API 路径以 /pkw/api 开头）'))
        return
      }
      if (pathname.startsWith(`${BACKEND_PREFIX}/`)) {
        await proxyRequest(req, res, pathname.slice(BACKEND_PREFIX.length) + url.search)
        return
      }
      sendJson(res, 404, err('PKW-1003', 'not found'))
    } catch (error) {
      const message = error?.message ?? String(error)
      if (!res.headersSent) sendJson(res, 500, err('PKW-1000', message))
      else res.destroy()
    }
  }

  /** 反代到 127.0.0.1:<port>：流式双向 pipe，天然支持 SSE。 */
  function proxyRequest(req, res, upstreamPathWithQuery) {
    return new Promise((resolve) => {
      const headers = { ...req.headers }
      delete headers.connection
      delete headers['keep-alive']
      delete headers['transfer-encoding']
      delete headers.upgrade
      delete headers.origin
      delete headers.referer
      headers.host = `127.0.0.1:${config.backendPort}`
      if (state.token) headers.authorization = `Bearer ${state.token}`
      else delete headers.authorization

      const upstream = http.request(
        {
          host: '127.0.0.1',
          port: config.backendPort,
          path: upstreamPathWithQuery,
          method: req.method ?? 'GET',
          headers,
        },
        (up) => {
          const outHeaders = { ...up.headers }
          delete outHeaders['transfer-encoding']
          delete outHeaders.connection
          delete outHeaders['keep-alive']
          res.writeHead(up.statusCode ?? 502, outHeaders)
          up.pipe(res)
          up.on('end', () => resolve())
          up.on('error', () => resolve())
        },
      )
      upstream.on('error', (error) => {
        if (!res.headersSent) sendJson(res, 502, err('PKW-1002', `后端不可达：${error?.message ?? String(error)}`))
        else res.destroy()
        resolve()
      })
      req.on('error', () => {
        upstream.destroy()
        resolve()
      })
      req.pipe(upstream)
    })
  }

  // webServer 是 web-only 服务：动态注入 + 缺失时优雅降级（headless bundle 不崩）。
  ctx.inject(['webServer'], (webCtx) => {
    const handler = (req, res) => { void handleRequest(req, res) }
    webCtx.effect(() => webCtx.webServer.register({ kind: 'prefix', path: BACKEND_PREFIX, handler }), 'pkw: web routes')
  })
}
