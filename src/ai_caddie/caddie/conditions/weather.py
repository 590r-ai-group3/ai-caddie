"""Open-Meteo forecast client: current conditions, or the forecast hour nearest a tee time."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any

import httpx

from .._http import USER_AGENT, with_retries
from .models import Weather

_VARS = "temperature_2m,relative_humidity_2m,surface_pressure,wind_speed_10m,wind_direction_10m,wind_gusts_10m"


class OpenMeteoWeather:
    url = "https://api.open-meteo.com/v1/forecast"

    def __init__(self, client: httpx.Client | None = None) -> None:
        self.client = client or httpx.Client(headers={"User-Agent": USER_AGENT}, timeout=30)

    def _get(self, lat: float, lon: float, **params: Any) -> dict[str, Any]:
        q = {"latitude": lat, "longitude": lon, "wind_speed_unit": "ms", "timezone": "auto", **params}
        resp = with_retries(lambda: self.client.get(self.url, params=q))
        resp.raise_for_status()
        body: dict[str, Any] = resp.json()
        return body

    @staticmethod
    def _weather(body: dict[str, Any], row: dict[str, Any], kind: str, lat: float, lon: float) -> Weather:
        return Weather(
            lat=lat, lon=lon, time=row["time"], timezone=body.get("timezone", "UTC"), kind=kind,  # type: ignore[arg-type]
            temperature_c=row["temperature_2m"],
            relative_humidity_pct=row["relative_humidity_2m"],
            surface_pressure_hpa=row["surface_pressure"],
            model_elevation_m=body["elevation"],
            wind_speed_10m_ms=row["wind_speed_10m"],
            wind_gusts_10m_ms=row.get("wind_gusts_10m"),
            wind_from_deg=row["wind_direction_10m"],
        )

    def current(self, lat: float, lon: float) -> Weather:
        body = self._get(lat, lon, current=_VARS)
        return self._weather(body, body["current"], "current", lat, lon)

    def at(self, lat: float, lon: float, when: datetime) -> Weather:
        """Forecast hour nearest `when` (naive = course-local time; up to 16 days ahead)."""
        body = self._get(lat, lon, hourly=_VARS, forecast_days=16)
        if when.tzinfo is not None:
            # Course-local offset as of now; a DST change inside the window shifts this by an hour.
            local = timezone(timedelta(seconds=body.get("utc_offset_seconds", 0)))
            when = when.astimezone(local).replace(tzinfo=None)
        hourly = body["hourly"]
        times = [datetime.fromisoformat(t) for t in hourly["time"]]
        i = min(range(len(times)), key=lambda k: abs(times[k] - when))
        if abs(times[i] - when) > timedelta(hours=1):
            raise ValueError(f"{when.isoformat()} is outside the forecast ({hourly['time'][0]} .. {hourly['time'][-1]})")
        row = {k: v[i] for k, v in hourly.items()}
        return self._weather(body, row, "forecast", lat, lon)
