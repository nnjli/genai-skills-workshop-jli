"""R2 - agent tools: ADS FAQ retrieval, NWS weather, and Alaska geocoding.

Each tool returns a JSON-serializable dict and never raises to the caller; on failure it
returns an ``{"error": ...}`` dict so the model can respond gracefully. Docstrings are the
tool contracts the model reads, so they stay descriptive.
"""

from __future__ import annotations

from functools import lru_cache

import requests

from . import config
from .rag import format_context, vector_search

NWS_BASE = "https://api.weather.gov"
NWS_HEADERS = {
    "User-Agent": "(alaska-dept-of-snow-agent, jensen.li@nelnet.net)",
    "Accept": "application/geo+json",
}
GEOCODE_URL = "https://maps.googleapis.com/maps/api/geocode/json"
HTTP_TIMEOUT = 15


def _nws_get(url: str, params: dict | None = None) -> dict:
    resp = requests.get(url, headers=NWS_HEADERS, params=params, timeout=HTTP_TIMEOUT)
    resp.raise_for_status()
    return resp.json()


@lru_cache(maxsize=256)
def _geocode_alaska(location: str) -> tuple[tuple[float, float] | None, str]:
    """Resolve an Alaska place name to (lat, lon) via Google Geocoding, scoped to Alaska.

    Returns (coords, formatted_address) on success, or (None, reason) where reason is one of
    "not_configured", "not_found", "not_in_alaska", "error:<status>".
    """
    if not config.MAPS_API_KEY:
        return None, "not_configured"

    resp = requests.get(
        GEOCODE_URL,
        params={
            "address": location,
            "components": "country:US|administrative_area:AK",
            "key": config.MAPS_API_KEY,
        },
        timeout=HTTP_TIMEOUT,
    )
    resp.raise_for_status()
    data = resp.json()

    status = data.get("status")
    if status == "ZERO_RESULTS" or not data.get("results"):
        return None, "not_found"
    if status != "OK":
        return None, f"error:{status}"

    result = data["results"][0]
    in_alaska = any(
        "administrative_area_level_1" in c.get("types", []) and c.get("short_name") == "AK"
        for c in result.get("address_components", [])
    )
    if not in_alaska:
        return None, "not_in_alaska"

    loc = result["geometry"]["location"]
    return (loc["lat"], loc["lng"]), result.get("formatted_address", location)


def _trim_period(period: dict) -> dict:
    keys = ("name", "temperature", "temperatureUnit", "windSpeed", "windDirection",
            "shortForecast", "detailedForecast")
    return {k: period.get(k) for k in keys}


def get_weather_forecast(location: str, periods: int = 4) -> dict:
    """Get the National Weather Service forecast for an Alaska location.

    Args:
        location: An Alaska place name or address, e.g. "Anchorage", "Nome, AK".
        periods: Number of forecast periods to return (each ~12 hours).
    """
    if not location or not location.strip():
        return {"error": "Please provide an Alaska location."}

    try:
        coords, info = _geocode_alaska(location.strip())
    except requests.RequestException as exc:
        return {"error": f"Could not look up that location: {exc}"}

    if coords is None:
        reasons = {
            "not_configured": "Location lookup isn't configured (missing Maps API key).",
            "not_in_alaska": f"{location!r} doesn't appear to be in Alaska. I only cover Alaska.",
        }
        return {"error": reasons.get(info, f"I couldn't find the Alaska location {location!r}.")}

    lat, lon = coords
    try:
        props = _nws_get(f"{NWS_BASE}/points/{lat},{lon}").get("properties", {})
        forecast_url = props.get("forecast")
        if not forecast_url:
            return {"error": "NWS returned no forecast for this location."}
        city = props.get("relativeLocation", {}).get("properties", {}).get("city", info)
        periods_data = _nws_get(forecast_url).get("properties", {}).get("periods", [])
        return {
            "location": info,
            "city": city,
            "forecast_periods": [_trim_period(p) for p in periods_data[:periods]],
        }
    except requests.RequestException as exc:
        return {"error": f"Could not reach the National Weather Service: {exc}"}


def get_active_weather_alerts(area: str = "AK") -> dict:
    """Get active National Weather Service alerts (watches/warnings) for an area (default Alaska)."""
    try:
        data = _nws_get(f"{NWS_BASE}/alerts/active", params={"area": area})
    except requests.RequestException as exc:
        return {"error": f"Could not reach the National Weather Service: {exc}"}

    alerts = [
        {k: f["properties"].get(k) for k in ("event", "headline", "severity", "areaDesc", "expires")}
        for f in data.get("features", [])
    ]
    return {"area": area, "count": len(alerts), "alerts": alerts}


def search_ads_faqs(query: str, top_k: int = 5) -> dict:
    """Search the Alaska Department of Snow FAQ knowledge base for relevant answers.

    Use for any question about ADS services, snow removal, plowing, road conditions, or closures.
    """
    try:
        matches = vector_search(query, top_k=top_k)
    except ValueError as exc:
        return {"error": str(exc)}
    return {
        "results": [{"question": m.question, "answer": m.answer, "distance": m.distance} for m in matches],
        "context": format_context(matches),
    }
