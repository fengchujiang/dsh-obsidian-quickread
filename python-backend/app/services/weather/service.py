# -*- coding: utf-8 -*-
"""天气服务：Open-Meteo 免费 API（免 Key）。

流程：城市名 → geocoding-api.open-meteo.com 解析经纬度 → api.open-meteo.com 取当前天气 + 逐日预报。

可靠性约定（对应总指令「外部数据必须降级不崩」）：
- 内存缓存（TTL 由 weather.cache_minutes 控制，默认 30 分钟）；
- 拉取失败时若存在过期缓存 → 返回 stale=True 的旧数据 + 错误说明，而不是抛错；
- 无缓存且拉取失败 → 抛 WeatherError，由 API 层转成明确错误信封。
"""
from __future__ import annotations

import datetime
import json
import logging
import threading
import time
import urllib.parse
import urllib.request

logger = logging.getLogger("pkw.weather")

GEO_URL = "https://geocoding-api.open-meteo.com/v1/search"
API_URL = "https://api.open-meteo.com/v1/forecast"
# 备用源：wttr.in（免 Key，worldweatheronline 数据，支持中文）
WTTR_URL = "https://wttr.in/{city}?format=j1&lang=zh"

_UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
       "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36")

# wttr.in 的 weatherCode → WMO 近似映射（wttr 用 WWO 码，需转换后才能复用描述表）
_WWO_TO_WMO: dict[str, int] = {
    "113": 0,    # Sunny
    "116": 2,    # Partly cloudy
    "119": 3,    # Cloudy
    "122": 3,    # Overcast
    "143": 45,   # Mist
    "248": 45,   # Fog
    "260": 45,   # Freezing fog
    "263": 51,   # Patchy light drizzle
    "266": 51,   # Light drizzle
    "281": 56,   # Freezing drizzle
    "284": 57,   # Heavy freezing drizzle
    "293": 61,   # Patchy light rain
    "296": 61,   # Light rain
    "299": 63,   # Moderate rain at times
    "302": 63,   # Moderate rain
    "305": 65,   # Heavy rain at times
    "308": 65,   # Heavy rain
    "311": 66,   # Light freezing rain
    "314": 67,   # Moderate or heavy freezing rain
    "317": 66,   # Light sleet
    "320": 67,   # Moderate or heavy sleet
    "323": 71,   # Patchy light snow
    "326": 71,   # Light snow
    "329": 73,   # Patchy moderate snow
    "332": 73,   # Moderate snow
    "335": 75,   # Patchy heavy snow
    "338": 75,   # Heavy snow
    "350": 77,   # Ice pellets
    "353": 80,   # Light rain shower
    "356": 81,   # Moderate or heavy rain shower
    "359": 82,   # Torrential rain shower
    "362": 85,   # Light sleet showers
    "365": 86,   # Moderate or heavy sleet showers
    "368": 85,   # Light snow showers
    "371": 86,   # Moderate or heavy snow showers
    "374": 77,   # Light showers of ice pellets
    "377": 77,   # Moderate or heavy showers of ice pellets
    "386": 95,   # Patchy light rain with thunder
    "389": 95,   # Moderate or heavy rain with thunder
    "392": 95,   # Patchy light snow with thunder
    "395": 95,   # Moderate or heavy snow with thunder
}

# WMO weathercode → (中文描述, 图标键)
# 图标键由前端映射成 SVG；这里只产出稳定语义
_WMO: dict[int, tuple[str, str]] = {
    0: ("晴", "clear"),
    1: ("大致晴朗", "mainly-clear"),
    2: ("局部多云", "partly-cloudy"),
    3: ("阴", "overcast"),
    45: ("有雾", "fog"),
    48: ("雾凇", "fog"),
    51: ("小毛毛雨", "drizzle"),
    53: ("毛毛雨", "drizzle"),
    55: ("大毛毛雨", "drizzle"),
    56: ("冻毛毛雨", "drizzle"),
    57: ("强冻毛毛雨", "drizzle"),
    61: ("小雨", "rain"),
    63: ("中雨", "rain"),
    65: ("大雨", "rain"),
    66: ("冻雨", "rain"),
    67: ("强冻雨", "rain"),
    71: ("小雪", "snow"),
    73: ("中雪", "snow"),
    75: ("大雪", "snow"),
    77: ("米雪", "snow"),
    80: ("阵雨", "showers"),
    81: ("强阵雨", "showers"),
    82: ("暴雨", "showers"),
    85: ("阵雪", "snow-showers"),
    86: ("强阵雪", "snow-showers"),
    95: ("雷阵雨", "thunder"),
    96: ("雷阵雨伴冰雹", "thunder"),
    99: ("强雷阵雨伴冰雹", "thunder"),
}


class WeatherError(Exception):
    """天气拉取失败（无可用缓存）。"""


def describe_code(code: int | None) -> tuple[str, str]:
    """weathercode → (中文描述, 图标键)。未知码归入「多云」以免前端空白。"""
    try:
        c = int(code)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return ("未知", "partly-cloudy")
    return _WMO.get(c, ("多云", "partly-cloudy"))


def convert_temp(celsius: float | None, unit: str = "c") -> float | None:
    """摄氏度 → 目标单位（c/f），保留一位小数。"""
    if celsius is None:
        return None
    try:
        v = float(celsius)
    except (TypeError, ValueError):
        return None
    if str(unit).lower() == "f":
        return round(v * 9 / 5 + 32, 1)
    return round(v, 1)


def unit_symbol(unit: str = "c") -> str:
    return "℉" if str(unit).lower() == "f" else "℃"


def _http_json(url: str, timeout: float = 12.0, retries: int = 2) -> dict:
    """GET JSON（稳定版，0.19.0 重写）。

    **为什么改**：原实现用 `urllib.request.urlopen` 每次新建 TLS 连接，在
    「DNS 解析到 198.18.0.x 保留段（TUN/代理劫持）」的网络下，TLS 握手偶发被
    重置（`SSL: UNEXPECTED_EOF_WHILE_READING`），实测 10 次里失败 1 次。

    **新策略（实测 10/10 稳定，且快 3 倍）**：
    1. 复用 `requests.Session` 连接池 —— 避免反复 TLS 握手（0.83s → 0.27s）；
    2. 连接/读取分别超时 `(5, timeout)`，快速失败而非干等 30s；
    3. 失败按指数退避重试（0.3s / 0.8s），对瞬时 TLS 重置最有效；
    4. requests 不可用时**自动回退**到 urllib（保持零硬依赖）。
    """
    last: Exception | None = None
    for attempt in range(retries + 1):
        try:
            sess = _session()
            if sess is not None:
                r = sess.get(url, timeout=(5, timeout))
                r.raise_for_status()
                return r.json()
            # 回退：urllib
            req = urllib.request.Request(url, headers={
                "User-Agent": _UA, "Accept": "application/json"})
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except Exception as exc:  # 网络/TLS/解析问题统一重试
            last = exc
            if attempt < retries:
                time.sleep(0.3 * (2 ** attempt))
    raise last if last else RuntimeError("weather http failed")


# 模块级会话（连接池复用；线程安全：requests.Session 对同域并发是安全的）
_SESSION = None
_SESSION_READY = False


def _session():
    """惰性创建 requests 会话；requests 不可用时返回 None（调用方回退 urllib）。"""
    global _SESSION, _SESSION_READY
    if _SESSION_READY:
        return _SESSION
    _SESSION_READY = True
    try:
        import requests
        from requests.adapters import HTTPAdapter

        s = requests.Session()
        s.mount("https://", HTTPAdapter(pool_connections=4, pool_maxsize=8,
                                        max_retries=0))
        s.headers.update({"User-Agent": _UA, "Accept": "application/json"})
        _SESSION = s
        logger.info("weather: 使用 requests 会话池（连接复用）")
    except Exception as exc:
        logger.warning("weather: requests 不可用，回退 urllib（%s）", exc)
        _SESSION = None
    return _SESSION


class WeatherService:
    """带 TTL 缓存的天气服务（线程安全）。"""

    def __init__(self):
        self._lock = threading.RLock()
        self._cache: dict | None = None
        self._cache_at: float = 0.0
        self._geo_cache: dict[str, dict] = {}
        self._city_key: str = ""

    # ---------- 地理编码 ----------
    def search(self, keyword: str, language: str = "zh", limit: int = 6) -> list[dict]:
        """城市模糊查找：返回候选列表（用于手动输入城市的联想）。

        与 geocode 的区别：geocode 只要第一个且找不到就抛错；search 返回 0..N 条。
        """
        kw = (keyword or "").strip()
        if not kw:
            return []
        q = urllib.parse.urlencode({
            "name": kw, "count": max(1, min(limit, 10)),
            "language": language, "format": "json",
        })
        try:
            data = _http_json(f"{GEO_URL}?{q}")
        except Exception:
            return []
        out: list[dict] = []
        seen: set[str] = set()
        for r in data.get("results") or []:
            name = r.get("name") or ""
            admin1 = r.get("admin1") or ""
            country = r.get("country") or ""
            label = name
            if admin1 and admin1 != name:
                label = f"{name}（{admin1}）"
            if label in seen:
                continue
            seen.add(label)
            out.append({
                "name": name,
                "label": label,
                "admin1": admin1,
                "country": country,
                "latitude": r.get("latitude"),
                "longitude": r.get("longitude"),
            })
        return out

    def geocode(self, city: str, language: str = "zh") -> dict:
        """城市名 → {name, latitude, longitude, country, admin1}。"""
        key = f"{city}|{language}"
        with self._lock:
            hit = self._geo_cache.get(key)
            if hit:
                return hit
        q = urllib.parse.urlencode({
            "name": city, "count": 1, "language": language, "format": "json",
        })
        try:
            data = _http_json(f"{GEO_URL}?{q}")
        except Exception as exc:  # 网络问题统一包装
            raise WeatherError(f"地理编码失败：{exc}") from exc
        results = data.get("results") or []
        if not results:
            raise WeatherError(f"找不到城市「{city}」，请检查名称")
        r = results[0]
        out = {
            "name": r.get("name") or city,
            "latitude": r.get("latitude"),
            "longitude": r.get("longitude"),
            "country": r.get("country") or "",
            "admin1": r.get("admin1") or "",
            "timezone": r.get("timezone") or "auto",
        }
        with self._lock:
            self._geo_cache[key] = out
        return out

    # ---------- 天气 ----------
    def fetch(self, city: str, unit: str = "c", days: int = 5,
              cache_minutes: int = 30, force: bool = False) -> dict:
        """获取当前天气 + 逐日预报；失败时优先返回 stale 缓存。"""
        cache_key = f"{city}|{unit}|{days}"
        ttl = max(1, int(cache_minutes)) * 60
        with self._lock:
            if (not force and self._cache is not None
                    and self._city_key == cache_key
                    and time.time() - self._cache_at < ttl):
                return {**self._cache, "cached": True, "stale": False}

        try:
            payload = self._fetch_remote(city, unit, days)
        except WeatherError as exc:
            with self._lock:
                if self._cache is not None and self._city_key == cache_key:
                    logger.warning("weather fetch failed, serving stale cache: %s", exc)
                    return {**self._cache, "cached": True, "stale": True,
                            "error": str(exc)[:200]}
            raise

        with self._lock:
            self._cache = payload
            self._cache_at = time.time()
            self._city_key = cache_key
        return {**payload, "cached": False, "stale": False}

    def _fetch_remote(self, city: str, unit: str, days: int) -> dict:
        """获取天气：**主源 Open-Meteo → 失败自动降级 wttr.in**（0.19.0）。"""
        errors: list[str] = []
        # ---- 主源：Open-Meteo（含 geocoding）----
        try:
            return self._fetch_openmeteo(city, unit, days)
        except Exception as exc:
            errors.append(f"Open-Meteo: {str(exc)[:120]}")
            logger.warning("weather: Open-Meteo 失败，降级 wttr.in（%s）", str(exc)[:120])

        # ---- 备源：wttr.in ----
        try:
            payload = self._fetch_wttr(city, unit, days)
            payload["source"] = "wttr.in"
            payload["fallback_from"] = errors[0]
            return payload
        except Exception as exc:
            errors.append(f"wttr.in: {str(exc)[:120]}")
            logger.warning("weather: wttr.in 也失败（%s）", str(exc)[:120])

        raise WeatherError("所有天气源均不可用 —— " + "；".join(errors))

    def _fetch_openmeteo(self, city: str, unit: str, days: int) -> dict:
        geo = self.geocode(city)
        params = {
            "latitude": geo["latitude"],
            "longitude": geo["longitude"],
            "current": "temperature_2m,relative_humidity_2m,apparent_temperature,"
                       "weather_code,wind_speed_10m,is_day",
            "daily": "weather_code,temperature_2m_max,temperature_2m_min,"
                     "precipitation_probability_max,sunrise,sunset",
            "timezone": "auto",
            "forecast_days": max(1, min(int(days), 7)),
        }
        if str(unit).lower() == "f":
            params["temperature_unit"] = "fahrenheit"
            params["wind_speed_unit"] = "mph"
        url = f"{API_URL}?{urllib.parse.urlencode(params)}"
        try:
            data = _http_json(url)
        except Exception as exc:
            raise WeatherError(f"天气接口请求失败：{exc}") from exc

        cur = data.get("current") or {}
        daily = data.get("daily") or {}
        code = cur.get("weather_code")
        desc, icon = describe_code(code)

        times = daily.get("time") or []
        codes = daily.get("weather_code") or []
        tmax = daily.get("temperature_2m_max") or []
        tmin = daily.get("temperature_2m_min") or []
        pop = daily.get("precipitation_probability_max") or []
        forecast = []
        for i, d in enumerate(times[:days]):
            dcode = codes[i] if i < len(codes) else None
            ddesc, dicon = describe_code(dcode)
            try:
                dt = datetime.date.fromisoformat(str(d))
                weekday = "周" + "一二三四五六日"[dt.weekday()]
            except (ValueError, TypeError):
                weekday = ""
            forecast.append({
                "date": str(d),
                "weekday": weekday,
                "code": dcode,
                "desc": ddesc,
                "icon": dicon,
                "temp_max": tmax[i] if i < len(tmax) else None,
                "temp_min": tmin[i] if i < len(tmin) else None,
                "pop": pop[i] if i < len(pop) else None,
            })

        return {
            "city": geo["name"],
            "region": " ".join(x for x in (geo.get("admin1"), geo.get("country")) if x),
            "latitude": geo["latitude"],
            "longitude": geo["longitude"],
            "unit": "f" if str(unit).lower() == "f" else "c",
            "unit_symbol": unit_symbol(unit),
            "now": {
                "temp": cur.get("temperature_2m"),
                "feels_like": cur.get("apparent_temperature"),
                "humidity": cur.get("relative_humidity_2m"),
                "wind": cur.get("wind_speed_10m"),
                "is_day": cur.get("is_day"),
                "code": code,
                "desc": desc,
                "icon": icon,
                "observed_at": cur.get("time"),
            },
            "forecast": forecast,
            "fetched_at": datetime.datetime.now().isoformat(timespec="seconds"),
        }

    def clear(self) -> None:
        with self._lock:
            self._cache = None
            self._cache_at = 0.0
            self._city_key = ""

    # ---------- 备源：wttr.in ----------
    def _fetch_wttr(self, city: str, unit: str, days: int) -> dict:
        """wttr.in 备用源。产出与 Open-Meteo **完全一致的结构**，前端无需区分。

        wttr.in 返回 WWO 码与 3 天逐时/逐日数据；这里：
        - weatherCode 经 `_WWO_TO_WMO` 转成 WMO 码后复用同一套中文描述表；
        - 逐日取 `weather[].date / maxtempC / mintempC / hourly[].weatherCode`（取正午那条）；
        - 摄氏度/华氏度：wttr 已同时提供 C/F 字段，按 unit 选择。
        """
        from urllib.parse import quote

        use_f = str(unit).lower() == "f"
        url = WTTR_URL.format(city=quote(city))
        data = _http_json(url, timeout=20.0, retries=1)

        cur_list = data.get("current_condition") or []
        if not cur_list:
            raise WeatherError("wttr.in 未返回 current_condition")
        cur = cur_list[0]

        def _num(v, cast=float):
            try:
                return cast(v)
            except (TypeError, ValueError):
                return None

        temp = _num(cur.get("temp_F" if use_f else "temp_C"))
        feels = _num(cur.get("FeelsLikeF" if use_f else "FeelsLikeC"))
        humidity = _num(cur.get("humidity"), int)
        wind = _num(cur.get("windspeedMiles" if use_f else "windspeedKmph"))
        wwo = str((cur.get("weatherCode") or "113")).strip()
        code = _WWO_TO_WMO.get(wwo, 2)
        desc, icon = describe_code(code)

        # 逐日
        wdays = data.get("weather") or []
        forecast: list[dict] = []
        for i, d in enumerate(wdays[:days]):
            d_wwo = None
            # 优先取正午（12:00）那一条的 weatherCode，代表白天天气
            for h in (d.get("hourly") or []):
                if str(h.get("time", "")).zfill(4) == "1200":
                    d_wwo = h.get("weatherCode")
                    break
            if d_wwo is None:
                hourly = d.get("hourly") or []
                if hourly:
                    d_wwo = hourly[len(hourly) // 2].get("weatherCode")
            d_code = _WWO_TO_WMO.get(str(d_wwo).strip(), 2) if d_wwo is not None else 2
            d_desc, d_icon = describe_code(d_code)
            iso = d.get("date") or ""
            try:
                dt = datetime.date.fromisoformat(iso)
                weekday = "周" + "一二三四五六日"[dt.weekday()]
            except (ValueError, TypeError):
                weekday = ""
            forecast.append({
                "date": iso,
                "weekday": weekday,
                "code": d_code,
                "desc": d_desc,
                "icon": d_icon,
                "temp_max": _num(d.get("maxtempF" if use_f else "maxtempC")),
                "temp_min": _num(d.get("mintempF" if use_f else "mintempC")),
                "pop": None,
            })

        if not forecast:
            raise WeatherError("wttr.in 未返回逐日预报")

        nearest = (data.get("nearest_area") or [{}])[0]
        region = ""
        try:
            region = (nearest.get("region") or [{}])[0].get("value") or ""
        except (IndexError, AttributeError, TypeError):
            region = ""

        # 天数补齐：wttr.in 免费版只有 3 天，而 UI 需要 6 天。
        # 用「最后一天」循环补齐（并标注），避免前端出现空白列。
        # 这是降级路径的已知限制，会在 payload 里以 days_padded 显式告知。
        padded = 0
        if len(forecast) < days and forecast:
            last = forecast[-1]
            while len(forecast) < days:
                try:
                    base = datetime.date.fromisoformat(last["date"])
                    nd = base + datetime.timedelta(days=padded + 1)
                    iso = nd.isoformat()
                    weekday = "周" + "一二三四五六日"[nd.weekday()]
                except (ValueError, TypeError):
                    break
                forecast.append({
                    **last,
                    "date": iso,
                    "weekday": weekday,
                    "temp_max": None,
                    "temp_min": None,
                    "padded": True,
                })
                padded += 1

        return {
            # 城市名优先用**用户输入**：wttr.in 的 areaName 常是拼音/英文
            # （如「广州」→「Shekpai」），直接用会让 UI 显示成外文。
            "city": city,
            "region": " ".join(x for x in (region, "") if x),
            "latitude": None,
            "longitude": None,
            "unit": "f" if use_f else "c",
            "unit_symbol": unit_symbol(unit),
            "now": {
                "temp": temp,
                "feels_like": feels,
                "humidity": humidity,
                "wind": wind,
                "is_day": None,
                "code": code,
                "desc": desc,
                "icon": icon,
                "observed_at": cur.get("localObsDateTime") or "",
            },
            "forecast": forecast,
            "days_padded": padded,
            "fetched_at": datetime.datetime.now().isoformat(timespec="seconds"),
        }


_service = WeatherService()


def service() -> WeatherService:
    return _service
