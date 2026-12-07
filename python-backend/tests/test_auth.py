"""鉴权测试：/api/v1/* 无 Token / 错 Token / 正确 Token。"""
from __future__ import annotations


def test_v1_requires_token(client):
    res = client.get("/api/v1/system/status")
    assert res.status_code == 401
    body = res.json()
    assert body["ok"] is False
    assert body["error"]["code"] == "PKW-1001"


def test_v1_rejects_bad_token(client):
    res = client.get("/api/v1/system/status", headers={"Authorization": "Bearer wrong-token-value"})
    assert res.status_code == 401
    assert res.json()["error"]["code"] == "PKW-1001"


def test_v1_accepts_valid_token(client, auth_headers):
    res = client.get("/api/v1/system/status", headers=auth_headers)
    assert res.status_code == 200
    body = res.json()
    assert body["ok"] is True
    data = body["data"]
    assert data["db"]["tables_missing"] == []
    assert len(data["db"]["tables_present"]) >= 10
