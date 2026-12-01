"""Elevation data models."""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel

ElevationSource = Literal["usgs_3dep_grid", "usgs_3dep", "open_meteo"]


class ElevationSample(BaseModel):
    lat: float
    lon: float
    elevation_m: float  # USGS: NAVD88; Open-Meteo: Copernicus DEM (EGM2008). Don't mix in a difference.
    source: ElevationSource
    resolution_m: float | None  # DEM cell size behind the value
    acquired: str | None = None  # survey date, when the source reports one
