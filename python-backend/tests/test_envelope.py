"""统一响应包络测试：404/错误码格式。"""
from __future__ import annotations


def test_unknown_v1_route_returns_envelope(client, auth_headers):
    res = client.get("/api/v1/definitely-not-a-route", headers=auth_headers)
    assert res.status_code == 404
    body = res.json()
    assert body["ok"] is False
    assert body["error"]["code"] == "PKW-1003"
    assert "message" in body["error"]


def test_error_envelope_shape(client):
    res = client.get("/api/v1/system/status")
    body = res.json()
    assert set(body.keys()) == {"ok", "error"}
    assert body["ok"] is False
    error = body["error"]
    assert set(error.keys()) >= {"code", "message"}
    assert error["code"].startswith("PKW-")
