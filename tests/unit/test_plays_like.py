"""Plays-like distance: the arithmetic, club matching, and the per-shot glue. Numbers are synthetic."""
import math

import pytest
from shapely.geometry import Point

from ai_caddie.caddie.conditions import Weather
from ai_caddie.caddie.course.hole_builder import build_course
from ai_caddie.caddie.course.overpass import parse_elements
from ai_caddie.caddie.course.plays_like import shot_plays_like
from ai_caddie.caddie.elevation import ElevationService
from ai_caddie.caddie.player import PlayerProfile
from ai_caddie.caddie.plays_like import PlaysLikeConfig, choose_club, plays_like

from .osm_fixture import OY, overpass_json
from .test_conditions import _FlatElevation

RHO = 1.2


def test_flat_calm_same_air_is_the_actual_distance():
    p = plays_like(150, 0, 0, RHO, RHO)
    assert p.plays_like_yards == 150 and p.elevation_yards == p.wind_yards == p.air_yards == 0


def test_elevation_uses_land_angle():
    rise = 3 * 0.9144  # 3 yd up
    assert plays_like(150, rise, 0, RHO, RHO).elevation_yards == pytest.approx(3.0)  # 45 deg: 1 for 1
    assert plays_like(150, -rise, 0, RHO, RHO).elevation_yards == pytest.approx(-3.0)
    shallow = plays_like(150, rise, 0, RHO, RHO, land_angle_deg=30)
    assert shallow.elevation_yards == pytest.approx(3 / math.tan(math.radians(30)), abs=0.05)


def test_headwind_costs_twice_what_tailwind_gives():
    head, tail = plays_like(150, 0, 10, RHO, RHO), plays_like(150, 0, -10, RHO, RHO)
    assert head.wind_yards == pytest.approx(15.0) and tail.wind_yards == pytest.approx(-7.5)


def test_thin_air_shortens_the_number_and_breakdown_sums():
    # Cedar Hills-ish air vs sea-level-measured carries: ~6% shorter.
    p = plays_like(150, 3, 5, 1.05, 1.225)
    assert p.air_yards < 0 and p.plays_like_yards / (150 + p.elevation_yards + p.wind_yards) == pytest.approx(
        (1.05 / 1.225) ** 0.4, abs=0.002)
    assert p.actual_yards + p.elevation_yards + p.wind_yards + p.air_yards == pytest.approx(p.plays_like_yards, abs=0.15)
    # The exponent is a config knob.
    assert plays_like(150, 0, 0, 1.05, 1.225, config=PlaysLikeConfig(air_exponent=0)).plays_like_yards == 150


def _player(**extra):
    return PlayerProfile(name="t", **extra, clubs=[
        {"name": "Driver", "carry_yards": 230, "apex_ft": 100},
        {"name": "5i", "carry_yards": 180, "apex_ft": 90},
        {"name": "7i", "carry_yards": 150, "apex_ft": 85},
        {"name": "8i", "carry_yards": 140, "apex_ft": 85},
        {"name": "PW", "carry_yards": 115, "apex_ft": 80, "land_angle_deg": 50},
    ])


def test_choose_club_nearest_with_neighbours():
    c = choose_club(_player(), 147)
    assert (c.club, c.margin_yards, c.shorter, c.longer, c.out_of_range) == ("7i", 3.0, "8i", "5i", False)
    far = choose_club(_player(), 260)
    assert far.club == "Driver" and far.out_of_range and far.longer is None
    assert choose_club(_player(), 50).shorter is None


def _weather(wind_ms=0.0, from_deg=0.0):
    return Weather(lat=40.4, lon=-111.7, time="2026-11-20T09:00", timezone="America/Denver", kind="forecast",
                   temperature_c=15.0, relative_humidity_pct=0.0, surface_pressure_hpa=1013.25,
                   model_elevation_m=0.0, wind_speed_10m_ms=wind_ms, wind_gusts_10m_ms=None, wind_from_deg=from_deg)


class _Slope(_FlatElevation):
    """Ground rises 1 m per 10 m northward (hole 1 in the fixture runs north)."""

    def __init__(self, proj):
        self.proj = proj

    def fetch(self, points):
        from ai_caddie.caddie.elevation.providers import RawElevation
        return [RawElevation((self.proj.to_local(lat, lon)[1] - OY) / 10, 1.0, None) for lat, lon in points]


def test_shot_plays_like_picks_a_club_and_explains():
    course = build_course(parse_elements(overpass_json()))
    hole = course.hole(1)
    # Sea-level carries, sea-level air, flat, calm: plays like the actual distance.
    flat = ElevationService([_FlatElevation(0.0)], cache_dir=None)
    ball = Point(hole.pin.x, hole.pin.y - 150 * 0.9144)
    calm = shot_plays_like(course, hole, _player(), _weather(), flat, ball=ball)
    assert calm.plays_like.plays_like_yards == pytest.approx(150, abs=1.5) and calm.club.club == "7i"
    assert calm.plays_like.model == "flight" and calm.notes[0].startswith("profile has no carries_measured")
    assert any("TrackMan LPGA average" in n for n in calm.notes)  # launch/spin defaulted, and it says so
    # Uphill and into a north wind: more club.
    up = shot_plays_like(course, hole, _player(), _weather(5.0, 0.0), ElevationService([_Slope(course.projector)],
                         cache_dir=None), ball=ball)
    assert up.plays_like.elevation_yards > 10 and up.plays_like.wind_yards > 10 and up.club.club == "5i"
    assert up.conditions.club == "5i"  # wind re-taken at the re-chosen club's apex, not the first guess (7i)
    # A fixed club is reported as given, with its margin.
    fixed = shot_plays_like(course, hole, _player(), _weather(), flat, ball=ball, club=_player().club("pw"))
    assert fixed.club.club == "PW" and fixed.club.margin_yards == pytest.approx(-35, abs=1.5)


def test_rules_model_still_available():
    course = build_course(parse_elements(overpass_json()))
    hole = course.hole(1)
    flat = ElevationService([_FlatElevation(0.0)], cache_dir=None)
    r = shot_plays_like(course, hole, _player(), _weather(5.0, 0.0), flat, ball=Point(hole.pin.x, hole.pin.y - 150 * 0.9144),
                        config=PlaysLikeConfig(model="rules"))
    assert r.plays_like.model == "rules" and r.plays_like.drift_yards is None


def test_coarse_dem_drops_elevation():
    course = build_course(parse_elements(overpass_json()))
    hole = course.hole(1)

    class Coarse(_Slope):
        source = "open_meteo"

        def fetch(self, points):
            from ai_caddie.caddie.elevation.providers import RawElevation
            return [RawElevation(r.elevation_m, 90.0, None) for r in super().fetch(points)]

    r = shot_plays_like(course, hole, _player(), _weather(), ElevationService([Coarse(course.projector)], cache_dir=None),
                        ball=Point(hole.pin.x, hole.pin.y - 150 * 0.9144))
    assert r.plays_like.elevation_yards == 0 and any("too coarse" in n for n in r.notes)
