// src/host/index.ts
import * as http from "node:http";
import { existsSync, readFileSync } from "node:fs";
import { join } from "node:path";
import { spawn as nodeSpawn, execFileSync } from "node:child_process";
import { fileURLToPath } from "node:url";
var name = "obsidian-quickread";
var inject = ["subprocess"];
var PLUGIN_ROOT = fileURLToPath(new URL("..", import.meta.url));
function isBackendDir(dir) {
  try {
    return Boolean(dir) && existsSync(join(dir, "app", "main.py"));
  } catch {
    return false;
  }
}
function detectBackendDir() {
  const candidates = [
    join(PLUGIN_ROOT, "python-backend"),
    join(PLUGIN_ROOT, "..", "python-backend"),
    join(process.cwd(), "python-backend")
  ];
  return candidates.find(isBackendDir) ?? null;
}
var DEFAULTS = {
  backendDir: null,
  backendPort: 8790,
  pythonExecutable: null,
  autoStart: true,
  startTimeoutMs: 6e4,
  healthIntervalMs: 5e3,
  graceMs: 8e3
};
var BACKEND_PREFIX = "/pkw";
var HOST_STATUS = `${BACKEND_PREFIX}/host/status`;
var HOST_RESTART = `${BACKEND_PREFIX}/host/restart`;
var HOST_LOGS = `${BACKEND_PREFIX}/host/logs`;
var HOST_START_BRIDGE = `${BACKEND_PREFIX}/host/start-bridge`;
function resolveConfig(raw) {
  const config = { ...DEFAULTS };
  for (const [key, value] of Object.entries(raw ?? {})) {
    if (!(key in DEFAULTS)) {
      console.warn(`[pkw-host] \u672A\u77E5\u914D\u7F6E\u9879 "${key}"\uFF0C\u5DF2\u5FFD\u7565`);
      continue;
    }
    if (value !== null && value !== void 0) config[key] = value;
  }
  if (!config.backendDir) {
    config.backendDir = detectBackendDir();
    if (!config.backendDir) {
      throw new Error(
        "[pkw-host] \u627E\u4E0D\u5230 python-backend \u76EE\u5F55\u3002\u8BF7\u5728 profile \u7684 cordis.patch.yml \u91CC\u7528 config.backendDir \u6307\u5411 python-backend \u7684\u7EDD\u5BF9\u8DEF\u5F84\uFF0C\u6216\u628A\u672C\u63D2\u4EF6\u653E\u5728\u4ED3\u5E93\u6839\uFF08backend \u4F4D\u4E8E <root>/python-backend\uFF09\u3002"
      );
    }
  }
  return config;
}
var sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));
function sendJson(res, status, body) {
  if (res.headersSent) return;
  res.writeHead(status, { "content-type": "application/json; charset=utf-8" });
  res.end(JSON.stringify(body));
}
var ok = (data) => ({ ok: true, data });
var err = (code, message, details) => ({ ok: false, error: { code, message, ...details ? { details } : {} } });
function apply(ctx, rawConfig = {}) {
  const config = resolveConfig(rawConfig);
  const state = {
    status: "stopped",
    port: config.backendPort,
    pid: null,
    restarts: 0,
    lastError: null,
    startedAt: null,
    readyAt: null,
    lastHealthAt: null,
    token: null
  };
  let handle = null;
  let healthTimer = null;
  let monitorTimer = null;
  let startAbort = null;
  let disposing = false;
  const log = (...args) => console.log("[pkw-host]", ...args);
  function resolvePythonExecutable() {
    if (config.pythonExecutable) return config.pythonExecutable;
    return join(config.backendDir, ".venv", "Scripts", "pythonw.exe");
  }
  async function startBridgeFromHost() {
    const localAppData = process.env.LOCALAPPDATA ?? "";
    const candidates = [
      join(localAppData, "Programs", "Python", "Python312", "pythonw.exe"),
      join(localAppData, "Programs", "Python", "Python312", "python.exe"),
      join(config.backendDir, ".venv", "Scripts", "pythonw.exe")
    ];
    const python = candidates.find((p) => p && existsSync(p));
    if (!python) {
      return { ok: false, detail: "\u672A\u627E\u5230\u53EF\u7528\u7684 Python \u89E3\u91CA\u5668\uFF08\u6865\u9700\u8981\u7CFB\u7EDF Python 3.12\uFF09" };
    }
    const scriptsDir = join(config.backendDir, "..", "scripts");
    const bridge = join(scriptsDir, "bridge_cli.py");
    if (!existsSync(bridge)) {
      return { ok: false, detail: `\u672A\u627E\u5230\u6865\u811A\u672C\uFF1A${bridge}` };
    }
    const killed = killPortListeners(8795);
    if (killed > 0) await new Promise((r) => setTimeout(r, 1500));
    try {
      const env = Object.fromEntries(
        Object.entries(process.env).filter(
          ([k, v]) => v !== void 0 && !k.toUpperCase().startsWith("ELECTRON")
        )
      );
      const child = nodeSpawn(python, [bridge, "8795"], {
        cwd: scriptsDir,
        detached: true,
        stdio: "ignore",
        windowsHide: true,
        env
      });
      child.unref();
      log(`bridge spawned from host pid=${child.pid ?? "?"} (killed ${killed} stale)`);
      return {
        ok: true,
        pid: typeof child.pid === "number" ? child.pid : null,
        python,
        killedStale: killed
      };
    } catch (error) {
      return { ok: false, detail: String(error?.message ?? error) };
    }
  }
  function killPortListeners(port) {
    let count = 0;
    try {
      const out = execFileSync("netstat", ["-ano"], {
        encoding: "utf8",
        windowsHide: true,
        timeout: 2e4
      });
      for (const line of out.split(/\r?\n/)) {
        if (!line.includes(`:${port}`) || !/LISTENING/i.test(line)) continue;
        const pid = line.trim().split(/\s+/).pop();
        if (!pid || !/^\d+$/.test(pid) || Number(pid) === process.pid) continue;
        try {
          execFileSync("taskkill", ["/F", "/PID", pid], {
            windowsHide: true,
            stdio: "ignore",
            timeout: 15e3
          });
          count += 1;
        } catch {
        }
      }
    } catch (error) {
      log("killPortListeners failed", String(error));
    }
    return count;
  }
  function stopTimers() {
    if (healthTimer) {
      clearInterval(healthTimer);
      healthTimer = null;
    }
    if (monitorTimer) {
      clearInterval(monitorTimer);
      monitorTimer = null;
    }
  }
  function patchStatus(fields) {
    Object.assign(state, fields);
  }
  function readRuntimeToken() {
    try {
      const raw = readFileSync(join(config.backendDir, "data", "runtime.json"), "utf8");
      const info = JSON.parse(raw);
      return typeof info?.token === "string" && info.token ? info.token : null;
    } catch {
      return null;
    }
  }
  function probeHealth() {
    return new Promise((resolve) => {
      const req = http.get(
        { host: "127.0.0.1", port: config.backendPort, path: "/api/health", timeout: 3e3 },
        (res) => {
          const good = res.statusCode === 200;
          res.resume();
          resolve(good);
        }
      );
      req.on("timeout", () => {
        req.destroy();
        resolve(false);
      });
      req.on("error", () => resolve(false));
    });
  }
  function startMonitor() {
    monitorTimer = setInterval(() => {
      void probeHealth().then((reachable) => {
        if (reachable) state.lastHealthAt = (/* @__PURE__ */ new Date()).toISOString();
      });
    }, config.healthIntervalMs);
  }
  function spawnBackend() {
    if (handle) return Promise.resolve();
    const pythonExe = resolvePythonExecutable();
    if (!existsSync(pythonExe)) {
      patchStatus({
        status: "down",
        lastError: `\u540E\u7AEF Python \u89E3\u91CA\u5668\u4E0D\u5B58\u5728\uFF1A${pythonExe}\uFF08\u8BF7\u5148\u8FD0\u884C scripts/install.ps1 \u521D\u59CB\u5316\u865A\u62DF\u73AF\u5883\uFF09`
      });
      return Promise.resolve();
    }
    patchStatus({ status: "starting", lastError: null, startedAt: (/* @__PURE__ */ new Date()).toISOString(), readyAt: null });
    handle = ctx.subprocess.spawn({
      argv: [
        pythonExe,
        "-m",
        "uvicorn",
        "app.main:app",
        "--host",
        "127.0.0.1",
        "--port",
        String(config.backendPort)
      ],
      cwd: config.backendDir,
      env: {
        PKW_PORT: String(config.backendPort),
        PKW_DATA_DIR: join(config.backendDir, "data"),
        PYTHONUNBUFFERED: "1",
        PYTHONDONTWRITEBYTECODE: "1"
      },
      graceMs: config.graceMs,
      stdio: {
        stdin: "ignore",
        stdout: { maxBytes: 1 << 20, spill: { maxBytes: 8 << 20 } },
        stderr: { maxBytes: 256 << 10, spill: { maxBytes: 8 << 20 } }
      }
    });
    patchStatus({ pid: typeof handle.pid === "number" ? handle.pid : null });
    log(`backend spawning pid=${state.pid} port=${config.backendPort} exe=${pythonExe}`);
    handle.done.then(
      (result) => {
        if (disposing) return;
        stopTimers();
        handle = null;
        patchStatus({
          status: "down",
          pid: null,
          token: null,
          lastError: `\u540E\u7AEF\u8FDB\u7A0B\u9000\u51FA\uFF08exit=${result?.exitCode ?? "?"} signal=${result?.signal ?? "-"}\uFF09`
        });
        log("backend exited", result);
      },
      (error) => {
        if (disposing) return;
        stopTimers();
        handle = null;
        patchStatus({ status: "down", pid: null, token: null, lastError: `\u540E\u7AEF\u8FDB\u7A0B\u5F02\u5E38\u7EC8\u6B62\uFF1A${String(error)}` });
        log("backend crashed", error);
      }
    );
    startAbort = { cancelled: false };
    const abort = startAbort;
    const deadline = Date.now() + config.startTimeoutMs;
    const poll = async () => {
      while (!abort.cancelled && Date.now() < deadline) {
        const good = await probeHealth();
        if (abort.cancelled) return;
        if (good) {
          patchStatus({ status: "ready", token: readRuntimeToken(), readyAt: (/* @__PURE__ */ new Date()).toISOString(), lastError: null });
          startMonitor();
          log("backend ready");
          return;
        }
        if (state.status !== "starting") return;
        await sleep(1e3);
      }
      if (!abort.cancelled && state.status === "starting") {
        patchStatus({ status: "down", lastError: `\u540E\u7AEF\u5065\u5EB7\u68C0\u67E5\u8D85\u65F6\uFF08${config.startTimeoutMs}ms\uFF09` });
      }
    };
    void poll();
    return Promise.resolve();
  }
  async function terminateBackend() {
    stopTimers();
    if (startAbort) startAbort.cancelled = true;
    const h = handle;
    if (!h) return;
    handle = null;
    try {
      h.terminate();
    } catch (error) {
      log("terminate error", error);
    }
    await Promise.race([h.done.catch(() => {
    }), sleep(1e4)]);
    patchStatus({ status: "down", pid: null, token: null });
  }
  async function restartBackend() {
    await terminateBackend();
    state.restarts += 1;
    await spawnBackend();
  }
  ctx.effect(() => {
    if (config.autoStart) void spawnBackend();
    return () => terminateBackend();
  }, "pkw: backend process");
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
      pythonExecutable: resolvePythonExecutable()
    };
  }
  function readLogStream(streamName, offset) {
    if (!handle?.collected) return { text: "", nextOffset: 0, lossy: false, note: "\u540E\u7AEF\u672A\u5728\u8FD0\u884C\uFF0C\u5386\u53F2\u8F93\u51FA\u4E0D\u53EF\u8BFB\uFF08spill \u7F13\u51B2\u968F\u8FDB\u7A0B\u53E5\u67C4\u5B58\u5728\uFF09" };
    const stream = streamName === "stderr" ? handle.collected.stderr : handle.collected.stdout;
    if (!stream?.readFrom) return { text: "", nextOffset: offset, lossy: false, note: "no stream" };
    return stream.readFrom(Number.isFinite(offset) ? offset : 0);
  }
  async function handleRequest(req, res) {
    const url = new URL(req.url ?? "/", "http://localhost");
    const pathname = url.pathname;
    try {
      if (pathname === HOST_STATUS && req.method === "GET") {
        sendJson(res, 200, ok(hostStatus()));
        return;
      }
      if (pathname === HOST_RESTART && req.method === "POST") {
        if (state.status === "starting") {
          sendJson(res, 409, err("PKW-1007", "\u540E\u7AEF\u6B63\u5728\u542F\u52A8\u4E2D\uFF0C\u8BF7\u7A0D\u5019"));
          return;
        }
        sendJson(res, 200, ok({ restarting: true }));
        void restartBackend().catch((error) => log("restart failed", error));
        return;
      }
      if (pathname === HOST_LOGS && req.method === "GET") {
        const streamName = url.searchParams.get("stream") === "stderr" ? "stderr" : "stdout";
        const offset = Number(url.searchParams.get("offset") ?? "0");
        const chunk = readLogStream(streamName, offset);
        sendJson(res, 200, ok({ stream: streamName, ...chunk }));
        return;
      }
      if (pathname === HOST_START_BRIDGE && req.method === "POST") {
        const result = await startBridgeFromHost();
        if (result.ok) sendJson(res, 200, ok(result));
        else sendJson(res, 500, err("PKW-1008", result.detail ?? "\u542F\u52A8 CLI \u6865\u5931\u8D25"));
        return;
      }
      if (pathname === BACKEND_PREFIX || pathname === `${BACKEND_PREFIX}/`) {
        sendJson(res, 404, err("PKW-1003", "not found\uFF08API \u8DEF\u5F84\u4EE5 /pkw/api \u5F00\u5934\uFF09"));
        return;
      }
      if (pathname.startsWith(`${BACKEND_PREFIX}/`)) {
        await proxyRequest(req, res, pathname.slice(BACKEND_PREFIX.length) + url.search);
        return;
      }
      sendJson(res, 404, err("PKW-1003", "not found"));
    } catch (error) {
      const message = error?.message ?? String(error);
      if (!res.headersSent) sendJson(res, 500, err("PKW-1000", message));
      else res.destroy();
    }
  }
  function proxyRequest(req, res, upstreamPathWithQuery) {
    return new Promise((resolve) => {
      const headers = { ...req.headers };
      delete headers.connection;
      delete headers["keep-alive"];
      delete headers["transfer-encoding"];
      delete headers.upgrade;
      delete headers.origin;
      delete headers.referer;
      headers.host = `127.0.0.1:${config.backendPort}`;
      if (state.token) headers.authorization = `Bearer ${state.token}`;
      else delete headers.authorization;
      const upstream = http.request(
        {
          host: "127.0.0.1",
          port: config.backendPort,
          path: upstreamPathWithQuery,
          method: req.method ?? "GET",
          headers
        },
        (up) => {
          const outHeaders = { ...up.headers };
          delete outHeaders["transfer-encoding"];
          delete outHeaders.connection;
          delete outHeaders["keep-alive"];
          res.writeHead(up.statusCode ?? 502, outHeaders);
          up.pipe(res);
          up.on("end", () => resolve());
          up.on("error", () => resolve());
        }
      );
      upstream.on("error", (error) => {
        if (!res.headersSent) sendJson(res, 502, err("PKW-1002", `\u540E\u7AEF\u4E0D\u53EF\u8FBE\uFF1A${error?.message ?? String(error)}`));
        else res.destroy();
        resolve();
      });
      req.on("error", () => {
        upstream.destroy();
        resolve();
      });
      req.pipe(upstream);
    });
  }
  ctx.inject(["webServer"], (webCtx) => {
    const handler = (req, res) => {
      void handleRequest(req, res);
    };
    webCtx.effect(() => webCtx.webServer.register({ kind: "prefix", path: BACKEND_PREFIX, handler }), "pkw: web routes");
  });
}
export {
  DEFAULTS,
  apply,
  detectBackendDir,
  inject,
  name
};
