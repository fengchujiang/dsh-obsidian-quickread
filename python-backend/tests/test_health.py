"""健康检查端点测试（验收门 ④）。"""
from __future__ import annotations


def test_health_ok(client):
    res = client.get("/api/health")
    assert res.status_code == 200
    body = res.json()
    assert body["ok"] is True
    assert body["data"]["status"] == "ok"
    assert "version" in body["data"]


def test_health_no_auth_required(client):
    """健康检查必须免鉴权（宿主轮询依赖）。"""
    res = client.get("/api/health")
    assert res.status_code == 200


def test_runtime_json_written(client):
    """启动后 runtime.json 必须存在且含 Token/port/pid。"""
    import os

    runtime = os.path.join(os.environ["PKW_DATA_DIR"], "runtime.json")
    with open(runtime, encoding="utf-8") as f:
        info = f.read()
    assert '"token"' in info
    assert '"port"' in info
    assert '"pid"' in info
