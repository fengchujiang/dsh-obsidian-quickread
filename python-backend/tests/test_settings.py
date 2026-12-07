"""设置 API 测试：读取脱敏、保存、类型校验、未知键。"""
from __future__ import annotations


def test_get_settings_returns_spec(client, auth_headers):
    res = client.get("/api/v1/settings", headers=auth_headers)
    assert res.status_code == 200
    body = res.json()
    assert body["ok"] is True
    data = body["data"]
    assert "values" in data and "spec" in data
    assert "general.theme" in data["values"]
    assert data["spec"]["ai.api_key"]["sensitive"] is True
    assert data["spec"]["general.theme"]["options"] == ["system", "light", "dark"]


def test_sensitive_keys_are_masked_not_exposed(client, auth_headers):
    # 先写入敏感值
    res = client.put(
        "/api/v1/settings",
        headers=auth_headers,
        json={"values": {"ai.api_key": "sk-secret-value-123456"}},
    )
    assert res.status_code == 200
    assert "sk-secret-value-123456" not in res.text

    # 再读取：只给 set/unset，绝不回传值
    get = client.get("/api/v1/settings", headers=auth_headers)
    body = get.json()
    ai_key = body["data"]["values"]["ai.api_key"]
    assert ai_key == {"set": True}
    assert "sk-secret-value-123456" not in get.text


def test_non_sensitive_value_roundtrip(client, auth_headers):
    client.put("/api/v1/settings", headers=auth_headers, json={"values": {"general.theme": "dark"}})
    get = client.get("/api/v1/settings", headers=auth_headers)
    assert get.json()["data"]["values"]["general.theme"] == "dark"


def test_type_validation(client, auth_headers):
    res = client.put(
        "/api/v1/settings",
        headers=auth_headers,
        json={"values": {"ai.temperature": "not-a-number", "ai.max_tokens": 2000}},
    )
    assert res.status_code == 200
    body = res.json()
    assert body["ok"] is True
    # 非法值不入 saved，进入 errors
    assert any("ai.temperature" in e for e in body["data"]["errors"])
    assert "ai.max_tokens" in body["data"]["saved"]


def test_unknown_key_rejected(client, auth_headers):
    res = client.put("/api/v1/settings", headers=auth_headers, json={"values": {"no.such.key": 1}})
    assert res.status_code == 200
    body = res.json()
    assert body["data"]["saved"] == []
    assert any("no.such.key" in e for e in body["data"]["errors"])


def test_options_validation(client, auth_headers):
    res = client.put("/api/v1/settings", headers=auth_headers, json={"values": {"general.theme": "neon"}})
    assert res.status_code == 200
    assert any("general.theme" in e for e in res.json()["data"]["errors"])


def test_delete_setting(client, auth_headers):
    client.put("/api/v1/settings", headers=auth_headers, json={"values": {"general.language": "en"}})
    res = client.delete("/api/v1/settings/general.language", headers=auth_headers)
    assert res.status_code == 200
    assert res.json()["data"]["deleted"] == "general.language"
    get = client.get("/api/v1/settings", headers=auth_headers)
    assert get.json()["data"]["values"]["general.language"] == "zh"


def test_delete_unknown_key_404(client, auth_headers):
    res = client.delete("/api/v1/settings/no.such.key", headers=auth_headers)
    assert res.status_code == 404
    assert res.json()["error"]["code"] == "PKW-1003"
