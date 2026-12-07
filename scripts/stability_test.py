# -*- coding: utf-8 -*-
"""Phase 9 stability test: long-run / concurrency / fault injection / resource audit.

Usage: python scripts/stability_test.py --gui PORT
Runs against the REAL backend (through the GUI /pkw reverse proxy), no mocks.
NOTE: keep this file ASCII-only in comments to avoid PS5.1 encoding corruption.
"""
from __future__ import annotations

import argparse
import concurrent.futures as cf
import json
import os
import sys
import time
import urllib.error
import urllib.request

if sys.stdout and (sys.stdout.encoding or "").lower() != "utf-8":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

RESULTS: list[tuple[str, bool, str]] = []


def check(name: str, ok: bool, detail: str = "") -> None:
    RESULTS.append((name, ok, detail))
    print(f"  [{'PASS' if ok else 'FAIL'}] {name}" + (f" -- {detail}" if detail else ""))


class Api:
    def __init__(self, base: str, root: str):
        self.base = base.rstrip("/")
        self.root = root.rstrip("/")

    def _req(self, path: str, method: str = "GET", body=None, timeout: float = 120):
        url = f"{self.base}{path}"
        data = None
        headers = {"Accept": "application/json"}
        if body is not None:
            data = json.dumps(body, ensure_ascii=False).encode("utf-8")
            headers["Content-Type"] = "application/json; charset=utf-8"
        req = urllib.request.Request(url, data=data, headers=headers, method=method)
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                raw = r.read().decode("utf-8")
                return r.status, (json.loads(raw) if raw else {})
        except urllib.error.HTTPError as e:
            raw = e.read().decode("utf-8", "replace")
            try:
                return e.code, json.loads(raw)
            except json.JSONDecodeError:
                return e.code, {"raw": raw[:400]}
        except Exception as e:
            return 0, {"error": str(e)[:200]}

    def health(self, timeout: float = 10):
        req = urllib.request.Request(f"{self.root}/api/health",
                                     headers={"Accept": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.status, json.loads(r.read().decode("utf-8") or "{}")
        except urllib.error.HTTPError as e:
            return e.code, {}
        except Exception as e:
            return 0, {"error": str(e)[:200]}

    def get(self, p, **kw):
        return self._req(p, "GET", **kw)

    def post(self, p, body=None, **kw):
        return self._req(p, "POST", body, **kw)

    def put(self, p, body=None, **kw):
        return self._req(p, "PUT", body, **kw)

    def delete(self, p, **kw):
        return self._req(p, "DELETE", **kw)


# ---------- 1. long run ----------

def test_longrun(api: Api, seconds: int = 20) -> None:
    print(f"\n[1] long-run stability ({seconds}s health polling)")
    ok_count = 0
    t0 = time.time()
    latencies: list[float] = []
    while time.time() - t0 < seconds:
        s = time.time()
        code, body = api.health(timeout=10)
        latencies.append((time.time() - s) * 1000)
        if code == 200 and body.get("ok"):
            ok_count += 1
        time.sleep(0.5)
    total = len(latencies)
    check("health check zero failures", ok_count == total, f"{ok_count}/{total}")
    if latencies:
        avg = sum(latencies) / len(latencies)
        p95 = sorted(latencies)[max(0, int(len(latencies) * 0.95) - 1)]
        check("latency acceptable (p95 < 500ms)", p95 < 500, f"avg={avg:.0f}ms p95={p95:.0f}ms")


# ---------- 2. concurrent reads ----------

def test_concurrent_state(api: Api, n: int = 20) -> None:
    print(f"\n[2] concurrent state reads ({n} parallel)")
    with cf.ThreadPoolExecutor(max_workers=10) as ex:
        results = list(ex.map(lambda _: api.get("/pomodoro/state", timeout=20), range(n)))
    ok = sum(1 for code, body in results if code == 200 and body.get("ok"))
    check("all concurrent reads succeed", ok == n, f"{ok}/{n}")
    fields_ok = all(
        all(k in body.get("data", {}) for k in ("mode", "remaining_seconds", "config"))
        for code, body in results if code == 200)
    check("response shape consistent (no missing fields)", fields_ok)


# ---------- 3. pomodoro op sequence ----------

def test_pomodoro_ops(api: Api) -> None:
    print("\n[3] pomodoro op sequence (start->pause->resume->reset)")
    api.post("/pomodoro/reset")
    code, body = api.post("/pomodoro/start", {"mode": "focus"})
    check("start ok", code == 200 and body["data"]["running"], f"code={code}")
    time.sleep(1.2)
    code, body = api.post("/pomodoro/pause")
    paused_rem = body["data"]["remaining_seconds"]
    check("pause freezes remaining", code == 200 and body["data"]["paused"], f"remaining={paused_rem}s")
    time.sleep(1.5)
    code, body = api.get("/pomodoro/state")
    check("remaining unchanged while paused",
          body["data"]["remaining_seconds"] == paused_rem,
          f"{body['data']['remaining_seconds']}s == {paused_rem}s")
    code, body = api.post("/pomodoro/resume")
    check("resume running again", code == 200 and body["data"]["running"])
    code, body = api.post("/pomodoro/reset")
    check("reset back to idle", code == 200 and not body["data"]["active"])


# ---------- 4. fault injection: invalid inputs ----------

def test_invalid_inputs(api: Api) -> None:
    print("\n[4] fault injection: invalid inputs must return structured errors (no crash)")
    cases = [
        ("empty knowledge text", "POST", "/knowledge/tasks/text", {"content": ""}, (400, 422)),
        ("too-short knowledge text", "POST", "/knowledge/tasks/text", {"content": "x"}, (400, 422)),
        ("invalid url", "POST", "/knowledge/tasks/url", {"url": "not-a-url"}, (400, 422)),
        ("organize nonexistent task", "POST", "/knowledge/tasks/NOTEXIST/organize", None, (400, 404)),
        ("write nonexistent task", "POST", "/knowledge/tasks/NOTEXIST/write", {"folder": "00_Inbox"}, (400, 404)),
        ("delete nonexistent template", "DELETE", "/dataview/templates/NOTEXIST", None, (400, 404)),
        ("invalid pomodoro mode", "POST", "/pomodoro/start", {"mode": "bogus"}, (400, 422)),
        ("out-of-range pomodoro config", "PUT", "/pomodoro/config", {"focus": 9999}, (400, 422)),
        ("empty weather city", "POST", "/weather/locate", {"city": ""}, (400, 422)),
    ]
    for name, method, path, body, expect in cases:
        if method == "GET":
            code, resp = api.get(path)
        elif method == "POST":
            code, resp = api.post(path, body)
        elif method == "PUT":
            code, resp = api.put(path, body)
        else:
            code, resp = api.delete(path)
        structured = isinstance(resp, dict) and (
            resp.get("ok") is False or "error" in resp or "detail" in resp)
        check(f"{name} -> {code}", code in expect and structured,
              f"code={code} structured={structured}")

    code, body = api.health()
    check("service still healthy after fault injection", code == 200 and body.get("ok"))

    # Text without a URL is NOT an error by design: returns 200 with empty added/skipped.
    code, body = api.post("/links/submit", {"text": "hello world no url"})
    empty_ok = (code == 200 and isinstance(body.get("data"), dict)
                and body["data"].get("added") == [] and body["data"].get("skipped") == [])
    check("submit without link -> 200 with empty added/skipped (by design)",
          empty_ok, f"code={code}")


# ---------- 5. oversize payload ----------

def test_oversize(api: Api) -> None:
    print("\n[5] oversize payload (no OOM, no crash)")
    big = "stress test content for oversize payload. " * 4000
    code, body = api.post("/knowledge/tasks/text", {"content": big}, timeout=120)
    check("oversize text -> 200 or 4xx (never 5xx)", code in (200, 400, 413, 422),
          f"code={code} len={len(big)}")
    if code == 200:
        # Knowledge tasks keep history by design (no DELETE endpoint);
        # verify the created task is readable and marked draft.
        tid = body["data"]["id"]
        code2, body2 = api.get(f"/knowledge/tasks/{tid}")
        check("oversize task retrievable (draft state)",
              code2 == 200 and body2.get("data", {}).get("status") in ("draft", "preview"),
              f"code={code2} status={body2.get('data', {}).get('status')}")


# ---------- 6. dedup idempotency ----------

def test_dedup(api: Api) -> None:
    print("\n[6] idempotency / dedup (same link twice)")
    url = "https://example.com/stability-test-dedup"
    code1, b1 = api.post("/links/submit", {"text": url})
    code2, b2 = api.post("/links/submit", {"text": url})
    if code1 == 200 and code2 == 200:
        d1, d2 = b1.get("data", {}), b2.get("data", {})
        dup = (d2.get("duplicate", 0) > 0 or d2.get("accepted", 0) == 0
               or len(d2.get("tasks", [])) == 0)
        check("duplicate link rejected", dup,
              f"first={d1.get('accepted')} second={d2.get('accepted')} dup={d2.get('duplicate')}")
        for t in (d1.get("tasks") or []):
            api.delete(f"/links/tasks/{t.get('id')}")
    else:
        check("duplicate link rejected", False, f"code1={code1} code2={code2}")


# ---------- 7. dependency degradation ----------

def test_degradation(api: Api) -> None:
    print("\n[7] dependency degradation (CLI bridge / weather unavailable -> explicit error)")
    code, body = api.get("/links/status", timeout=90)
    ok = code == 200 and isinstance(body.get("data"), dict)
    check("links/status available", ok,
          f"cli={body.get('data', {}).get('cli_ok')} ai={body.get('data', {}).get('ai_key_set')}")
    code, body = api.get("/weather/now", timeout=90)
    check("weather returns structured result (200 or explicit 502)",
          code in (200, 502) and isinstance(body, dict), f"code={code}")


# ---------- 8. database integrity ----------

def test_db_integrity() -> None:
    print("\n[8] database integrity")
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    db_path = os.path.join(root, "python-backend", "data", "pkw.db")
    if not os.path.exists(db_path):
        check("db file exists", False, db_path)
        return
    import sqlite3
    conn = sqlite3.connect(db_path)
    try:
        ic = conn.execute("PRAGMA integrity_check").fetchone()[0]
        check("PRAGMA integrity_check", ic == "ok", str(ic))
        ver = conn.execute("PRAGMA user_version").fetchone()[0]
        check("migration version == 4", ver == 4, f"user_version={ver}")
        tables = {r[0] for r in conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table'").fetchall()}
        need = {"link_tasks", "knowledge_tasks", "task_logs", "app_settings",
                "query_templates", "pomodoro_sessions"}
        missing = need - tables
        check("key tables present", not missing,
              f"missing={sorted(missing) if missing else 'none'}")
    finally:
        conn.close()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--gui", type=int, required=True)
    ap.add_argument("--longrun", type=int, default=20)
    args = ap.parse_args()
    api = Api(f"http://127.0.0.1:{args.gui}/pkw/api/v1",
              f"http://127.0.0.1:{args.gui}/pkw")

    print("=" * 66)
    print(f"Phase 9 stability test -- GUI port {args.gui}")
    print("=" * 66)

    code, _ = api.health()
    if code != 200:
        print(f"backend unreachable (code={code}), abort")
        return 1

    test_longrun(api, args.longrun)
    test_concurrent_state(api)
    test_pomodoro_ops(api)
    test_invalid_inputs(api)
    test_oversize(api)
    test_dedup(api)
    test_degradation(api)
    test_db_integrity()

    passed = sum(1 for _, ok, _ in RESULTS if ok)
    total = len(RESULTS)
    print("\n" + "=" * 66)
    print(f"RESULT: {passed}/{total} passed")
    if passed != total:
        print("\nfailed:")
        for name, ok, detail in RESULTS:
            if not ok:
                print(f"  x {name} -- {detail}")
    print("=" * 66)
    return 0 if passed == total else 1


if __name__ == "__main__":
    raise SystemExit(main())
