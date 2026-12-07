"""天气服务单测：weathercode 映射 / 单位换算 / 缓存 TTL / 降级 / 地理编码解析。"""
from __future__ import annotations

import pytest

from app.services.weather import service as wsvc


# ---------- weathercode 映射 ----------

def test_describe_known_codes():
    assert wsvc.describe_code(0) == ("晴", "clear")
    assert wsvc.describe_code(3) == ("阴", "overcast")
    assert wsvc.describe_code(61) == ("小雨", "rain")
    assert wsvc.describe_code(75) == ("大雪", "snow")
    assert wsvc.describe_code(95) == ("雷阵雨", "thunder")


def test_describe_unknown_and_invalid():
    # 未知码归入「多云」，避免前端空白
    assert wsvc.describe_code(1234) == ("多云", "partly-cloudy")
    assert wsvc.describe_code(None) == ("未知", "partly-cloudy")
    assert wsvc.describe_code("abc") == ("未知", "partly-cloudy")


# ---------- 单位换算 ----------

def test_convert_temp():
    assert wsvc.convert_temp(0) == 0.0
    assert wsvc.convert_temp(100) == 100.0
    assert wsvc.convert_temp(0, "f") == 32.0
    assert wsvc.convert_temp(100, "f") == 212.0
    assert wsvc.convert_temp(25.55) == 25.6      # 一位小数
    assert wsvc.convert_temp(None) is None
    assert wsvc.convert_temp("bad") is None


def test_unit_symbol():
    assert wsvc.unit_symbol("c") == "℃"
    assert wsvc.unit_symbol("F") == "℉"
    assert wsvc.unit_symbol("") == "℃"


# ---------- 缓存与降级 ----------

_FAKE = {
    "city": "北京", "region": "北京市 中国", "latitude": 39.9, "longitude": 116.4,
    "unit": "c", "unit_symbol": "℃",
    "now": {"temp": 12.0, "feels_like": 10.0, "humidity": 40, "wind": 3.0,
            "is_day": 1, "code": 0, "desc": "晴", "icon": "clear",
            "observed_at": "2026-11-14T10:00"},
    "forecast": [{"date": "2026-11-14", "weekday": "周五", "code": 0, "desc": "晴",
                  "icon": "clear", "temp_max": 15, "temp_min": 5, "pop": 0}],
    "fetched_at": "2026-11-14T10:05:00",
}


@pytest.fixture()
def svc(monkeypatch):
    s = wsvc.WeatherService()
    calls = {"n": 0}

    def fake_remote(city, unit, days):
        calls["n"] += 1
        return dict(_FAKE)

    monkeypatch.setattr(s, "_fetch_remote", fake_remote)
    s._calls = calls  # 暴露调用计数
    return s


def test_cache_hit_within_ttl(svc):
    a = svc.fetch("北京", cache_minutes=30)
    assert a["cached"] is False
    b = svc.fetch("北京", cache_minutes=30)
    assert b["cached"] is True
    assert svc._calls["n"] == 1  # 未重复请求远端


def test_cache_expiry_triggers_refetch(svc, monkeypatch):
    svc.fetch("北京", cache_minutes=30)
    # 把缓存时间戳推早 31 分钟
    svc._cache_at -= 31 * 60
    r = svc.fetch("北京", cache_minutes=30)
    assert r["cached"] is False
    assert svc._calls["n"] == 2


def test_force_bypasses_cache(svc):
    svc.fetch("北京")
    r = svc.fetch("北京", force=True)
    assert r["cached"] is False
    assert svc._calls["n"] == 2


def test_failure_serves_stale_cache(svc, monkeypatch):
    svc.fetch("北京")
    def boom(city, unit, days):
        raise wsvc.WeatherError("网络不可达")
    monkeypatch.setattr(svc, "_fetch_remote", boom)
    r = svc.fetch("北京", force=True)
    assert r["stale"] is True
    assert r["cached"] is True
    assert "网络不可达" in r["error"]


def test_failure_without_cache_raises(svc, monkeypatch):
    def boom(city, unit, days):
        raise wsvc.WeatherError("网络不可达")
    monkeypatch.setattr(svc, "_fetch_remote", boom)
    with pytest.raises(wsvc.WeatherError):
        svc.fetch("北京")


def test_city_change_invalidates_cache(svc):
    svc.fetch("北京")
    svc.fetch("上海")
    assert svc._calls["n"] == 2  # 不同城市不同缓存键


# ---------- 地理编码解析 ----------

def test_geocode_parses_response(svc, monkeypatch):
    def fake_http(url, timeout=10.0):
        assert "geocoding-api" in url
        return {"results": [{"name": "上海", "latitude": 31.2, "longitude": 121.5,
                             "country": "中国", "admin1": "上海市", "timezone": "Asia/Shanghai"}]}

    monkeypatch.setattr(wsvc, "_http_json", fake_http)
    geo = svc.geocode("上海")
    assert geo["name"] == "上海"
    assert geo["latitude"] == 31.2
    assert geo["admin1"] == "上海市"
    # 命中缓存，不再请求
    assert svc.geocode("上海") is not None


def test_geocode_no_results(svc, monkeypatch):
    monkeypatch.setattr(wsvc, "_http_json", lambda url, timeout=10.0: {"results": []})
    with pytest.raises(wsvc.WeatherError) as ei:
        svc.geocode("不存在的城市XYZ")
    assert "找不到城市" in str(ei.value)


def test_geocode_network_error(svc, monkeypatch):
    def boom(url, timeout=10.0):
        raise OSError("connection refused")
    monkeypatch.setattr(wsvc, "_http_json", boom)
    with pytest.raises(wsvc.WeatherError) as ei:
        svc.geocode("北京")
    assert "地理编码失败" in str(ei.value)


# ---------- API 层 ----------

def test_weather_now_endpoint(client, auth_headers, monkeypatch):
    def fake_http(url, timeout=10.0):
        if "geocoding-api" in url:
            return {"results": [{"name": "北京", "latitude": 39.9, "longitude": 116.4,
                                 "country": "中国", "admin1": "北京市"}]}
        return {
            "current": {"time": "2026-11-14T10:00", "temperature_2m": 12.0,
                        "relative_humidity_2m": 40, "apparent_temperature": 10.0,
                        "weather_code": 0, "wind_speed_10m": 3.0, "is_day": 1},
            "daily": {"time": ["2026-11-14", "2026-11-15"],
                      "weather_code": [0, 61],
                      "temperature_2m_max": [15, 13],
                      "temperature_2m_min": [5, 4],
                      "precipitation_probability_max": [0, 60]},
        }

    monkeypatch.setattr(wsvc, "_http_json", fake_http)
    wsvc.service().clear()
    res = client.get("/api/v1/weather/now", headers=auth_headers)
    assert res.status_code == 200
    d = res.json()["data"]
    assert d["city"] == "北京"
    assert d["now"]["desc"] == "晴"
    assert d["unit_symbol"] == "℃"
    assert len(d["forecast"]) == 2
    assert d["forecast"][1]["desc"] == "小雨"


def test_weather_forecast_endpoint(client, auth_headers, monkeypatch):
    def fake_http(url, timeout=10.0):
        if "geocoding-api" in url:
            return {"results": [{"name": "北京", "latitude": 39.9, "longitude": 116.4}]}
        return {
            "current": {"temperature_2m": 12.0, "weather_code": 3},
            "daily": {"time": ["2026-11-14"], "weather_code": [3],
                      "temperature_2m_max": [15], "temperature_2m_min": [5],
                      "precipitation_probability_max": [10]},
        }

    monkeypatch.setattr(wsvc, "_http_json", fake_http)
    wsvc.service().clear()
    res = client.get("/api/v1/weather/forecast?days=3", headers=auth_headers)
    assert res.status_code == 200
    d = res.json()["data"]
    assert "forecast" in d and d["unit_symbol"] == "℃"
    assert d["forecast"][0]["weekday"].startswith("周")


def test_weather_locate_endpoint(client, auth_headers, monkeypatch):
    monkeypatch.setattr(wsvc, "_http_json", lambda url, timeout=10.0: {
        "results": [{"name": "广州", "latitude": 23.1, "longitude": 113.3,
                     "country": "中国", "admin1": "广东省"}]})
    wsvc.service().clear()
    res = client.post("/api/v1/weather/locate", headers=auth_headers, json={"city": "广州"})
    assert res.status_code == 200
    assert res.json()["data"]["name"] == "广州"


# ---------- 多源降级与稳定性（0.19.0）----------

def _wttr_payload():
    """构造一份最小可用的 wttr.in j1 响应。"""
    return {
        "current_condition": [{
            "temp_C": "27", "temp_F": "81", "FeelsLikeC": "29", "FeelsLikeF": "84",
            "humidity": "52", "windspeedKmph": "11", "windspeedMiles": "7",
            "weatherCode": "116", "localObsDateTime": "2026-11-15 03:00 PM",
        }],
        "nearest_area": [{
            "areaName": [{"value": "Shekpai"}],
            "region": [{"value": "Guangdong"}],
        }],
        "weather": [
            {"date": "2026-11-15", "maxtempC": "27", "mintempC": "19",
             "maxtempF": "81", "mintempF": "66",
             "hourly": [{"time": "1200", "weatherCode": "116"}]},
            {"date": "2026-11-16", "maxtempC": "27", "mintempC": "20",
             "maxtempF": "81", "mintempF": "68",
             "hourly": [{"time": "1200", "weatherCode": "119"}]},
            {"date": "2026-11-17", "maxtempC": "28", "mintempC": "22",
             "maxtempF": "82", "mintempF": "72",
             "hourly": [{"time": "1200", "weatherCode": "296"}]},
        ],
    }


def test_fetch_falls_back_to_wttr_when_primary_fails(monkeypatch):
    """主源失败时必须自动降级到 wttr.in，而不是直接抛错。"""
    s = wsvc.WeatherService()

    def boom(*a, **k):
        raise wsvc.WeatherError("模拟主源故障")

    monkeypatch.setattr(s, "_fetch_openmeteo", boom)
    monkeypatch.setattr(wsvc, "_http_json", lambda *a, **k: _wttr_payload())

    d = s.fetch("广州", days=6, force=True)
    assert d["source"] == "wttr.in"
    assert "模拟主源故障" in d["fallback_from"]
    assert d["stale"] is False


def test_wttr_fallback_keeps_user_city_name(monkeypatch):
    """wttr.in 的 areaName 常是拼音（Shekpai），必须保留用户输入的中文城市名。"""
    s = wsvc.WeatherService()
    monkeypatch.setattr(wsvc, "_http_json", lambda *a, **k: _wttr_payload())
    d = s._fetch_wttr("广州", "c", 6)
    assert d["city"] == "广州"


def test_wttr_fallback_pads_to_requested_days(monkeypatch):
    """wttr.in 免费版仅 3 天；请求 6 天时必须补齐并标注 days_padded。"""
    s = wsvc.WeatherService()
    monkeypatch.setattr(wsvc, "_http_json", lambda *a, **k: _wttr_payload())
    d = s._fetch_wttr("广州", "c", 6)
    assert len(d["forecast"]) == 6
    assert d["days_padded"] == 3
    assert d["forecast"][3].get("padded") is True
    assert d["forecast"][3]["temp_max"] is None   # 补齐项不伪造温度


def test_wttr_maps_wwo_codes_to_wmo(monkeypatch):
    """wttr 的 WWO 码必须转成 WMO 后复用同一套中文描述表。"""
    s = wsvc.WeatherService()
    monkeypatch.setattr(wsvc, "_http_json", lambda *a, **k: _wttr_payload())
    d = s._fetch_wttr("广州", "c", 3)
    # 116 → 2（局部多云）；119 → 3（阴）；296 → 61（小雨）
    assert d["now"]["desc"] == "局部多云"
    assert d["forecast"][1]["desc"] == "阴"
    assert d["forecast"][2]["desc"] == "小雨"


def test_wttr_respects_fahrenheit(monkeypatch):
    s = wsvc.WeatherService()
    monkeypatch.setattr(wsvc, "_http_json", lambda *a, **k: _wttr_payload())
    d = s._fetch_wttr("广州", "f", 3)
    assert d["unit"] == "f"
    assert d["unit_symbol"] == "℉"
    assert d["now"]["temp"] == 81.0


def test_both_sources_fail_raises_with_both_errors(monkeypatch):
    """两个源都挂时必须抛 WeatherError，且错误信息包含两个源。"""
    s = wsvc.WeatherService()

    def boom_primary(*a, **k):
        raise wsvc.WeatherError("主源挂了")

    def boom_http(*a, **k):
        raise RuntimeError("备源也挂了")

    monkeypatch.setattr(s, "_fetch_openmeteo", boom_primary)
    monkeypatch.setattr(wsvc, "_http_json", boom_http)

    with pytest.raises(wsvc.WeatherError) as ei:
        s.fetch("广州", days=6, force=True)
    msg = str(ei.value)
    assert "Open-Meteo" in msg and "wttr.in" in msg


def test_http_json_retries_and_eventually_succeeds(monkeypatch):
    """_http_json 必须对瞬时失败重试，第 2 次成功即返回。"""
    state = {"n": 0}

    class _Resp:
        def raise_for_status(self): pass
        def json(self): return {"ok": True}

    class _Sess:
        def get(self, url, timeout=None):
            state["n"] += 1
            if state["n"] < 2:
                raise ConnectionError("TLS 瞬时重置")
            return _Resp()

    monkeypatch.setattr(wsvc, "_session", lambda: _Sess())
    monkeypatch.setattr(wsvc.time, "sleep", lambda *_a: None)

    out = wsvc._http_json("https://example.invalid/x")
    assert out == {"ok": True}
    assert state["n"] == 2


def test_http_json_falls_back_to_urllib_when_requests_missing(monkeypatch):
    """requests 不可用时必须回退 urllib（保持零硬依赖）。"""
    monkeypatch.setattr(wsvc, "_session", lambda: None)

    class _Raw:
        def read(self):
            return b'{"fallback": true}'
        def __enter__(self): return self
        def __exit__(self, *a): return False

    monkeypatch.setattr(wsvc.urllib.request, "urlopen", lambda *a, **k: _Raw())
    assert wsvc._http_json("https://example.invalid/x") == {"fallback": True}