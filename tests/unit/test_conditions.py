import math
from datetime import UTC, datetime, timedelta

import httpx
import pytest

from ai_caddie.caddie.conditions import (
    OpenMeteoWeather,
    Weather,
    air_density,
    effective_wind,
    pressure_at_elevation,
    shot_wind,
)
from ai_caddie.caddie.conditions.physics import (
    WIND_ALPHA_OPEN,
    saturation_vapour_pressure_hpa,
)
from ai_caddie.caddie.course.conditions import shot_conditions
from ai_caddie.caddie.course.hole_builder import build_course
from ai_caddie.caddie.course.overpass import parse_elements
from ai_caddie.caddie.elevation import ElevationService

from .osm_fixture import local, overpass_json

A = WIND_ALPHA_OPEN


# ---- air density ---------------------------------------------------------------

def test_isa_sea_level_density():
    d = air_density(1013.25, 15.0, 0.0)
    assert d.density_kg_m3 == pytest.approx(1.225, abs=0.001)
    assert d.ratio_to_sea_level_std == pytest.approx(1.0, abs=0.001)


def test_saturation_vapour_pressure_reference_points():
    assert saturation_vapour_pressure_hpa(0.0) == pytest.approx(6.112, abs=0.01)
    assert saturation_vapour_pressure_hpa(20.0) == pytest.approx(23.39, abs=0.05)


def test_humid_air_is_lighter_and_heat_and_altitude_thin_it():
    dry = air_density(1013.25, 30.0, 0.0).density_kg_m3
    humid = air_density(1013.25, 30.0, 90.0).density_kg_m3
    assert humid < dry
    assert air_density(1013.25, 30.0, 0.0).density_kg_m3 < air_density(1013.25, 0.0, 0.0).density_kg_m3
    # A Cedar Hills-like evening: ~13% thinner air than sea-level standard.
    assert air_density(849.3, 4.7, 41.0).ratio_to_sea_level_std == pytest.approx(0.868, abs=0.003)


def test_pressure_moves_with_height():
    assert pressure_at_elevation(850.0, 1500, 1500, 10, 50) == pytest.approx(850.0)
    up = pressure_at_elevation(1013.25, 0, 100, 15, 0)
    assert up / 1013.25 == pytest.approx(math.exp(-9.80665 * 100 / (287.05 * 288.15)), rel=1e-6)
    assert pressure_at_elevation(up, 100, 0, 15, 0) == pytest.approx(1013.25, rel=1e-9)


# ---- wind ----------------------------------------------------------------------

def test_effective_wind_profile():
    assert effective_wind(10.0, 10.0) == pytest.approx(10.0 / (1 + A))
    assert effective_wind(10.0, 30.0) == pytest.approx(10.0 * 3 ** A / (1 + A))
    assert effective_wind(10.0, 5.0) < effective_wind(10.0, 30.0)
    with pytest.raises(ValueError):
        effective_wind(10.0, 0.0)


@pytest.mark.parametrize("wind_from, head, cross", [
    (0, 1, 0),      # shot north into a north wind: headwind
    (180, -1, 0),   # wind from behind: helping
    (270, 0, 1),    # from the west, blowing east: pushes a north-bound ball right
    (90, 0, -1),    # from the east: pushes it left
])
def test_wind_components_sign_convention(wind_from, head, cross):
    w = shot_wind(10.0, wind_from, 0.0, apex_m=10.0)
    assert w.headwind_ms == pytest.approx(head * w.effective_ms, abs=0.01)
    assert w.crosswind_ms == pytest.approx(cross * w.effective_ms, abs=0.01)


def test_wind_relative_to_shot_bearing_and_mph():
    w = shot_wind(10.0, 135.0, 90.0, apex_m=10.0, gust_10m=15.0)  # shot east, wind from SE
    assert w.headwind_ms == pytest.approx(w.effective_ms * math.cos(math.radians(45)), abs=0.01)
    assert w.crosswind_ms < 0  # from the right of an east-bound ball: pushes it left
    assert w.headwind_mph == pytest.approx(w.headwind_ms * 2.23694, abs=0.1)
    assert w.gust_effective_ms == pytest.approx(15.0 / (1 + A), abs=0.01)


# ---- Open-Meteo client -----------------------------------------------------------

BODY = {
    "latitude": 40.43, "longitude": -111.77, "utc_offset_seconds": -25200,
    "timezone": "America/Denver", "elevation": 1503.0,
    "current": {"time": "2026-11-18T21:30", "temperature_2m": 4.7, "relative_humidity_2m": 41,
                "surface_pressure": 849.3, "wind_speed_10m": 4.78, "wind_direction_10m": 118, "wind_gusts_10m": 6.8},
    "hourly": {"time": ["2026-11-20T08:00", "2026-11-20T09:00", "2026-11-20T10:00"],
               "temperature_2m": [1.0, 3.0, 6.0], "relative_humidity_2m": [80, 70, 60],
               "surface_pressure": [852.0, 852.5, 853.0], "wind_speed_10m": [1.0, 2.0, 3.0],
               "wind_direction_10m": [350, 10, 20], "wind_gusts_10m": [2.0, 4.0, 6.0]},
}


def _client(seen):
    def handle(req):
        seen.append(req)
        return httpx.Response(200, json=BODY)
    return OpenMeteoWeather(httpx.Client(transport=httpx.MockTransport(handle)))


def test_current_parses_and_requests_metric_wind():
    seen: list = []
    w = _client(seen).current(40.4, -111.7)
    assert (w.kind, w.temperature_c, w.surface_pressure_hpa, w.model_elevation_m) == ("current", 4.7, 849.3, 1503.0)
    assert (w.wind_speed_10m_ms, w.wind_from_deg, w.wind_gusts_10m_ms) == (4.78, 118, 6.8)
    assert seen[0].url.params["wind_speed_unit"] == "ms" and seen[0].url.params["timezone"] == "auto"


def test_forecast_hour_nearest_tee_time_local_and_aware():
    w = _client([]).at(40.4, -111.7, datetime(2026, 11, 20, 9, 20))
    assert (w.kind, w.time, w.temperature_c) == ("forecast", "2026-11-20T09:00", 3.0)
    # 16:40 UTC is 09:40 course time (UTC-7): nearest hour is 10:00.
    aware = datetime(2026, 11, 20, 16, 40, tzinfo=UTC)
    assert _client([]).at(40.4, -111.7, aware).time == "2026-11-20T10:00"
    with pytest.raises(ValueError, match="outside the forecast"):
        _client([]).at(40.4, -111.7, datetime(2026, 11, 20, 9) + timedelta(days=3))


# ---- on a hole ------------------------------------------------------------------

class _FlatElevation:
    source = "usgs_3dep"

    def __init__(self, m):
        self.m = m

    def fetch(self, points):
        from ai_caddie.caddie.elevation.providers import RawElevation
        return [RawElevation(self.m, 1.0, None) for _ in points]


def test_shot_conditions_on_hole():
    course = build_course(parse_elements(overpass_json()))
    wx = Weather(lat=40.4, lon=-111.7, time="2026-11-20T09:00", timezone="America/Denver", kind="forecast",
                 temperature_c=15.0, relative_humidity_pct=0.0, surface_pressure_hpa=1013.25,
                 model_elevation_m=0.0, wind_speed_10m_ms=10.0, wind_gusts_10m_ms=None, wind_from_deg=0.0)
    svc = ElevationService([_FlatElevation(100.0)], cache_dir=None)
    c = shot_conditions(course, course.hole(1), wx, svc, apex_m=10.0)
    # Pressure moved from the model's 0 m to the ball's 100 m before computing density.
    assert c.air.elevation_m == 100.0 and c.air.ratio_to_sea_level_std == pytest.approx(0.988, abs=0.001)
    # Hole 1 runs north (true bearing ~0.8 deg after grid convergence): a north wind is a headwind.
    assert c.wind.headwind_ms == pytest.approx(10 / (1 + A), abs=0.01) and abs(c.wind.crosswind_ms) < 0.2
    # Aiming due east from mid-fairway: the north wind comes from the golfer's left and pushes the ball right.
    side = shot_conditions(course, course.hole(1), wx, svc, apex_m=10.0, ball=local(0, 100), target=local(100, 100))
    assert side.start == "ball" and side.wind.crosswind_ms > 8 and abs(side.wind.headwind_ms) < 0.3
