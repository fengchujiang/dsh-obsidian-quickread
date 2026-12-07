# -*- coding: utf-8 -*-
"""Obsidian 官方 CLI 封装 —— 严格按官方文档命令操作，不直接改写库内笔记文件。

前置条件（官方文档要求）：
- Obsidian 1.12.7+ 安装器
- Obsidian 设置 → 通用 → 高级 → 启用 Command line interface（并注册）
- Obsidian 应用运行中（未运行时，首条命令会自动拉起应用）

调用方式：优先 PATH 中的 obsidian；否则用 Obsidian.com 终端重定向器全路径。
所有命令自动前置 vault=<name>（官方要求必须为第一个参数）。
"""
import json
import os
import re
import shutil
import subprocess
import time

_COM_CANDIDATES = [
    os.path.join(os.environ.get("LOCALAPPDATA", ""), "Programs", "Obsidian", "Obsidian.com"),
    r"C:\Program Files\Obsidian\Obsidian.com",
]

# 不作为内链候选的系统文件名
SKIP_TITLES = {"标签词典", "链接精华模板", "已读归档", "欢迎收藏", "CLI转义测试", "欢迎"}
SKIP_FOLDERS = ("04_Templates", "05_Dashboards")

# 引号模式：False=把 ASCII 双引号改写为弯引号（保守）；True=原样透传（由转义往返测试决定）
RAW_QUOTES = {"on": False}


class CliUnavailableError(RuntimeError):
    """CLI 未启用 / 未找到 —— 需用户手动处理。"""


class CliCommandError(RuntimeError):
    """CLI 命令执行失败。"""


# ---- CLI 桥（DSH 进程树内无法连接 Obsidian CLI 管道时的逃生通道） ----
# 桥由用户双击「启动CLI桥.bat」启动（干净进程树），本后端经 HTTP 调用。
# 配置：settings 的 links.cli_bridge_url（默认 http://127.0.0.1:8795）。
_BRIDGE_CACHE: dict[str, tuple[float, bool]] = {"ok": {}, "ts": {}}


def load_config():
    """配置桥：返回旧键名 dict，值来自 SQLite app_settings（敏感值已解密）。"""
    from ..legacy_bridge import load_config as _bridge_load

    return _bridge_load()


def _bridge_url() -> str:
    try:
        cfg = load_config()
        return (cfg.get("cli_bridge_url") or "").strip().rstrip("/")
    except Exception:
        return ""


def bridge_health(force: bool = False) -> bool:
    import time as _t
    import urllib.request

    url = _bridge_url()
    if not url:
        return False
    if not force and _t.time() - _BRIDGE_CACHE["ts"].get(url, 0) < 15:
        return _BRIDGE_CACHE["ok"].get(url, False)
    ok = False
    try:
        with urllib.request.urlopen(url + "/health", timeout=3) as r:
            ok = r.status == 200
    except Exception:
        ok = False
    _BRIDGE_CACHE["ts"][url] = _t.time()
    _BRIDGE_CACHE["ok"][url] = ok
    return ok


def _bridge_run(*args, timeout=120):
    import urllib.request

    url = _bridge_url() + "/exec"
    payload = json.dumps({"args": [str(a) for a in args], "timeout": timeout}).encode("utf-8")
    req = urllib.request.Request(url, data=payload, method="POST",
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout + 10) as r:
        d = json.loads(r.read().decode("utf-8"))
    if not d.get("ok"):
        detail = str(d.get("error") or d.get("stderr") or d.get("stdout") or "")[:300]
        if "CLI 超时" in detail:
            raise CliCommandError("CLI 超时（经桥）")
        raise CliCommandError(f"CLI 执行失败（经桥）: {detail}")
    return int(d.get("rc") or 0), str(d.get("stdout") or "")


def run(*args, timeout=120, wait_on_boot=8):
    """执行 CLI 命令，返回 (returncode, stdout)。

    顺序：本地直连 → 失败且桥在线时走 CLI 桥 → 均失败抛 CliUnavailableError。
    """
    e = _exe()
    if e:
        cmd = [e, "vault=" + _vault()] + [str(a) for a in args]
        for attempt in range(2):
            try:
                proc = subprocess.run(cmd, capture_output=True, timeout=timeout,
                                      creationflags=_NO_WINDOW)
            except subprocess.TimeoutExpired:
                raise CliCommandError("CLI 超时: " + " ".join(str(a) for a in args[:3]))
            out = proc.stdout.decode("utf-8", "replace")
            err = proc.stderr.decode("utf-8", "replace")
            combined = out + err
            if "is not enabled" in combined:
                raise CliUnavailableError(
                    "Obsidian CLI 未启用：请打开 Obsidian → 设置 → 通用 → 高级 → "
                    "启用 Command line interface（唯一手动步骤），然后重试")
            if "unable to find Obsidian" in combined:
                break  # 本地树内连不上管道 → 尝试 CLI 桥
            if proc.returncode != 0 and not out.strip():
                raise CliCommandError(
                    f"CLI 执行失败 rc={proc.returncode}: {err.strip()[:300]}")
            return proc.returncode, out
    # 本地不可用 → CLI 桥
    if bridge_health():
        return _bridge_run(*args, timeout=timeout)
    if not e:
        raise CliUnavailableError(
            "未找到 Obsidian CLI，且 CLI 桥未启动。请在 Obsidian快读 目录双击「启动CLI桥.bat」"
            "（或在 Obsidian 设置→通用→高级 启用 Command line interface）")
    raise CliUnavailableError(
        "Obsidian CLI 不可达（DSH 进程树限制），且 CLI 桥未启动。"
        "请双击 Obsidian快读 目录下的「启动CLI桥.bat」后重试")


def _exe():
    p = shutil.which("obsidian")
    if p:
        return p
    for c in _COM_CANDIDATES:
        if c and os.path.exists(c):
            return c
    return None


def _vault():
    """库名称必须显式配置：不再回落到某个写死的库名（那会让没配置的用户
    静默指向一个不存在的库，报错信息还完全看不出原因）。"""
    name = (load_config().get("vault_name") or "").strip()
    if not name:
        raise CliCommandError(
            "未设置 Obsidian 库名称。请到「设置 → Obsidian → 库名称」填写你的库名"
            "（必须与 .obsidian 所在文件夹同名），保存后重试。")
    return name


# Windows：控制台程序（Obsidian.com）从 GUI 进程（pythonw）调用时会弹黑窗，
# CREATE_NO_WINDOW 让全部 CLI 调用完全静默后台化（用户曾被高频闪窗干扰输入）
_NO_WINDOW = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0


def _obsidian_process_running():
    """检测 Obsidian 进程是否存在（不触发 CLI 的自动拉起行为）。"""
    if os.name != "nt":
        return True
    try:
        p = subprocess.run(["tasklist", "/FI", "IMAGENAME eq Obsidian.exe"],
                           capture_output=True, timeout=10,
                           creationflags=_NO_WINDOW)
        return b"Obsidian.exe" in p.stdout
    except Exception:
        return True  # 检测失败时保守放行，交给 CLI 判断


# （旧版 run() 已由上方带 CLI 桥回退的新版取代——勿在此重复定义）
        return proc.returncode, out
    raise CliCommandError("unreachable")


# ---------- 内容转义与长文分块（官方：content 用 \\n 表换行、\\t 表 tab） ----------

def esc_content(content):
    content = content.replace("\r\n", "\n").replace("\r", "\n")
    # 原文中已有的 \n \t 字面量（如代码），防被 CLI 二次解释
    content = re.sub(r"\\(?=[nt])", "/", content)
    content = content.replace("\t", "\\t")
    content = content.replace("\n", "\\n")
    if not RAW_QUOTES["on"]:
        content = content.replace('"', "”")  # 直引号 → 弯引号，规避命令行引号歧义
    return content


def _chunks(s, size=1000):
    """按换行字面量边界分块。
    实测（2026-11-08 二分验证）：content 参数 >1500 字符时 CLI 重定向器会丢参，
    Obsidian 端 JSON 解析崩溃（Error 弹窗 + IPC 阻塞），故每块 ≤1000 字符留足余量。
    注意：不得把 \n 字面量从中间切开（否则块尾孤立反斜杠会被写进文件）。"""
    parts = []
    while len(s) > size:
        cut = s.rfind("\\n", 0, size + 1)
        cut = cut + 2 if cut > 0 else size
        if cut > 0 and s[cut - 1] == "\\":  # 防止切断 \n 字面量
            cut -= 1
        if cut <= 0:
            cut = size
        parts.append(s[:cut])
        s = s[cut:]
    if s:
        parts.append(s)
    return parts or [""]


# ---------- 笔记文件操作 ----------

def _exists(path):
    """文件是否存在（CLI 对缺失文件的报错可能走 stdout 且 rc=0，需检查文本）。"""
    try:
        out = read_note(path)
        return "not found" not in out and not out.startswith("Error")
    except Exception:
        return False


def create_note(path, content):
    """创建笔记；已存在则报错（CLI 同名会静默生成 'name 1.md' 副本，必须前置拦截）。
    超长内容自动 create + append 分块。"""
    if _exists(path):
        raise CliCommandError(f"笔记已存在，拒绝覆盖: {path}")
    parts = _chunks(esc_content(content))
    rc, out = run("create", f"path={path}", f"content={parts[0]}")
    if rc != 0:
        raise CliCommandError(f"创建失败: {path} :: {out.strip()[:200]}")
    if not _exists(path):
        raise CliCommandError(f"创建后未找到目标文件（CLI 可能生成了重名副本）: {path}")
    for p in parts[1:]:
        run("append", f"path={path}", f"content={p}")
    return path


def read_note(path):
    return run("read", f"path={path}")[1]


def delete_note(path):
    return run("delete", f"path={path}")  # 官方默认进回收站


def open_note(path):
    return run("open", f"path={path}", "newtab")


def rename_note(path, new_name):
    return run("rename", f"path={path}", f"name={new_name}")


def move_note(path, to):
    return run("move", f"path={path}", f"to={to}")


def property_set(path, name, value, type_=None):
    args = ["property:set", f"path={path}", f"name={name}", f"value={value}"]
    if type_:
        args.append(f"type={type_}")
    return run(*args)


def mark_read(path):
    """已读归档：status→已读 → 去 📥 前缀 → 移入 01_Notes（官方：move 自动更新内链）。"""
    property_set(path, "status", "已读", "text")
    d, base = os.path.split(path)
    if base.endswith(".md"):
        base = base[:-3]
    if base.startswith("📥"):
        clean = base.replace("📥", "", 1).lstrip()
        rename_note(path, clean)
        path = (d + "/" if d else "") + clean + ".md"
    move_note(path, "01_Notes")
    new_path = "01_Notes/" + os.path.basename(path)
    if not _exists(new_path):
        raise CliCommandError(f"归档失败：{new_path} 未找到（请检查 Obsidian 是否运行）")
    return new_path


# ---------- 查询 / 上下文 ----------

def _extract_md_paths(text):
    """从 CLI 输出提取 .md 路径。注意：路径可含空格，必须按行取，不能用排除空格的正则。"""
    text = (text or "").strip()
    paths = []
    if text.startswith("[") or text.startswith("{"):
        try:
            d = json.loads(text)
            items = d if isinstance(d, list) else (d.get("paths") or d.get("files") or [])
            for it in items:
                p = it.get("path") if isinstance(it, dict) else str(it)
                if p and p.endswith(".md") and p not in paths:
                    paths.append(p)
            if paths:
                return paths
        except Exception:
            pass
    for line in text.splitlines():
        p = line.strip().strip('"').rstrip(",")
        if (p.endswith(".md") and "/" in p
                and not p.startswith(("Error", "=", "=>")) and p not in paths):
            paths.append(p)
    return paths


def list_files(folder=None):
    """全库 .md 文件 → [(path, title)]。"""
    args = ["files", "ext=md"]
    if folder:
        args.append(f"folder={folder}")
    rc, out = run(*args)
    result = []
    for p in _extract_md_paths(out):
        name = os.path.basename(p)[:-3]
        result.append((p, name))
    return result


def link_candidates():
    """内链候选标题清单（排除模板/仪表盘/系统文件）。"""
    out = []
    for p, name in list_files():
        if any(p.startswith(f) for f in SKIP_FOLDERS) or name in SKIP_TITLES \
                or name.startswith("_"):
            continue
        out.append((p, name))
    return out


def find_by_url(url):
    """按 source URL 查重：返回已存在笔记路径或 None。
    注意：查询串含 "https:" 会被 Obsidian 搜索当作操作符报错，必须去掉协议前缀。"""
    q = re.sub(r"^https?://", "", str(url)).strip().rstrip("/")
    if not q:
        return None
    rc, out = run("search", f"query={q}", "format=json")
    paths = _extract_md_paths(out)
    if not paths:  # json 失败退回纯文本
        paths = _extract_md_paths(run("search", f"query={q}")[1])
    return paths[0] if paths else None


def list_tags():
    """标签 → {标签名: 次数}。优先 json 输出，失败按 tsv 解析。"""
    try:
        rc, out = run("tags", "counts", "format=json")
        d = json.loads(out)
        if isinstance(d, dict) and isinstance(d.get("tags"), list):
            d = d["tags"]
        if isinstance(d, list):
            return {str(t.get("tag") or t.get("name")): int(t.get("count") or 0)
                    for t in d if isinstance(t, dict)}
        if isinstance(d, dict):
            return {str(k).lstrip("#"): int(v) for k, v in d.items()}
    except Exception:
        pass
    tags = {}
    rc, out = run("tags", "counts")
    for line in out.splitlines():
        bits = line.strip().lstrip("#").split("\t")
        if len(bits) >= 2 and bits[-1].isdigit():
            tags["\t".join(bits[:-1])] = int(bits[-1])
    return tags


# ---------- 插件 / 治理 ----------

def plugin_install(pid):
    return run("plugin:install", f"id={pid}", "enable")


def commands_list(prefix=""):
    args = ["commands"]
    if prefix:
        args.append(f"filter={prefix}")
    return run(*args)[1]


def audit():
    """治理审计：幽灵链接 / 孤儿 / 死端 / 标签分布 / 文件夹。"""
    result = {}
    for key, cmd in [
        ("unresolved", ("unresolved", "counts", "format=json")),
        ("orphans_total", ("orphans", "total")),
        ("deadends_total", ("deadends", "total")),
        ("tags", ("tags", "counts", "format=json")),
        ("folders", ("folders",)),
    ]:
        try:
            result[key] = run(*cmd)[1].strip()
        except Exception as e:
            result[key] = f"ERROR: {e}"
    return result


def check_cli():
    """可用性自检，返回 (ok, message)。

    顺序：Obsidian 进程预检（防反复拉起）→ 本地 CLI → CLI 桥。
    桥在线时跳过进程预检（桥在 DSH 树外，可安全自动拉起 Obsidian）。"""
    bridge_ok = bridge_health()
    if not os.name == "nt" or _obsidian_process_running() or bridge_ok:
        try:
            rc, out = run("version", timeout=30)
            return True, out.strip()
        except CliUnavailableError as exc:
            return False, str(exc)
        except Exception as exc:
            return False, str(exc)
    return False, "Obsidian 未运行（写入笔记时会自动拉起；如需收集请先打开 Obsidian）"
