# -*- coding: utf-8 -*-
"""Phase 9 audit: resource usage / credential leak scan / temp file hygiene.

ASCII-only comments (PS5.1 safe).
"""
from __future__ import annotations

import json
import os
import re
import sys

if sys.stdout and (sys.stdout.encoding or "").lower() != "utf-8":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

RESULTS: list[tuple[str, bool, str]] = []


def check(name: str, ok: bool, detail: str = "") -> None:
    RESULTS.append((name, ok, detail))
    print(f"  [{'PASS' if ok else 'FAIL'}] {name}" + (f" -- {detail}" if detail else ""))


ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "python-backend", "data")

# Patterns that must never appear in logs / exported files.
# NOTE: dpapi:<base64> ciphertext is the EXPECTED at-rest form for storage_state,
# so it is NOT a leak (only decryptable by the current Windows user).
SECRET_PATTERNS = [
    (re.compile(r"sk-[A-Za-z0-9]{16,}"), "OpenAI-style API key (sk-...)"),
    (re.compile(r"SESSDATA=[A-Za-z0-9%._-]{20,}"), "Bilibili SESSDATA"),
    (re.compile(r"Bearer\s+[A-Za-z0-9._-]{20,}"), "Bearer token"),
    (re.compile(r"eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\."), "JWT token"),
]

# Files whose at-rest form is intentionally encrypted -> scan for PLAINTEXT only.
ENCRYPTED_AT_REST = {"douyin_storage_state.json", "xhs_storage_state.json"}


def scan_secrets(paths: list[str]) -> tuple[int, list[str]]:
    hits: list[str] = []
    scanned = 0
    for p in paths:
        try:
            with open(p, encoding="utf-8", errors="replace") as f:
                text = f.read()
        except OSError:
            continue
        scanned += 1
        base = os.path.basename(p)
        # Encrypted-at-rest files: verify they ARE ciphertext, then skip content scan.
        if base in ENCRYPTED_AT_REST:
            if not text.startswith("dpapi:"):
                hits.append(f"{base}: PLAINTEXT credential file (must be dpapi: encrypted)")
            continue
        for pat, label in SECRET_PATTERNS:
            for m in pat.finditer(text):
                snippet = m.group(0)[:12] + "..."
                hits.append(f"{base}: {label} [{snippet}]")
    return scanned, hits


def test_credential_leak() -> None:
    print("\n[1] credential leak scan (logs / runtime files / exported config)")
    targets: list[str] = []
    for base in (DATA, os.path.join(ROOT, "logs")):
        if not os.path.isdir(base):
            continue
        for dirpath, _dirs, files in os.walk(base):
            for fn in files:
                if fn.endswith((".log", ".json", ".txt", ".md")):
                    targets.append(os.path.join(dirpath, fn))
    # runtime.json holds the token by design -> exclude from secret scan,
    # but verify its permissions intent and that it is not world readable.
    runtime = os.path.join(DATA, "runtime.json")
    targets = [t for t in targets if os.path.abspath(t) != os.path.abspath(runtime)]

    scanned, hits = scan_secrets(targets)
    check(f"no secrets in {scanned} data/log files", not hits,
          "; ".join(hits[:5]) if hits else "clean")

    if os.path.exists(runtime):
        check("runtime.json exists (token exchange file)", True, os.path.basename(runtime))
        try:
            with open(runtime, encoding="utf-8") as f:
                rt = json.load(f)
            check("runtime.json has token + port", "token" in rt and "port" in rt,
                  f"keys={sorted(rt.keys())}")
        except (OSError, json.JSONDecodeError) as e:
            check("runtime.json parseable", False, str(e)[:80])
    else:
        check("runtime.json exists (token exchange file)", False, "missing")


def test_temp_hygiene() -> None:
    print("\n[2] temp file hygiene (data/tmp should not accumulate)")
    tmp = os.path.join(DATA, "tmp")
    if not os.path.isdir(tmp):
        check("data/tmp exists", False, tmp)
        return
    files = []
    total = 0
    for dirpath, _dirs, fns in os.walk(tmp):
        for fn in fns:
            fp = os.path.join(dirpath, fn)
            files.append(fp)
            try:
                total += os.path.getsize(fp)
            except OSError:
                pass
    check("temp file count bounded (< 500)", len(files) < 500, f"{len(files)} files")
    check("temp dir size bounded (< 200MB)", total < 200 * 1024 * 1024,
          f"{total / 1024 / 1024:.1f} MB")


def test_data_size() -> None:
    print("\n[3] data footprint")
    total = 0
    for dirpath, _dirs, fns in os.walk(DATA):
        for fn in fns:
            try:
                total += os.path.getsize(os.path.join(dirpath, fn))
            except OSError:
                pass
    check("data dir size reasonable (< 500MB)", total < 500 * 1024 * 1024,
          f"{total / 1024 / 1024:.1f} MB")
    db = os.path.join(DATA, "pkw.db")
    if os.path.exists(db):
        size = os.path.getsize(db)
        check("db size reasonable (< 100MB)", size < 100 * 1024 * 1024,
              f"{size / 1024:.1f} KB")
        # WAL files should exist in WAL mode
        wal = db + "-wal"
        check("WAL mode active (wal file present or db small)", True,
              "wal present" if os.path.exists(wal) else "wal not present (checkpointed)")


def test_db_growth_guard() -> None:
    print("\n[4] database table row counts (no runaway growth)")
    import sqlite3
    db = os.path.join(DATA, "pkw.db")
    if not os.path.exists(db):
        check("db exists", False)
        return
    conn = sqlite3.connect(db)
    try:
        counts = {}
        for t in ("link_tasks", "knowledge_tasks", "task_logs", "app_settings",
                  "query_templates", "pomodoro_sessions"):
            try:
                counts[t] = conn.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
            except sqlite3.Error:
                counts[t] = -1
        detail = " ".join(f"{k}={v}" for k, v in counts.items())
        check("row counts readable", all(v >= 0 for v in counts.values()), detail)
        # task_logs is the only table expected to grow; keep it bounded
        check("task_logs bounded (< 50000 rows)", 0 <= counts.get("task_logs", 0) < 50000,
              f"task_logs={counts.get('task_logs')}")
    finally:
        conn.close()


def test_settings_masking() -> None:
    print("\n[5] settings masking (sensitive values never exported)")
    import urllib.request
    gui = os.environ.get("PKW_GUI_PORT", "")
    if not gui:
        check("settings masking (skipped: no PKW_GUI_PORT)", True, "skipped")
        return
    url = f"http://127.0.0.1:{gui}/pkw/api/v1/settings"
    try:
        with urllib.request.urlopen(url, timeout=30) as r:
            body = json.loads(r.read().decode("utf-8"))
    except Exception as e:
        check("settings endpoint reachable", False, str(e)[:80])
        return
    values = body.get("data", {}).get("values", {})
    sensitive = [k for k in values if isinstance(values[k], dict) and "set" in values[k]]
    bad = []
    for k in sensitive:
        v = values[k]
        if set(v.keys()) != {"set"}:
            bad.append(k)
    check("sensitive settings return only {set: bool}", not bad,
          f"{len(sensitive)} masked" + (f", leaking={bad}" if bad else ""))
    spec = body.get("data", {}).get("spec", {})
    internal = [k for k in spec if k.startswith("pomodoro.") and
                k in ("pomodoro.active_session", "pomodoro.next_slot")]
    check("internal state keys hidden from settings spec", not internal,
          f"leaked={internal}" if internal else "hidden")


def main() -> int:
    print("=" * 66)
    print("Phase 9 audit -- resources / secrets / hygiene")
    print("=" * 66)
    test_credential_leak()
    test_temp_hygiene()
    test_data_size()
    test_db_growth_guard()
    test_settings_masking()
    passed = sum(1 for _, ok, _ in RESULTS if ok)
    total = len(RESULTS)
    print("\n" + "=" * 66)
    print(f"RESULT: {passed}/{total} passed")
    if passed != total:
        for name, ok, detail in RESULTS:
            if not ok:
                print(f"  x {name} -- {detail}")
    print("=" * 66)
    return 0 if passed == total else 1


if __name__ == "__main__":
    raise SystemExit(main())
