/**
 * Personal Knowledge Workspace — 离线端到端 smoke 测试（不依赖 DSH GUI）。
 *
 * 用真实 child_process.spawn 模拟 ctx.subprocess（stdio:'ignore'——沙箱边界：
 * 管道 stdio 不可用），用真实 http.Server 承载 webServer.register 捕获的
 * handler，验证宿主半边的完整生命周期：
 *   [1] apply → spawn → 健康轮询 → ready
 *   [2] /pkw/api/health 反代 200
 *   [3] /pkw/api/v1/system/status 反代 200（证明 runtime.json Token 注入成功）
 *   [4] 手杀后端进程 → ≤3.5s 内 status=down（验收门 ②）
 *   [5] POST /pkw/host/restart → ready
 *   [6] 重启循环 ×10 → 每次回到 ready（验收门 ① 的进程生命周期部分）
 *   [7] 卸载（disposers）→ spawn 出的每个 PID 无残留 + 端口关闭（验收门 ③）
 *   [8] client bundle 静态检查 + 假 React 装载验证两个 slot 注册
 *
 * 前置：python-backend/.venv 已初始化（scripts/install.ps1）；lib 已构建。
 * 运行：node scripts/smoke.cjs
 */
'use strict'

const { spawnSync } = require('node:child_process')
const fs = require('node:fs')
const http = require('node:http')
const net = require('node:net')
const path = require('node:path')
const vm = require('node:vm')
const { pathToFileURL } = require('node:url')

const ROOT = path.resolve(__dirname, '..')
/**
 * 后端目录兼容两种仓库布局（与 src/host/index.ts 的 detectBackendDir 保持一致）：
 *   发布布局 <root>/python-backend   ·   开发布局 <root>/../python-backend
 * 以前这里写死开发布局，导致发布仓库里 clone 下来跑 smoke 必然报「后端虚拟环境缺失」。
 */
const BACKEND_DIR = [
  path.join(ROOT, 'python-backend'),
  path.resolve(ROOT, '..', 'python-backend'),
].find((dir) => fs.existsSync(path.join(dir, 'app', 'main.py'))) ?? path.join(ROOT, 'python-backend')
const VENV_PY = path.join(BACKEND_DIR, '.venv', 'Scripts', 'python.exe')

const sleep = (ms) => new Promise((r) => setTimeout(r, ms))

async function waitUntil(fn, timeoutMs, label, intervalMs = 300) {
  const deadline = Date.now() + timeoutMs
  let lastError = null
  while (Date.now() < deadline) {
    try {
      const value = await fn()
      if (value) return value
    } catch (error) {
      lastError = error
    }
    await sleep(intervalMs)
  }
  throw new Error(`等待超时（${timeoutMs}ms）：${label}${lastError ? `；最后错误：${lastError.message}` : ''}`)
}

async function getJson(url, init) {
  const res = await fetch(url, init)
  const body = await res.json()
  return { status: res.status, body }
}

function tasklistText(pid, tmpDir) {
  const out = path.join(tmpDir, `tasklist-${pid}.txt`)
  spawnSync('cmd.exe', ['/c', `tasklist /FI "PID eq ${pid}" /FO CSV /NH > "${out}"`], { stdio: 'ignore' })
  try {
    return fs.readFileSync(out, 'utf8')
  } catch {
    return ''
  }
}

function pidAlive(pid, tmpDir) {
  return tasklistText(pid, tmpDir).toLowerCase().includes('python')
}

function portClosed(port, timeoutMs = 3000) {
  return new Promise((resolve) => {
    const socket = net.createConnection({ host: '127.0.0.1', port })
    const timer = setTimeout(() => { socket.destroy(); resolve(false) }, timeoutMs)
    socket.on('connect', () => { clearTimeout(timer); socket.destroy(); resolve(false) })
    socket.on('error', () => { clearTimeout(timer); resolve(true) })
  })
}

/* ---------- fake ctx（subprocess 用真实子进程；webServer 用真实 http server） ---------- */

const spawnedPids = []
const effects = []
/** pid -> child proc（供 smoke 同进程 kill：外部 taskkill 杀进程时 node 的 exit 事件不可靠） */
const childrenByPid = new Map()

function killByPid(pid) {
  const proc = childrenByPid.get(Number(pid))
  if (!proc) return false
  try {
    return proc.kill()
  } catch {
    return false
  }
}

function fakeSubprocessSpawn(spec) {
  const { spawn } = require('node:child_process')
  const proc = spawn(spec.argv[0], spec.argv.slice(1), {
    cwd: spec.cwd,
    env: { ...process.env, ...spec.env },
    stdio: 'ignore',
    windowsHide: true,
  })
  spawnedPids.push(proc.pid)
  childrenByPid.set(proc.pid, proc)
  const done = new Promise((resolve, reject) => {
    proc.on('exit', (code, signal) => {
      console.log(`[smoke] child exit pid=${proc.pid} code=${code} signal=${signal}`)
      resolve({ exitCode: code, signal })
    })
    proc.on('error', (err) => reject(err))
  })
  return {
    pid: proc.pid,
    stdin: null,
    stdout: null,
    stderr: null,
    collected: {
      stdout: { readFrom: () => ({ text: '', nextOffset: 0, lossy: false, note: 'smoke: stdio ignore' }) },
      stderr: { readFrom: () => ({ text: '', nextOffset: 0, lossy: false, note: 'smoke: stdio ignore' }) },
    },
    terminate() {
      try { proc.kill() } catch { /* ignore */ }
      if (process.platform === 'win32') {
        spawnSync('taskkill', ['/PID', String(proc.pid), '/T', '/F'], { stdio: 'ignore' })
      }
    },
    terminateForHostExit() { this.terminate() },
    waitForExit() { return done },
    done,
  }
}

async function main() {
  const assert = (cond, message) => {
    if (!cond) throw new Error(`断言失败：${message}`)
  }
  const log = (...args) => console.log('[smoke]', ...args)

  // 前置检查
  if (!fs.existsSync(VENV_PY)) {
    throw new Error(`后端虚拟环境缺失：${VENV_PY}（请先运行 scripts/install.ps1）`)
  }
  for (const f of ['lib/index.js', 'lib/client.js']) {
    if (!fs.existsSync(path.join(ROOT, f))) {
      throw new Error(`产物缺失：${f}（请先运行 scripts/build.ps1）`)
    }
  }

  // fake webServer：捕获 handler 并挂到真实 http server
  let routeHandler = null
  const server = http.createServer((req, res) => {
    if (routeHandler) routeHandler(req, res)
    else { res.writeHead(503, { 'content-type': 'application/json' }); res.end('{"ok":false}') }
  })
  const webPort = await new Promise((resolve, reject) => {
    server.once('error', reject)
    server.listen({ host: '127.0.0.1', port: 0 }, () => resolve(server.address().port))
  })
  log(`fake webServer listening on 127.0.0.1:${webPort}`)

  const ctx = {
    logger: { info: log, error: (...a) => console.error('[smoke:err]', ...a) },
    subprocess: { spawn: fakeSubprocessSpawn },
    effect(execute, label) {
      const result = execute()
      const disposer = typeof result === 'function' ? result : null
      effects.push({ label, disposer })
      return result
    },
    inject(deps, cb) {
      if (deps.includes('webServer')) {
        const webCtx = {
          ...ctx,
          webServer: {
            register({ path, handler }) {
              routeHandler = handler
              log(`route registered: ${path}`)
              return () => { routeHandler = null }
            },
          },
        }
        webCtx.effect = ctx.effect
        cb(webCtx)
      }
    },
  }

  const backendPort = 19200 + Math.floor(Math.random() * 400)
  const config = {
    backendDir: BACKEND_DIR,
    backendPort,
    pythonExecutable: VENV_PY,
    autoStart: true,
    startTimeoutMs: 60000,
    healthIntervalMs: 5000,
    graceMs: 8000,
  }
  const baseUrl = `http://127.0.0.1:${webPort}`

  const host = await import(pathToFileURL(path.join(ROOT, 'lib/index.js')).href)
  assert(typeof host.apply === 'function', 'host.apply 可导出')
  host.apply(ctx, config)

  // [1] ready
  log(`等待后端就绪（端口 ${backendPort}）…`)
  const ready1 = await waitUntil(async () => {
    const { body } = await getJson(`${baseUrl}/pkw/host/status`)
    return body?.data?.status === 'ready' ? body.data : false
  }, 70000, '后端首次就绪')
  assert(ready1.port === backendPort, 'host status 上报端口正确')
  log(`[1] PASS ready（pid=${ready1.pid}）`)

  // runtime.json 已写盘
  const runtimePath = path.join(BACKEND_DIR, 'data', 'runtime.json')
  assert(fs.existsSync(runtimePath), 'runtime.json 已写盘')
  const runtimeInfo = JSON.parse(fs.readFileSync(runtimePath, 'utf8'))
  assert(typeof runtimeInfo.token === 'string' && runtimeInfo.token.length >= 20, 'Token 已生成')

  // [2] health 反代
  const health = await getJson(`${baseUrl}/pkw/api/health`)
  assert(health.status === 200 && health.body?.data?.status === 'ok', `health 反代 200（实际 ${health.status}）`)
  log('[2] PASS /pkw/api/health')

  // [3] v1 status 反代（Token 注入）
  const status = await getJson(`${baseUrl}/pkw/api/v1/system/status`)
  assert(status.status === 200 && status.body?.ok === true, `v1 status 反代 200（实际 ${status.status}：${JSON.stringify(status.body?.error ?? null)}）`)
  assert(status.body.data.db.tables_present.length === 10, '十表齐全')
  log('[3] PASS /pkw/api/v1/system/status（Token 经 runtime.json 注入）')

  // [4] 手杀 → ≤3.5s down（用拥有子进程的 node 自己 kill，确保 exit 事件触发）
  const pid = ready1.pid
  assert(typeof pid === 'number', 'host status 上报 pid')
  const killed = killByPid(pid)
  assert(killed === true, `killByPid(${pid}) 成功`)
  const downAt = Date.now()
  await waitUntil(async () => {
    const { body } = await getJson(`${baseUrl}/pkw/host/status`)
    return body?.data?.status === 'down'
  }, 3500, '进程被杀后 3.5 秒内进入 down')
  log(`[4] PASS 手杀后端 → down（耗时 ${Date.now() - downAt}ms，验收门②）`)

  // [5] restart → ready
  const restart1 = await getJson(`${baseUrl}/pkw/host/restart`, { method: 'POST' })
  assert(restart1.status === 200 && restart1.body?.ok === true, 'restart 请求被接受')
  await waitUntil(async () => {
    const { body } = await getJson(`${baseUrl}/pkw/host/status`)
    return body?.data?.status === 'ready'
  }, 70000, 'restart 后就绪')
  log('[5] PASS 重启后端 → ready')

  // [6] 重启循环 ×10
  for (let i = 2; i <= 11; i++) {
    await getJson(`${baseUrl}/pkw/host/restart`, { method: 'POST' })
    await waitUntil(async () => {
      const { body } = await getJson(`${baseUrl}/pkw/host/status`)
      return body?.data?.status === 'ready'
    }, 70000, `第 ${i} 次重启就绪`)
    log(`  cycle ${i}/11 ready`)
  }
  const statusAfterCycles = await getJson(`${baseUrl}/pkw/host/status`)
  assert(statusAfterCycles.body.data.restarts >= 10, `重启计数 ≥10（实际 ${statusAfterCycles.body.data.restarts}）`)
  log('[6] PASS 重启循环 ×11（验收门①生命周期部分）')

  // [7] 卸载 → 无残留 + 端口关闭
  const latestPid = statusAfterCycles.body.data.pid
  for (const { label, disposer } of effects) {
    if (disposer) await Promise.resolve(disposer())
    log(`disposer ran: ${label}`)
  }
  await sleep(2000)
  const residues = []
  for (const pidCandidate of new Set([...spawnedPids, latestPid].filter(Boolean))) {
    if (pidAlive(pidCandidate, path.join(BACKEND_DIR, 'data'))) residues.push(pidCandidate)
  }
  assert(residues.length === 0, `spawn 过的 PID 无残留（残留：${residues.join(', ')}）`)
  assert(await portClosed(backendPort), '后端端口已关闭')
  log('[7] PASS 卸载清理：spawn 过的进程零残留 + 端口关闭（验收门③）')

  // [8] client bundle 检查
  const clientCode = fs.readFileSync(path.join(ROOT, 'lib/client.js'), 'utf8')
  assert(clientCode.startsWith('window.__ModuleLoader__.load('), 'client.js 以 __ModuleLoader__.load 开头')
  assert(clientCode.includes('"obsidian-quickread"'), 'bundle id = 包名')
  let loadedSpec = null
  const reactShim = {
    createElement: (type, props, ...children) => ({ type, props, children }),
    useState: (init) => [typeof init === 'function' ? init() : init, () => {}],
    useEffect: () => {},
    useMemo: (fn) => fn(),
    useContext: (ctx) => ctx && ctx._currentValue !== undefined ? ctx._currentValue : undefined,
    createContext: (defaultValue) => {
      const ctx = {
        Provider: (props) => ({ type: 'Provider', props }),
        Consumer: (props) => ({ type: 'Consumer', props }),
        _currentValue: defaultValue,
      }
      return ctx
    },
  }
  const jsxShim = {
    jsx: (type, props) => ({ type, props, key: props?.key ?? null }),
    jsxs: (type, props) => ({ type, props, key: props?.key ?? null }),
    Fragment: 'Fragment',
  }
  const requireShim = (name) => {
    if (name === 'react/jsx-runtime') return jsxShim
    if (name === 'react') return reactShim
    // react-dom 是宿主平台外部依赖（build.ps1 的 --external:react-dom）。
    // 桩里只需 createPortal 能返回可渲染节点即可（离屏冒烟不校验真实 DOM 挂载）。
    if (name === 'react-dom') {
      return {
        createPortal: (children, _container) => children,
        version: '18.0.0-shim',
      }
    }
    if (name === 'react-dom/client') {
      return {
        createRoot: () => ({ render() {}, unmount() {} }),
        hydrateRoot: () => ({ render() {}, unmount() {} }),
      }
    }
    throw new Error(`smoke: unexpected require(${name})`)
  }
  const sandbox = {
    window: { __ModuleLoader__: { load(spec) { loadedSpec = spec } } },
    document: {
      createElement: () => ({
        _text: '',
        setAttribute() {},
        set textContent(v) { this._text = v },
        get textContent() { return this._text },
      }),
      head: { appendChild() {} },
    },
    require: requireShim,
  }
  vm.createContext(sandbox)
  vm.runInContext(clientCode, sandbox, { filename: 'client.js' })
  assert(loadedSpec && loadedSpec.id === 'obsidian-quickread', 'ModuleLoader 捕获到注册')
  const plugin = loadedSpec.factory(requireShim)
  assert(Array.isArray(plugin.inject) && plugin.inject.includes('slots'), 'client 插件声明 slots 服务')
  const registrations = []
  const clientCtx = {
    slots: {
      inject(slotName, fn) {
        registrations.push(fn())
        return () => {}
      },
      register(cfg, component) {
        return { config: cfg, component }
      },
    },
    effect(execute) {
      return execute()
    },
  }
  plugin.apply(clientCtx)
  const viewReg = registrations.find((r) => r.config.name === 'conversation.view')
  const headerReg = registrations.find((r) => r.config.name === 'conversation.session.header.actions')
  assert(viewReg && viewReg.config.id === 'pkw-workspace', 'conversation.view 主区 Tab 已注册（pkw-workspace）')
  assert(headerReg && headerReg.config.id === 'pkw-open-workspace', 'header.actions 入口按钮已注册')
  assert(typeof viewReg.component === 'function', 'tab 组件工厂为函数')
  const element = viewReg.component({ sessionId: 'smoke' })
  assert(element && (typeof element.type === 'function' || typeof element.type === 'string'), '组件工厂返回元素')
  log('[8] PASS client bundle 装载 + 两个 slot 注册')

  server.close()
  console.log('\n=== SMOKE PASS：8/8 项全部通过 ===')
}

main().catch((error) => {
  console.error('\n=== SMOKE FAIL ===')
  console.error(error)
  process.exit(1)
})
