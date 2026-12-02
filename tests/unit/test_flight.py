"""Ball-flight model: calibration against TrackMan, and the physics behaving sensibly."""
import pytest

from ai_caddie.caddie.flight import (
    TRACKMAN_2023,
    Launch,
    default_launch_angle_spin,
    simulate,
    speed_for_carry,
)
from ai_caddie.caddie.player import Club
from ai_caddie.caddie.plays_like import club_launch, plays_like_flight

SEVEN = Launch(106, 18.5, 6630)  # LPGA 7-iron
RHO = 1.225


def test_matches_trackman_tour_averages():
    """Guards the fitted coefficients (see flight_calibrate): mean errors over all 22 clubs."""
    rows = [r for table in TRACKMAN_2023.values() for r in table]
    errs = []
    for _club, speed, launch, spin, height, land, carry in rows:
        f = simulate(Launch(speed, launch, spin), RHO)
        errs.append((f.carry_yards - carry, f.apex_m / 0.9144 - height, f.land_angle_deg - land))
    mean = [sum(abs(e[i]) for e in errs) / len(errs) for i in range(3)]
    assert mean[0] < 4.5 and mean[1] < 2.0 and mean[2] < 2.5


def test_wind_air_and_slope_push_the_right_way():
    calm = simulate(SEVEN, RHO).carry_yards
    into = simulate(SEVEN, RHO, head_10m_ms=4.5).carry_yards  # ~10 mph
    down = simulate(SEVEN, RHO, head_10m_ms=-4.5).carry_yards
    assert into < calm < down and (calm - into) > (down - calm)  # a headwind hurts more than a tailwind helps
    assert simulate(SEVEN, RHO * 0.85).carry_yards > calm  # thin air (about 1500 m up) flies farther
    up = simulate(SEVEN, RHO, landing_height_m=10)
    assert up.carry_yards < calm and up.land_angle_deg < simulate(SEVEN, RHO).land_angle_deg


def test_crosswind_drift_is_symmetric_and_downwind():
    right = simulate(SEVEN, RHO, cross_10m_ms=4.5)
    left = simulate(SEVEN, RHO, cross_10m_ms=-4.5)
    assert right.lateral_m > 1 and left.lateral_m == pytest.approx(-right.lateral_m, rel=1e-6)
    assert simulate(SEVEN, RHO).lateral_m == 0


def test_speed_for_carry_inverts_simulate():
    v = speed_for_carry(154.0, 18.5, 6630, RHO)
    assert simulate(Launch(v, 18.5, 6630), RHO).carry_yards == pytest.approx(154.0, abs=0.3)


def test_club_launch_defaults_and_profile_override():
    assert default_launch_angle_spin("7i")[:2] == (18.5, 6630) and default_launch_angle_spin("SW")[2] == "pw"
    assert default_launch_angle_spin("putter") is None
    launch, src = club_launch(Club(name="7i", carry_yards=154), RHO)
    assert "LPGA" in src and launch.launch_deg == 18.5
    launch, src = club_launch(Club(name="7i", carry_yards=154, launch_deg=17.0, spin_rpm=6000), RHO)
    assert src == "profile" and (launch.launch_deg, launch.spin_rpm) == (17.0, 6000)


def test_plays_like_flight_breakdown():
    launch, _ = club_launch(Club(name="7i", carry_yards=154), RHO)
    calm = plays_like_flight(154, 0, 0, 0, RHO, RHO, launch, 0, 1 / 7)
    assert calm.plays_like_yards == pytest.approx(154, abs=0.5) and calm.drift_yards == 0
    p = plays_like_flight(154, 10.0, 4.5, 3.0, RHO * 0.85, RHO, launch, 9.0, 1 / 7)
    assert p.elevation_yards > 8 and p.wind_yards > 5 and p.air_yards < -5 and p.drift_yards > 1
    assert p.plays_like_yards == pytest.approx(p.actual_yards + p.elevation_yards + p.wind_yards + p.air_yards, abs=0.2)
