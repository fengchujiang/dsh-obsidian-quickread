# -*- coding: utf-8 -*-
"""CLI 桥看门狗 —— 保证 Obsidian CLI 桥始终可用。

**为什么需要它**
DSH（Electron）用 Job Object 限制其进程树。实测结论（17+ 组对照）：
从后端派生的任何子进程——包括 subprocess.Popen / cmd start / ShellExecuteW
（等价资源管理器双击）/ CREATE_BREAKAWAY_FROM_JOB / DETACHED_PROCESS / schtasks——
**都无法访问 Obsidian CLI 命名管道**，CLI 会报 "The CLI is unable to find Obsidian"。
只有**由 DSH 进程树之外的进程**启动的桥才可用（例如开机自启、或用户双击 .bat）。

**本看门狗的做法**
由 Startup 快捷方式（explorer 派生，树外）启动，常驻后台：
1. 每 10 秒探测 8795 的 /exec version；
2. 端口没开 → 启动桥；
3. 端口开了但 CLI 不可用（桥被 DSH 树内的进程占了）→ 杀掉旧桥并重启；
4. 自身单实例运行（防止重复）。

启动方式：
- 开机自启：scripts/enable_autostart.ps1 已把根目录 *.bat 建成快捷方式，
  因此把本脚本包进一个 .bat 即可（见 启动CLI桥看门狗.bat）；
- 手动：双击 启动CLI桥看门狗.bat。
"""
from __future__ import annotations

import json
import os
import socket
import subprocess
import sys
import time
import urllib.request

PORT = 8795
POLL_SECONDS = 10
# 连续重启上限：防止「看门狗自身在 DSH 进程树内」时无限杀桥（实测会把好桥也杀掉）
MAX_RESTARTS = 3
NO_WINDOW = 0x08000000
HERE = os.path.dirname(os.path.abspath(__file__))
BRIDGE = os.path.join(HERE, "bridge_cli.py")
PYW = os.path.expandvars(r"%LOCALAPPDATA%\Programs\Python\Python312\pythonw.exe")
LOCK = os.path.join(os.environ.get("TEMP", HERE), "pkw_bridge_watchdog.lock")


def log(msg: str) -> None:
    ts = time.strftime("%H:%M:%S")
    line = f"[{ts}] {msg}"
    try:
        print(line, flush=True)
    except Exception:
        pass
    try:
        with open(os.path.join(HERE, "bridge_watchdog.log"), "a", encoding="utf-8") as f:
            f.write(line + "\n")
    except OSError:
        pass


def port_open(port: int = PORT) -> bool:
    try:
        with socket.create_connection(("127.0.0.1", port), timeout=0.6):
            return True
    except OSError:
        return False


def cli_ok(port: int = PORT) -> tuple[bool, str]:
    """通过桥执行 CLI version，判断 CLI 是否真的可用。"""
    try:
        payload = json.dumps({"args": ["version"]}).encode()
        req = urllib.request.Request(
            f"http://127.0.0.1:{port}/exec", data=payload, method="POST",
            headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=20) as r:
            d = json.loads(r.read().decode())
        if d.get("ok"):
            return True, str(d.get("stdout") or "").strip()
        return False, str(d.get("error") or "CLI 无响应")
    except Exception as exc:
        return False, str(exc)[:120]


def kill_port(port: int = PORT) -> None:
    """结束占用端口的进程（通常是不可用的旧桥）。"""
    try:
        out = subprocess.run(
            ["powershell", "-NoProfile", "-Command",
             f"$c=Get-NetTCPConnection -LocalPort {port} -State Listen -EA SilentlyContinue|"
             f"Select-Object -First 1; if($c){{$c.OwningProcess}}"],
            capture_output=True, timeout=20, creationflags=NO_WINDOW)
        for line in out.stdout.decode("utf-8", "replace").splitlines():
            pid = line.strip()
            if pid.isdigit():
                subprocess.run(["taskkill", "/F", "/PID", pid], capture_output=True,
                               timeout=15, creationflags=NO_WINDOW)
                log(f"已结束旧桥 PID={pid}")
    except Exception as exc:
        log(f"结束旧桥失败：{exc}")


def start_bridge() -> bool:
    runner = PYW if os.path.isfile(PYW) else sys.executable
    try:
        subprocess.Popen(
            [runner, BRIDGE, str(PORT)], cwd=HERE,
            stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL, creationflags=NO_WINDOW, close_fds=True)
        log(f"已启动桥（{os.path.basename(runner)}）")
        return True
    except Exception as exc:
        log(f"启动桥失败：{exc}")
        return False


def acquire_lock() -> bool:
    """单实例锁：用独占创建临时文件实现。"""
    try:
        if os.path.isfile(LOCK):
            # 检查锁文件里的 PID 是否还活着
            try:
                with open(LOCK, encoding="utf-8") as f:
                    old = int(f.read().strip() or 0)
                if old and old != os.getpid():
                    r = subprocess.run(["tasklist", "/FI", f"PID eq {old}"],
                                       capture_output=True, timeout=10,
                                       creationflags=NO_WINDOW)
                    if str(old) in r.stdout.decode("utf-8", "replace"):
                        return False        # 已有实例在跑
            except (ValueError, OSError):
                pass
        with open(LOCK, "w", encoding="utf-8") as f:
            f.write(str(os.getpid()))
        return True
    except OSError:
        return True


def main() -> None:
    if not acquire_lock():
        log("已有看门狗在运行，本实例退出")
        return
    if not os.path.isfile(BRIDGE):
        log(f"找不到桥脚本：{BRIDGE}")
        return

    log(f"看门狗启动（PID={os.getpid()}，端口={PORT}，轮询={POLL_SECONDS}s）")
    fails = 0
    restarts = 0
    healthy_once = False
    gave_up = False
    while True:
        try:
            if not port_open():
                log("端口未监听 → 启动桥")
                start_bridge()
                time.sleep(4)
            else:
                ok, msg = cli_ok()
                if ok:
                    fails = 0
                    restarts = 0
                    if not healthy_once:
                        healthy_once = True
                        log("桥已可用，进入守护状态")
                else:
                    fails += 1
                    log(f"CLI 不可用（{fails} 次）：{msg[:80]}")
                    if fails >= 2:
                        # 关键保护：最多连续重启 3 次。
                        # 若看门狗自身也在 DSH 进程树内，它启动的桥永远不可用，
                        # 无限重启会连「用户手动启动的好桥」一起杀掉（实测死循环）。
                        # 达到上限后停止重启，只保留探测，等外部（用户/开机自启）修好。
                        if restarts >= MAX_RESTARTS:
                            if not gave_up:
                                gave_up = True
                                log(f"已连续重启 {restarts} 次仍不可用 → 停止自动重启。"
                                    "请双击「启动CLI桥.bat」（看门狗自身可能受进程树限制）")
                        else:
                            restarts += 1
                            log(f"判定为不可用桥 → 第 {restarts}/{MAX_RESTARTS} 次重启")
                            kill_port()
                            time.sleep(2)
                            start_bridge()
                            fails = 0
                            time.sleep(4)
        except Exception as exc:
            log(f"循环异常：{exc}")
        time.sleep(POLL_SECONDS)


if __name__ == "__main__":
    main()
