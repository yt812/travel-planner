from __future__ import annotations

import os
from typing import Any

import httpx


class ApiConfigError(RuntimeError):
    pass


def _get_env(name: str, default: str | None = None) -> str:
    value = os.getenv(name, default)
    if value is None or value == "":
        raise ApiConfigError(f"Missing environment variable: {name}")
    return value


def estimate_trip_budget(destination: str, days: int, preferences: list[str] | None = None, travelers: int = 1, budget_level: str | None = None) -> dict[str, Any]:
    preferences = preferences or []
    food_per_day = 120 if "美食" in preferences else 80
    attraction_per_day = 120 if "文化" in preferences else 150
    hotel_per_night = 450 if budget_level in {"中等", "mid", "medium"} else 280
    local_transport_per_day = 50
    buffer_per_day = 100

    total_hotel = hotel_per_night * days
    total_food = food_per_day * days * travelers
    total_attraction = attraction_per_day * days
    total_transport = local_transport_per_day * days
    total_buffer = buffer_per_day * days
    total = total_hotel + total_food + total_attraction + total_transport + total_buffer

    return {
        "destination": destination,
        "days": days,
        "travelers": travelers,
        "budget_level": budget_level,
        "estimated_breakdown": {
            "hotel": total_hotel,
            "food": total_food,
            "attractions": total_attraction,
            "local_transport": total_transport,
            "buffer": total_buffer,
        },
        "estimated_total": total,
        "note": "此为大模型结合经验规则生成的估算，用于做旅行预算建议，不代表真实报价。",
    }


# -------- 高德天气 --------
def get_weather(city: str, date_value: str | None = None):
    base_url = _get_env("AMAP_API_BASE_URL", "https://restapi.amap.com")
    api_key = _get_env("AMAP_WEATHER_API_KEY", _get_env("AMAP_API_KEY"))
    api_root = base_url.rstrip("/")

    def _lookup_city_adcode(keyword: str) -> str | None:
        url = api_root + "/v3/geocode/geo"
        params = {"address": keyword, "key": api_key}
        with httpx.Client(timeout=20.0) as client:
            response = client.get(url, params=params)
            if response.status_code >= 400:
                return None
            data = response.json()
        if isinstance(data, dict):
            geocodes = data.get("geocodes") or []
            if isinstance(geocodes, list) and geocodes:
                first = geocodes[0] or {}
                if isinstance(first, dict):
                    return first.get("adcode") or first.get("citycode")
        return None

    location = city
    if not str(city).replace("-", "").replace(",", "").isdigit():
        looked_up = _lookup_city_adcode(city)
        if looked_up:
            location = looked_up

    url = api_root + "/v3/weather/weatherInfo"
    params = {
        "city": location,
        "extensions": "all" if date_value else "base",
        "key": api_key,
    }
    with httpx.Client(timeout=20.0) as client:
        response = client.get(url, params=params)
        if response.status_code >= 400:
            return {
                "error": "weather_api_failed",
                "city": city,
                "location": location,
                "status_code": response.status_code,
                "message": response.text,
                "fallback": "建议查看当地实时天气；行程上默认按晴到多云处理。",
            }
        data = response.json()

    if isinstance(data, dict) and data.get("status") not in {"1", "0", None}:
        return {
            "error": "weather_api_failed",
            "city": city,
            "location": location,
            "status_code": data.get("status"),
            "message": data.get("info") or data.get("infocode") or "高德天气接口返回异常",
            "fallback": "建议查看当地实时天气；行程上默认按晴到多云处理。",
            "raw": data,
        }
    return data


# -------- 高德地图 --------
def geocode_city(city: str) -> dict[str, Any]:
    base_url = _get_env("AMAP_API_BASE_URL", "https://restapi.amap.com")
    api_key = _get_env("AMAP_API_KEY")
    url = base_url.rstrip("/") + "/v3/geocode/geo"
    params = {"address": city, "key": api_key}
    with httpx.Client(timeout=20.0) as client:
        response = client.get(url, params=params)
        response.raise_for_status()
        return response.json()


def search_attractions(location: str, category: str, limit: int = 10):
    base_url = _get_env("AMAP_API_BASE_URL", "https://restapi.amap.com")
    api_key = _get_env("AMAP_API_KEY")
    url = base_url.rstrip("/") + "/v3/place/text"
    params = {
        "keywords": f"{location} {category}",
        "city": location,
        "offset": limit,
        "key": api_key,
    }
    with httpx.Client(timeout=20.0) as client:
        response = client.get(url, params=params)
        response.raise_for_status()
        return response.json()


def search_food(location: str, category: str = "local", limit: int = 10):
    base_url = _get_env("AMAP_API_BASE_URL", "https://restapi.amap.com")
    api_key = _get_env("AMAP_API_KEY")
    url = base_url.rstrip("/") + "/v3/place/text"
    params = {
        "keywords": f"{location} 餐厅 {category}",
        "city": location,
        "offset": limit,
        "key": api_key,
    }
    with httpx.Client(timeout=20.0) as client:
        response = client.get(url, params=params)
        response.raise_for_status()
        return response.json()


def get_route(start: str, end: str, mode: str = "transit"):
    base_url = _get_env("AMAP_API_BASE_URL", "https://restapi.amap.com")
    api_key = _get_env("AMAP_API_KEY")
    path = "/v3/direction/transit/integrated" if mode == "transit" else "/v3/direction/driving"
    params = {"origin": start, "destination": end, "key": api_key}
    with httpx.Client(timeout=20.0) as client:
        response = client.get(base_url.rstrip("/") + path, params=params)
        response.raise_for_status()
        return response.json()
