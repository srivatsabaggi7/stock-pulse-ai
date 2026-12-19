"""Open-Meteo live & hourly forecast weather client for Bengaluru dark stores."""

from __future__ import annotations

import logging
from datetime import UTC, datetime, timedelta

import httpx
from typing_extensions import TypedDict

from backend.app.core.config import get_settings

logger = logging.getLogger(__name__)


class HourlyWeatherPoint(TypedDict):
    timestamp: str
    temp_c: float
    rain_mm: float


class BengaluruWeatherSnapshot(TypedDict):
    source: str
    latitude: float
    longitude: float
    current_temp_c: float
    current_rain_mm: float
    hourly: list[HourlyWeatherPoint]


def _synthetic_bengaluru_weather(
    latitude: float, longitude: float, hours: int
) -> BengaluruWeatherSnapshot:
    """Deterministic Bengaluru evening monsoon fallback when offline or sandboxed."""
    now = datetime.now(UTC).replace(minute=0, second=0, microsecond=0)
    hourly: list[HourlyWeatherPoint] = []
    for h in range(hours):
        ts = now + timedelta(hours=h)
        ist_hour = (ts.hour + 5) % 24
        # Bengaluru diurnal temperature curve (21°C dawn -> 29°C afternoon)
        temp_c = round(24.5 + 4.0 * ((ist_hour - 6) / 12.0 if 6 <= ist_hour <= 18 else -0.4), 1)
        # Evening convective showers (17:00 - 22:00 IST)
        rain_mm = 3.8 if 17 <= ist_hour <= 22 else 0.2
        hourly.append(
            {
                "timestamp": ts.isoformat(),
                "temp_c": temp_c,
                "rain_mm": rain_mm,
            }
        )
    return {
        "source": "open-meteo-fallback",
        "latitude": latitude,
        "longitude": longitude,
        "current_temp_c": hourly[0]["temp_c"] if hourly else 24.5,
        "current_rain_mm": hourly[0]["rain_mm"] if hourly else 1.2,
        "hourly": hourly,
    }


async def fetch_bengaluru_weather(
    latitude: float | None = None,
    longitude: float | None = None,
    forecast_hours: int = 24,
) -> BengaluruWeatherSnapshot:
    """Fetch live & 24h hourly precipitation and temperature from Open-Meteo."""
    settings = get_settings()
    lat = latitude if latitude is not None else settings.bengaluru_lat
    lon = longitude if longitude is not None else settings.bengaluru_lon

    params: dict[str, str | float | int] = {
        "latitude": lat,
        "longitude": lon,
        "current": "temperature_2m,rain",
        "hourly": "temperature_2m,rain",
        "forecast_days": 2,
        "timezone": "Asia/Kolkata",
    }

    try:
        async with httpx.AsyncClient(timeout=settings.open_meteo_timeout_secs) as client:
            resp = await client.get(settings.open_meteo_url, params=params)
            resp.raise_for_status()
            payload = resp.json()

        current = payload.get("current", {})
        hourly_raw = payload.get("hourly", {})
        times: list[str] = hourly_raw.get("time", [])[:forecast_hours]
        temps: list[float] = hourly_raw.get("temperature_2m", [])[:forecast_hours]
        rains: list[float] = hourly_raw.get("rain", [])[:forecast_hours]

        hourly_points: list[HourlyWeatherPoint] = []
        for ts, temp, rain in zip(times, temps, rains, strict=False):
            hourly_points.append(
                {
                    "timestamp": ts,
                    "temp_c": round(float(temp), 1),
                    "rain_mm": round(float(rain), 2),
                }
            )

        if not hourly_points:
            return _synthetic_bengaluru_weather(lat, lon, forecast_hours)

        return {
            "source": "open-meteo-live",
            "latitude": lat,
            "longitude": lon,
            "current_temp_c": round(float(current.get("temperature_2m", hourly_points[0]["temp_c"])), 1),
            "current_rain_mm": round(float(current.get("rain", hourly_points[0]["rain_mm"])), 2),
            "hourly": hourly_points,
        }
    except Exception as exc:
        logger.info("Open-Meteo live fetch unavailable (%s); using Bengaluru telemetry fallback.", exc)
        return _synthetic_bengaluru_weather(lat, lon, forecast_hours)
