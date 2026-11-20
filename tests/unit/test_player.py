"""Player profile: loading, validation, lookups, and use in shot conditions. Numbers are synthetic."""
import pytest
from pydantic import ValidationError

from ai_caddie.caddie.conditions import Weather
from ai_caddie.caddie.conditions.physics import standard_pressure_hpa
from ai_caddie.caddie.course.conditions import shot_conditions
from ai_caddie.caddie.course.hole_builder import build_course
from ai_caddie.caddie.course.overpass import parse_elements
from ai_caddie.caddie.elevation import ElevationService
from ai_caddie.caddie.player import CarryReference, PlayerProfile

from .osm_fixture import overpass_json
from .test_conditions import _FlatElevation

YAML = """
name: test player
tee_set: White
carries_measured: {elevation_m: 1500, temperature_c: 20}
clubs:
  - {name: 7 Iron, carry_yards: 150, apex_ft: 90, carry_sd_yards: 8, side_sd_yards: 9}
  - {name: Driver, carry_yards: 230, total_yards: 250, apex_ft: 100, carry_sd_yards: 12, side_sd_yards: 20,
     side_bias_yards: 5}
  - {name: PW, carry_yards: 110}
"""


@pytest.fixture
def profile(tmp_path):
    p = tmp_path / "p.yaml"
    p.write_text(YAML)
    return PlayerProfile.from_yaml(p)


def test_load_sorts_longest_first_and_lowercases_tee_set(profile):
    assert [c.name for c in profile.clubs] == ["Driver", "7 Iron", "PW"]
    assert profile.tee_set == "white"


def test_club_lookup_ignores_case_and_spacing(profile):
    assert profile.club("7iron").carry_yards == 150
    assert profile.club("driver").apex_m == pytest.approx(30.48)
    with pytest.raises(LookupError, match="no club '3w'"):
        profile.club("3w")


def test_rejects_duplicates_and_impossible_numbers():
    with pytest.raises(ValidationError, match="listed twice"):
        PlayerProfile(name="x", clubs=[{"name": "7i", "carry_yards": 150}, {"name": "7 I", "carry_yards": 151}])
    with pytest.raises(ValidationError, match="less than carry"):
        PlayerProfile(name="x", clubs=[{"name": "D", "carry_yards": 230, "total_yards": 200}])
    with pytest.raises(ValidationError):
        PlayerProfile(name="x", clubs=[{"name": "D", "carry_yards": -1}])


def test_warnings_name_the_gaps(profile):
    w = profile.warnings()
    assert any("no apex_ft for PW" in m for m in w) and any("no dispersion for PW" in m for m in w)
    assert not any("tee_set" in m or "carries_measured" in m for m in w)
    assert PlayerProfile(name="x").warnings() == [
        "no tee_set: holes will start from the hole-line start, not your tees", "no clubs entered"]


def test_carry_reference_density():
    assert standard_pressure_hpa(0) == pytest.approx(1013.25)
    assert standard_pressure_hpa(1500) == pytest.approx(845.6, abs=0.1)  # ICAO table
    # ISA sea level, dry: the definition of the 1.225 reference.
    sea = CarryReference(elevation_m=0, temperature_c=15, relative_humidity_pct=0).density()
    assert sea.ratio_to_sea_level_std == pytest.approx(1.0, abs=0.001)
    # Cedar Hills altitude on a 20 C day: roughly 15% thinner air.
    assert CarryReference(elevation_m=1500, temperature_c=20).density().ratio_to_sea_level_std == pytest.approx(
        0.825, abs=0.01)


def test_shot_conditions_uses_club_apex(profile):
    course = build_course(parse_elements(overpass_json()))
    wx = Weather(lat=40.4, lon=-111.7, time="2026-11-20T09:00", timezone="America/Denver", kind="forecast",
                 temperature_c=15.0, relative_humidity_pct=0.0, surface_pressure_hpa=1013.25,
                 model_elevation_m=0.0, wind_speed_10m_ms=10.0, wind_gusts_10m_ms=None, wind_from_deg=0.0)
    svc = ElevationService([_FlatElevation(100.0)], cache_dir=None)
    hole = course.hole(1)
    by_club = shot_conditions(course, hole, wx, svc, club=profile.club("driver"))
    by_apex = shot_conditions(course, hole, wx, svc, apex_m=30.48)
    assert by_club.club == "Driver" and by_club.wind == by_apex.wind
    with pytest.raises(ValueError, match="no apex_ft"):
        shot_conditions(course, hole, wx, svc, club=profile.club("pw"))
    with pytest.raises(ValueError, match="exactly one"):
        shot_conditions(course, hole, wx, svc)


def test_shipped_profile_has_flight_numbers_for_every_club():
    """Wind needs apex and slopes need landing angle; the placeholder profile supplies both per club."""
    from pathlib import Path

    p = PlayerProfile.from_yaml(Path(__file__).parents[2] / "data" / "players" / "me.yaml")
    assert p.clubs and all(c.apex_ft and c.land_angle_deg for c in p.clubs)
    angles = [c.land_angle_deg for c in p.clubs]  # longest club first: flatter landings
    assert angles == sorted(angles) and angles[0] < 40 < angles[-1]
