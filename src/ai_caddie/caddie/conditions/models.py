"""Conditions data models. Wind directions are degrees TRUE, meteorological
"from" convention (270 = wind blowing from the west)."""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel

MPH_PER_MS = 2.2369362920544


class Weather(BaseModel):
    lat: float
    lon: float
    time: str  # course-local ISO time of the observation/forecast hour
    timezone: str
    kind: Literal["current", "forecast"]
    temperature_c: float  # 2 m
    relative_humidity_pct: float  # 2 m
    surface_pressure_hpa: float  # at model_elevation_m, NOT at the golfer
    model_elevation_m: float  # ground height the model's surface pressure refers to
    wind_speed_10m_ms: float
    wind_gusts_10m_ms: float | None
    wind_from_deg: float
    source: Literal["open_meteo"] = "open_meteo"


class AirDensity(BaseModel):
    density_kg_m3: float
    ratio_to_sea_level_std: float  # density / 1.225 (ISA sea level); < 1 means the ball flies farther
    elevation_m: float  # where it was evaluated
    pressure_hpa: float  # station pressure at that elevation
    temperature_c: float
    relative_humidity_pct: float
    vapour_pressure_hpa: float


class ShotWind(BaseModel):
    shot_bearing_deg: float  # true
    wind_from_deg: float  # true
    apex_m: float
    alpha: float  # power-law exponent used
    speed_10m_ms: float
    effective_ms: float  # mean wind over heights 0..apex
    headwind_ms: float  # + into the golfer's face, - helping
    crosswind_ms: float  # + pushes the ball RIGHT, - left
    gust_effective_ms: float | None
    headwind_mph: float
    crosswind_mph: float
