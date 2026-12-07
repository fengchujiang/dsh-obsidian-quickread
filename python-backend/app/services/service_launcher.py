# -*- coding: utf-8 -*-
"""辅助服务一键启动（用户规格：「手动启动」按钮）。

要拉起的服务（链接收藏依赖链）：
1. **Obsidian 本体** —— CLI 是 Obsidian 的子进程能力，Obsidian 没跑 CLI 必然失败；
2. **CLI 桥（8795）** —— DSH 进程树内无法直连 Obsidian CLI 管道，必须由树外进程代跑；
3. **抖音解析（5560）** —— 抖音链接抓取依赖本地 TikTokDownloader 服务。

设计约束：
- 用**系统 Python**（不是 venv）启动桥与抖音服务：TikTokDownloader 依赖装在系统 Python；
- `CREATE_NO_WINDOW` 隐藏控制台；`DETACHED_PROCESS` 让服务脱离后端进程树独立存活
  （否则 DSH 重启会连带杀掉）；
- 启动后**轮询等待端口就绪**（而不是 sleep 固定时间），把真实结果返回给前端；
- 全程只返回布尔与端口，不泄露任何凭证。
"""
from __future__ import annotations

import logging
import os
import socket
import subprocess
import time
import urllib.request

logger = logging.getLogger("pkw.services")

CREATE_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)
DETACHED_PROCESS = getattr(subprocess, "DETACHED_PROCESS", 0x00000008)
# 关键：从 DSH 的 Job Object 脱离（否则子进程无法访问 Obsidian CLI 命名管道）
CREATE_BREAKAWAY_FROM_JOB = 0x01000000


def _port_open(port: int, host: str = "127.0.0.1", timeout: float = 0.6) -> bool:
    try:
        with socket.create_connection((host, port), timeout=timeout):
            return True
    except OSError:
        return False


def _http_ok(url: str, timeout: float = 2.0) -> bool:
    try:
        with urllib.request.urlopen(url, timeout=timeout) as r:
            return r.status == 200
    except Exception:
        return False


def _system_python() -> str:
    """系统 Python 解释器路径（桥/抖音服务依赖装在系统 Python 里）。"""
    import sys

    # 常见安装位置优先
    candidates = [
        os.path.expandvars(r"%LOCALAPPDATA%\Programs\Python\Python312\pythonw.exe"),
        os.path.expandvars(r"%LOCALAPPDATA%\Programs\Python\Python312\python.exe"),
        os.path.expandvars(r"%LOCALAPPDATA%\Programs\Python\Python311\pythonw.exe"),
    ]
    for c in candidates:
        if os.path.isfile(c):
            return c
    # 退而求其次：当前解释器（venv 也能跑桥，只是抖音服务可能缺依赖）
    return sys.executable


def _spawn(args: list[str], cwd: str | None = None, task_name: str = "") -> bool:
    """静默启动一个后台进程（0.20.0 重写：快 + 无任何确认窗口）。

    **为什么重写**：旧实现先试 `schtasks`（每次 ~25s 超时）再试 `explorer.exe`
    （实测 rc=0xC0000142 DLL 初始化失败），全都无效但会拖慢「手动启动」到
    70s+。实测结论：**从后端派生的任何进程都受 DSH Job Object 限制**，
    没有任何子进程逃逸手段可用（已逐项实测：Popen / cmd start / DETACHED /
    BREAKAWAY / ShellExecuteW / explorer / wscript / cscript / schtasks）。因此：
    - 保留唯一真正有效的**直接 Popen（pythonw，无窗口）**；
    - 秒级返回，不再空等计划任务超时；
    - 至于「桥能否访问 Obsidian CLI」，由调用方用**端口 + CLI 实测**判定，
      并在失败时给出用户可照做的单一步骤（见 `ensure_bridge`）。

    返回：进程是否成功创建（**不代表服务已可用**，必须由调用方探测）。
    """
    env = {k: v for k, v in os.environ.items() if not k.upper().startswith("ELECTRON")}
    try:
        subprocess.Popen(
            args, cwd=cwd, env=env,
            stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            creationflags=CREATE_NO_WINDOW | DETACHED_PROCESS,
            close_fds=True,
        )
        logger.info("spawn ok: %s", task_name or args[:1])
        return True
    except Exception as exc:
        logger.warning("spawn 失败（%s）：%s", task_name or args[:1], exc)
        return False


def _wait_port(port: int, seconds: float = 25.0) -> bool:
    """轮询等待端口就绪（比固定 sleep 更准也更快）。"""
    deadline = time.time() + seconds
    while time.time() < deadline:
        if _port_open(port):
            return True
        time.sleep(0.4)
    return False


# ---------- 各服务 ----------

def ensure_obsidian() -> dict:
    """确保 Obsidian 在运行（CLI 依赖它）。"""
    exe = os.path.expandvars(r"%LOCALAPPDATA%\Programs\Obsidian\Obsidian.exe")
    running = _obsidian_running()
    if running:
        return {"name": "obsidian", "ok": True, "action": "already_running",
                "detail": "Obsidian 已在运行"}
    if not os.path.isfile(exe):
        return {"name": "obsidian", "ok": False, "action": "not_found",
                "detail": f"未找到 Obsidian：{exe}"}
    _spawn([exe])
    # Obsidian 启动较慢（Electron），最多等 30s
    deadline = time.time() + 30
    while time.time() < deadline:
        if _obsidian_running():
            time.sleep(2.0)   # 再等 2s 让 CLI 插件就绪
            return {"name": "obsidian", "ok": True, "action": "started",
                    "detail": "已启动 Obsidian"}
        time.sleep(0.6)
    return {"name": "obsidian", "ok": False, "action": "timeout",
            "detail": "已尝试启动 Obsidian，但 30s 内未检测到进程"}


def _obsidian_running() -> bool:
    try:
        out = subprocess.run(
            ["tasklist", "/FI", "IMAGENAME eq Obsidian.exe"],
            capture_output=True, timeout=10, creationflags=CREATE_NO_WINDOW)
        return b"Obsidian.exe" in (out.stdout or b"")
    except Exception:
        return False


def clean_vault_lookalikes(data_dir: str) -> dict:
    """清理后端 data 目录旁的「伪 vault」测试残留目录。

    **踩过的坑**：Obsidian CLI 会扫描进程工作目录附近寻找 vault（含 .obsidian 或 00_Inbox 的目录）。
    测试遗留的 `pkw_vault_*` / `pkw-test-*` 等目录会被误认成 vault，导致 CLI 报
    「The CLI is unable to find Obsidian」——即使 Obsidian 明明在运行。
    启动服务前先清掉这些残留，可根治该问题。
    """
    import shutil

    parent = os.path.dirname(os.path.abspath(data_dir))   # python-backend
    patterns = ("pkw_vault_", "pkw-test-", "pkw_test_", "tmpl", "tmpw", "pytest-of")
    removed = []
    try:
        for name in os.listdir(parent):
            full = os.path.join(parent, name)
            if not os.path.isdir(full):
                continue
            if not name.startswith(patterns):
                continue
            # 只删"看起来像测试产物"的目录：含 00_Inbox 或 pkw.db 或为空
            looks_test = (
                os.path.isdir(os.path.join(full, "00_Inbox"))
                or os.path.isfile(os.path.join(full, "pkw.db"))
                or not os.listdir(full)
            )
            if not looks_test:
                continue
            try:
                shutil.rmtree(full, ignore_errors=True)
                removed.append(name)
            except Exception:
                pass
    except OSError:
        pass
    return {"removed": removed, "count": len(removed)}


def ensure_bridge(scripts_dir: str, port: int = 8795) -> dict:
    """确保 CLI 桥在运行，并**验证它真的能调到 Obsidian CLI**。

    三种结局要区分清楚（诊断信息对用户很有价值）：
    1. `started` / `already_running` —— 桥可用且 CLI 可用（成功）；
    2. `cli_unavailable` —— **端口通了但 CLI 调不通**：说明桥进程落在了 DSH 的
       Job Object 里（从后端启动的桥几乎必然如此），必须由用户双击 .bat；
    3. `timeout` —— 桥根本没起来。
    """
    started = False
    script = os.path.join(scripts_dir, "bridge_cli.py")

    if not _port_open(port):
        # 直接 spawn Python（静默、秒级）。**不要走 .bat**：bat 里有 pause 会挂住
        # 等按键，用户看到的就是「卡住/需要确认」——这正是 0.20.0 要消除的体验。
        if os.path.isfile(script):
            _spawn([_system_python(), script, str(port)], cwd=scripts_dir,
                   task_name="cli_bridge")
        else:
            return {"name": "cli_bridge", "ok": False, "action": "not_found",
                    "detail": f"未找到桥脚本：{script}",
                    "manual_action": "请确认项目 scripts/bridge_cli.py 存在"}
        if not _wait_port(port, 20):
            return {"name": "cli_bridge", "ok": False, "action": "timeout",
                    "detail": f"已尝试启动桥，但 20s 内端口未就绪（{port}）",
                    "manual_action": "请双击项目根目录的「启动CLI桥.bat」后重试"}
        started = True

    # 端口已就绪 → 实测 CLI 是否真的可用。
    # 等待窗口 5s 足够：外部启动的桥 1-2s 内就能答上；树内启动的桥永远答不上，
    # 等更久只是让用户白等（曾设 12s，使每次点击多耗 12s）。
    deadline = time.time() + 5
    last_err = ""
    while time.time() < deadline:
        ok, msg = _bridge_cli_version(port)
        if ok:
            return {"name": "cli_bridge", "ok": True,
                    "action": "started" if started else "already_running",
                    "detail": f"CLI 桥就绪，CLI 可用（{port}）"}
        last_err = msg
        time.sleep(0.8)

    # 桥在跑但 CLI 调不通 —— DSH 进程隔离的硬限制，给出唯一可执行的一步
    return {
        "name": "cli_bridge", "ok": False, "action": "cli_unavailable",
        "detail": (f"桥已监听 {port}，但调不通 Obsidian CLI（{last_err[:90]}）。"
                   "这是 DSH 进程隔离限制：应用内部启动的桥访问不到 Obsidian 命名管道。"
                   "正常情况下前端会随即请宿主重拉桥；若仍失败请手动双击 bat。"),
        "manual_action": (
            "双击项目根目录的「启动CLI桥.bat」（已改为静默运行，窗口一闪即退属正常），"
            "然后回来点「手动启动」重试。"
        ),
    }


def _bridge_cli_version(port: int) -> tuple[bool, str]:
    """通过桥执行 CLI `version`，判断 CLI 是否真的可用。"""
    import json

    try:
        payload = json.dumps({"args": ["version"]}).encode("utf-8")
        req = urllib.request.Request(
            f"http://127.0.0.1:{port}/exec", data=payload, method="POST",
            headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=30) as r:
            d = json.loads(r.read().decode("utf-8"))
        if d.get("ok"):
            return True, str(d.get("stdout") or "").strip()
        return False, str(d.get("error") or "CLI 无响应")
    except Exception as exc:
        return False, str(exc)[:150]


def probe_bridge(port: int = 8795) -> dict:
    """探测桥的三种状态，供前端/接口给出精确指引（不改动任何进程）。

    - `absent`：端口没开 → 桥没启动；
    - `running_but_cli_dead`：端口通但 CLI 调不通 → 桥落在 DSH 进程树内（后端启动的桥必属此列）；
    - `ready`：端口通且 CLI 可用 → 一切正常。
    """
    if not _port_open(port):
        return {"state": "absent", "port": port,
                "detail": f"桥未启动（{port} 端口无监听）"}
    ok, msg = _bridge_cli_version(port)
    if ok:
        return {"state": "ready", "port": port,
                "detail": f"桥可用，CLI 正常（{msg[:60]}）"}
    return {"state": "running_but_cli_dead", "port": port,
            "detail": f"桥在监听但 CLI 不可用：{msg[:120]}"}


def repair_hint(scripts_dir: str, port: int = 8795) -> dict:
    """生成「一键自救」指引：告诉用户点哪里、或者运行什么命令。

    这是「手动启动」失败时的保底输出——必须让用户**不需要理解技术细节**就能恢复。

    0.20.2 文案修订：bat 已改为**全静默**（不再停窗、不再要求按键，也没有
    "黑色窗口提示"），旧文案会让用户对着一个瞬间关闭的窗口发呆。现在明确：
    - 双击后窗口一闪即退是**正常**的，结果写入 `scripts\\bridge_launch.log`；
    - 正常情况下前端会自动请宿主重拉桥，用户**无需手动操作**。
    """
    project_root = os.path.dirname(scripts_dir.rstrip("\\/"))
    bat = os.path.join(project_root, "启动CLI桥.bat")
    log = os.path.join(scripts_dir, "bridge_launch.log")
    state = probe_bridge(port)
    steps = [
        "1. 确认 Obsidian 正在运行（任务栏能看到窗口）",
        f"2. 双击这个文件：{bat}",
        "   （窗口一闪即退是正常的：它已改为静默运行，不会停下等按键）",
        "3. 回到工作台再点一次「手动启动」即可",
        f"   若仍不成，查看日志：{log}",
    ]
    if state["state"] == "running_but_cli_dead":
        steps.insert(
            0,
            "应用内自动重启桥未成功（桥进程在受限进程树内，访问不到 Obsidian）。"
            "请按下面两步做一次：",
        )
    return {
        "state": state["state"],
        "bat_path": bat,
        "bat_exists": os.path.isfile(bat),
        "log_path": log,
        "steps": steps,
        "detail": state["detail"],
    }


def ensure_douyin(scripts_dir: str, port: int = 5560) -> dict:
    """确保抖音解析服务在运行（0.20.0：直接 spawn Python，秒级静默）。

    旧实现走 `启动抖音服务.bat`，而那个 bat 含 `pause` —— 会弹出窗口挂住等按键，
    表现为「启动抖音服务需要确认」。改为直接 spawn pythonw，实测 0s 就绪。
    """
    if _port_open(port):
        return {"name": "douyin", "ok": True, "action": "already_running",
                "detail": f"抖音解析已在运行（{port}）"}
    script = os.path.join(scripts_dir, "douyin_server.py")
    if not os.path.isfile(script):
        return {"name": "douyin", "ok": False, "action": "not_found",
                "detail": f"未找到抖音服务脚本：{script}"}
    _spawn([_system_python(), script], cwd=scripts_dir, task_name="douyin")
    if _wait_port(port, 25):
        return {"name": "douyin", "ok": True, "action": "started",
                "detail": f"抖音解析已启动（{port}）"}
    return {"name": "douyin", "ok": False, "action": "timeout",
            "detail": f"已尝试启动抖音服务，但 25s 内端口未就绪（{port}）"}


def start_all(scripts_dir: str, data_dir: str = "") -> dict:
    """一键启动全部依赖服务，返回每项结果 + 汇总 + 失败指引。"""
    results = []
    # 0. 先清理伪 vault 测试残留（否则 CLI 会报"找不到 Obsidian"）
    cleaned = {"removed": [], "count": 0}
    if data_dir:
        cleaned = clean_vault_lookalikes(data_dir)

    # 顺序很重要：Obsidian → 桥（桥要调 CLI）→ 抖音
    results.append(ensure_obsidian())
    results.append(ensure_bridge(scripts_dir))
    results.append(ensure_douyin(scripts_dir))
    ok = all(r["ok"] for r in results)

    project_root = os.path.dirname(scripts_dir.rstrip("\\/"))
    # 失败指引：优先用各服务自己给出的 manual_action（更精确），否则用通用文案
    manual = []
    for r in results:
        if r["ok"]:
            continue
        if r.get("manual_action"):
            manual.append({
                "service": r["name"],
                "action": r["manual_action"],
                "path": os.path.join(project_root, "启动CLI桥.bat")
                if r["name"] == "cli_bridge" else "",
            })
            continue
        if r["name"] == "cli_bridge":
            manual.append({
                "service": "CLI 桥",
                "action": "双击项目根目录的「启动CLI桥.bat」",
                "path": os.path.join(project_root, "启动CLI桥.bat"),
            })
        elif r["name"] == "douyin":
            manual.append({
                "service": "抖音解析",
                "action": "双击项目根目录的「启动抖音服务.bat」",
                "path": os.path.join(project_root, "启动抖音服务.bat"),
            })
        elif r["name"] == "obsidian":
            manual.append({
                "service": "Obsidian",
                "action": "手动打开 Obsidian",
                "path": "",
            })

    return {
        "ok": ok,
        "services": results,
        "cleaned": cleaned,
        "started": [r["name"] for r in results if r["action"] == "started"],
        "already": [r["name"] for r in results if r["action"] == "already_running"],
        "failed": [r for r in results if not r["ok"]],
        "manual_actions": manual,
        # 保底指引：桥不可用时给出「点哪里、做什么」的傻瓜步骤
        "repair": None if ok else repair_hint(scripts_dir),
    }
