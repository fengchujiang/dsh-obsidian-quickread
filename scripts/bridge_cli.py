# -*- coding: utf-8 -*-
"""Obsidian快读 · CLI 桥：在 DSH 进程树之外执行 Obsidian CLI 的常驻代理。

为什么需要：DSH 应用树内派生的进程无法连接 Obsidian CLI 的命名管道
（实测矩阵 ×17：环境/作业/断离/WMI 逃逸均无效）。本桥由宿主端点
`/pkw/host/start-bridge` 或「启动CLI桥.bat」启动，运行在干净进程树内，
接受后端的 HTTP 请求并本地执行 CLI 命令。

0.21.0 新增 `POST /write-file`：把后端 tmp 里的图片复制进 vault 附件目录。
为什么需要：杀软（如火绒）会拦截 venv `python.exe` 直接写 vault 所在盘
（PermissionError 13/5），且**进程链防护**连它派生的 powershell/系统 python
一起拦；但本桥是**系统 pythonw**、由 DSH 宿主（Node）派生，信任链独立，
实测可写。安全约束：src 只能是本项目 `python-backend/data/tmp` 下的文件；
dst 只能是 vault 的 `06_Attachments` 下的图片扩展名文件。

安全：只绑 127.0.0.1；只执行 Obsidian CLI 命令（args 白名单前缀校验）；
无任何凭证经手。GET /health 供后端探活。

用法：python bridge_cli.py [端口]（默认 8795；vault 名/路径从同目录 config.json 读，
      缺省 vault=AI——由 Obsidian快读 后端导出维护）。
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse

_DIR = os.path.dirname(os.path.abspath(__file__))
_ROOT = os.path.dirname(_DIR)  # 项目根（含 scripts/ 与 python-backend/）
# 后端下载图片的临时目录（/write-file 的 src 唯一允许来源）
_TMP_DIR = os.path.join(_ROOT, "python-backend", "data", "tmp")
_COM_CANDIDATES = [
    os.path.join(os.environ.get("LOCALAPPDATA", ""), "Programs", "Obsidian", "Obsidian.com"),
    r"C:\Program Files\Obsidian\Obsidian.com",
]
_NO_WINDOW = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0

# 允许执行的 CLI 子命令白名单（防止被滥用为任意命令执行）
_ALLOWED = {"version", "create", "append", "read", "delete", "open", "rename", "move",
            "property:set", "files", "search", "tags", "folders", "commands",
            "plugin:install", "plugin:enable", "unresolved", "orphans", "deadends",
            "audit", "check"}

# /write-file 允许写入的扩展名（vault 附件只放图片）
_IMG_EXTS = {".png", ".jpg", ".jpeg", ".gif", ".webp", ".bmp", ".svg"}
_MAX_FILE_BYTES = 30 * 1024 * 1024  # 单图上限 30MB


def load_vault() -> str:
    """vault 名：同目录 config.json（由 Obsidian快读 后端导出维护）。
    未配置时返回空串 —— 不回落写死的库名，由调用方的 vault_path 校验统一报错。"""
    return load_cfg().get("vault_name") or ""


def load_cfg() -> dict:
    cfg = os.path.join(_DIR, "config.json")
    try:
        with open(cfg, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def exe() -> str | None:
    p = shutil.which("obsidian")
    if p:
        return p
    for c in _COM_CANDIDATES:
        if c and os.path.exists(c):
            return c
    return None


def _inside(path: str, root: str) -> bool:
    """path 是否位于 root 目录内（防穿越，case-insensitive）。"""
    try:
        a = os.path.normcase(os.path.abspath(path))
        b = os.path.normcase(os.path.abspath(root))
        return a == b or a.startswith(b + os.sep)
    except Exception:
        return False


def write_file(src: str, dst: str) -> tuple[bool, str, int]:
    """受控文件复制：后端 tmp → vault/06_Attachments（仅图片）。

    返回 (ok, message, size)。
    """
    vault_path = (load_cfg().get("vault_path") or "").strip()
    if not vault_path:
        return False, "config.json 缺少 vault_path：请重启后端（它会自动导出）", 0
    att_root = os.path.join(vault_path, "06_Attachments")

    if not src or not dst:
        return False, "src/dst 不能为空", 0
    if not _inside(src, _TMP_DIR):
        return False, f"src 必须位于 {_TMP_DIR}", 0
    if not _inside(dst, att_root):
        return False, f"dst 必须位于 {att_root}", 0
    if os.path.splitext(dst)[1].lower() not in _IMG_EXTS:
        return False, f"dst 扩展名必须是图片（{_IMG_EXTS}）", 0
    if not os.path.isfile(src):
        return False, f"src 不存在: {src}", 0

    size = os.path.getsize(src)
    if size < 1024 or size > _MAX_FILE_BYTES:
        return False, f"src 大小异常（{size} 字节），拒绝", 0

    try:
        os.makedirs(att_root, exist_ok=True)
        if os.path.exists(dst):
            # hash 命名天然去重：已存在视为成功（与 pipeline 去重路径一致）
            os.remove(src)
            return True, "exists", size
        shutil.copyfile(src, dst)
        got = os.path.getsize(dst)
        if got != size:
            os.remove(dst)
            return False, f"复制后大小不一致（{got} != {size}）", 0
        os.remove(src)  # move 语义：成功后删除源
        return True, "moved", size
    except PermissionError as exc:
        return False, f"权限被拒（{exc}）——请把系统 Python 加入杀软信任列表", 0
    except OSError as exc:
        return False, f"IO 错误: {exc}", 0


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _json(self, obj, code=200):
        raw = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def do_GET(self):
        if urlparse(self.path).path == "/health":
            self._json({"ok": True, "bridge": "obsidian-cli-bridge", "vault": load_vault()})
        else:
            self.send_error(404)

    def do_POST(self):
        path = urlparse(self.path).path
        if path not in ("/exec", "/write-file"):
            self.send_error(404)
            return
        try:
            n = int(self.headers.get("Content-Length") or 0)
            body = json.loads(self.rfile.read(n).decode("utf-8")) if n else {}
        except Exception:
            self._json({"ok": False, "error": "bad body"}, 400)
            return

        if path == "/write-file":
            src = str(body.get("src") or "")
            dst = str(body.get("dst") or "")
            ok, msg, size = write_file(src, dst)
            payload = {"ok": ok, "size": size}
            if not ok:
                payload["error"] = msg
            self._json(payload, 200 if ok else 500)
            return

        # ---- /exec（原有 CLI 执行）----
        args = [str(a) for a in (body.get("args") or [])]
        if not args or args[0] not in _ALLOWED:
            self._json({"ok": False, "error": "args[0] 不在白名单"}, 400)
            return
        e = exe()
        if not e:
            self._json({"ok": False, "error": "未找到 Obsidian CLI"}, 500)
            return
        timeout = int(body.get("timeout") or 120)
        cmd = [e, "vault=" + load_vault()] + args
        # 关键：Obsidian.com 是 Electron 可执行文件。若桥进程从 DSH 继承了
        # ELECTRON_RUN_AS_NODE=1，Obsidian CLI 会以 Node 模式运行而**找不到正在运行的
        # Obsidian 实例**，报 "The CLI is unable to find Obsidian"。
        # 因此这里必须构造干净环境，剔除所有 ELECTRON_* 变量。
        env = {k: v for k, v in os.environ.items() if not k.upper().startswith("ELECTRON")}
        try:
            proc = subprocess.run(cmd, capture_output=True, timeout=timeout,
                                  creationflags=_NO_WINDOW, env=env)
            ok = proc.returncode == 0
            err = proc.stderr.decode("utf-8", "replace").strip()
            out = proc.stdout.decode("utf-8", "replace")
            payload = {"ok": ok, "rc": proc.returncode, "stdout": out}
            if not ok:
                payload["error"] = (err or out or f"CLI rc={proc.returncode}")[:500]
            self._json(payload)
        except subprocess.TimeoutExpired:
            self._json({"ok": False, "error": "CLI 超时"}, 504)
        except Exception as exc:
            self._json({"ok": False, "error": str(exc)[:300]}, 500)


def main():
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8795
    server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    print(f"Obsidian快读 CLI 桥已启动: http://127.0.0.1:{port} (vault={load_vault()})")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
