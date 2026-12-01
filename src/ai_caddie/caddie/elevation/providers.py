"""Elevation providers. Each returns one value per (lat, lon), or None where it
definitively has no data; network/server failures raise instead, so they are
never cached as "no data".
"""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from typing import NamedTuple

import httpx

from .._http import USER_AGENT, with_retries
from .models import ElevationSource


class RawElevation(NamedTuple):
    elevation_m: float
    resolution_m: float | None
    acquired: str | None


class Usgs3dep:
    """USGS Elevation Point Query Service: best available 3DEP DEM (1 m lidar
    where flown). One point per request and often ~10 s each, so requests run
    a few at a time and results should be cached."""

    source: ElevationSource = "usgs_3dep"
    url = "https://epqs.nationalmap.gov/v1/json"
    no_data = -1_000_000.0

    def __init__(self, client: httpx.Client | None = None, workers: int = 4) -> None:
        self.client = client or httpx.Client(headers={"User-Agent": USER_AGENT}, timeout=30)
        self.workers = workers

    def _one(self, lat: float, lon: float) -> RawElevation | None:
        params = {"x": lon, "y": lat, "wkid": 4326, "units": "Meters", "includeDate": "true"}
        resp = with_retries(lambda: self.client.get(self.url, params=params))
        resp.raise_for_status()
        try:
            body = resp.json()
        except ValueError:
            return None  # outside coverage it answers 200 with plain text ("Call failed.")
        try:
            value = float(body["value"])
        except (KeyError, TypeError, ValueError):
            return None
        if value <= self.no_data + 1:
            return None
        res = body.get("resolution")
        date = (body.get("attributes") or {}).get("AcquisitionDate")
        return RawElevation(value, float(res) if res is not None else None, date)

    def fetch(self, points: list[tuple[float, float]]) -> list[RawElevation | None]:
        if len(points) <= 1 or self.workers <= 1:
            return [self._one(lat, lon) for lat, lon in points]
        with ThreadPoolExecutor(max_workers=self.workers) as pool:
            return list(pool.map(lambda p: self._one(*p), points))


class OpenMeteo:
    """Open-Meteo elevation API: Copernicus DEM GLO-90 (~90 m cells), global,
    up to 100 points per request. Fine for air density; too coarse for
    ball-to-green differences."""

    source: ElevationSource = "open_meteo"
    url = "https://api.open-meteo.com/v1/elevation"
    resolution_m = 90.0
    batch = 100

    def __init__(self, client: httpx.Client | None = None) -> None:
        self.client = client or httpx.Client(headers={"User-Agent": USER_AGENT}, timeout=30)

    def fetch(self, points: list[tuple[float, float]]) -> list[RawElevation | None]:
        out: list[RawElevation | None] = []
        for i in range(0, len(points), self.batch):
            chunk = points[i:i + self.batch]
            params = {
                "latitude": ",".join(f"{lat:.6f}" for lat, _ in chunk),
                "longitude": ",".join(f"{lon:.6f}" for _, lon in chunk),
            }
            resp = with_retries(lambda params=params: self.client.get(self.url, params=params))
            resp.raise_for_status()
            values = resp.json().get("elevation") or []
            if len(values) != len(chunk):
                raise ValueError(f"Open-Meteo returned {len(values)} elevations for {len(chunk)} points")
            out += [RawElevation(float(v), self.resolution_m, None) if v is not None else None for v in values]
        return out
