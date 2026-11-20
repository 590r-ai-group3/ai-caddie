"""Aim selection: hazards push the target away; no hazards keep it on the pin. Synthetic geometry."""
import json

import pytest
from shapely.geometry import Point, box

from ai_caddie.caddie.agent import run_tool
from ai_caddie.caddie.course.models import Feature, FeatureKind
from ai_caddie.caddie.course.strategy import Z_LONG, Z_SIDE, StrategyConfig, best_aim

from .test_agent import ctx  # noqa: F401  (fixture)

NONE = dict.fromkeys(["yards_out", "offset_yards", "lat", "lon"])


def test_sample_grid_is_standard_normal():
    assert len(Z_LONG) == 225 and abs(Z_LONG.mean()) < 1e-9 and Z_SIDE.std() == pytest.approx(1.0, abs=0.05)


def test_pin_near_a_right_bunker_aims_left_of_it(ctx):  # noqa: F811
    # Fixture hole 1: pin 5 m right of the green centre, bunker just right of the green.
    hole = ctx.course.hole("1")
    ball = Point(hole.pin.x, hole.pin.y - 137)  # ~150 yd short, straight on
    a = best_aim(ctx.course, hole, ctx.player, ball, approach_club=ctx.player.club("7i"))
    assert a.mode == "approach" and a.aim_side_of_line == "left" and a.expected_cost <= a.baseline_cost


def test_water_right_of_the_green_pushes_the_aim_left(ctx):  # noqa: F811
    hole = ctx.course.hole("1")
    g = hole.green.geom
    _minx, miny, maxx, maxy = g.bounds
    water = Feature("w-test", FeatureKind.WATER, {}, box(maxx, miny - 20, maxx + 40, maxy + 20))
    hole.hazards.append(water)
    try:
        ball = Point(hole.pin.x, hole.pin.y - 137)
        a = best_aim(ctx.course, hole, ctx.player, ball, approach_club=ctx.player.club("7i"))
        assert a.aim_side_of_line == "left" and a.expected_cost < a.baseline_cost
        at_pin_water = best_aim(ctx.course, hole, ctx.player, ball, approach_club=ctx.player.club("7i"),
                                config=StrategyConfig(grid_m=1000))  # only the pin as a candidate
        assert a.outcomes.water < at_pin_water.outcomes.water
    finally:
        hole.hazards.remove(water)


def test_aim_tool_from_tee_and_approach(ctx):  # noqa: F811
    tee = json.loads(run_tool(ctx, "aim", NONE | {"hole": "1"})[0])
    assert tee["aim"]["mode"] == "tee_or_layup" and tee["club"]["club"] in {"Driver", "7i", "PW"}
    assert len(tee["_ellipses"]["1sd"]) == 37
    app = json.loads(run_tool(ctx, "aim", NONE | {"hole": "1", "yards_out": 150})[0])
    assert app["aim"]["mode"] == "approach" and app["aim"]["dispersion_source"] == "profile"  # 7i has spread
    assert sum(app["aim"]["outcomes"].values()) == pytest.approx(1.0, abs=0.01)


def test_approach_aim_reuses_the_pin_elevation(ctx):  # noqa: F811
    asked = []
    provider = ctx.elevation.providers[0]
    real = provider.fetch

    def spy(points):
        asked.extend(points)
        return real(points)

    provider.fetch = spy
    r = json.loads(run_tool(ctx, "aim", NONE | {"hole": "1", "yards_out": 150})[0])
    key = lambda p: (round(p[0], 6), round(p[1], 6))
    distinct = {key(p) for p in asked}
    aim_point = key((r["aim"]["aim_lat"], r["aim"]["aim_lon"]))
    assert r["aim"]["aim_offset_from_pin_yards"] >= 2  # the aim really is off the pin here
    assert len(distinct) <= 2 and aim_point not in distinct  # ball and pin only
    assert any("taken from the pin" in n for n in r["notes"])


def _approach(ctx, wind=None, club="7i"):  # noqa: F811
    hole = ctx.course.hole("1")
    ball = Point(hole.pin.x, hole.pin.y - 137)  # ~150 yd short, straight on
    return hole, ball, best_aim(ctx.course, hole, ctx.player, ball, approach_club=ctx.player.club(club), wind=wind)


def test_crosswind_moves_the_aim_upwind_and_the_spread_downwind(ctx):  # noqa: F811
    from ai_caddie.caddie.conditions.physics import shot_wind
    from ai_caddie.caddie.course.strategy import AimWind

    hole, ball, calm = _approach(ctx)
    bearing = ctx.course.projector.true_bearing(ball, hole.pin)
    from_left = AimWind(from_deg=bearing - 90, speed_10m_ms=6.7)  # ~15 mph, blowing left to right
    _, _, windy = _approach(ctx, from_left)
    assert calm.wind_drift_yards == 0 and calm.crosswind_mph == 0
    assert windy.crosswind_mph > 0 and windy.wind_drift_yards > 1  # pushes the ball right
    assert windy.aim_lateral_yards < calm.aim_lateral_yards  # so aim further left
    assert any("crosswind" in n for n in windy.notes)
    # Same sign and size as the shot's own crosswind number (club apex, power-law profile).
    sw = shot_wind(6.7, from_left.from_deg, bearing, ctx.player.club("7i").apex_m)
    assert windy.crosswind_mph == pytest.approx(sw.crosswind_mph, abs=1.5)
    # The spread rings are centred where the ball finishes, right of the aim point.
    from shapely.geometry import Polygon
    ring = Polygon([ctx.course.projector.to_local(lat, lon) for lat, lon in windy.ellipse_1sd])
    aim = Point(*ctx.course.projector.to_local(windy.aim_lat, windy.aim_lon))
    dx, dy = aim.x - ball.x, aim.y - ball.y
    right = ((ring.centroid.x - aim.x) * dy - (ring.centroid.y - aim.y) * dx) / (dx * dx + dy * dy) ** 0.5
    assert right / 0.9144 == pytest.approx(windy.wind_drift_yards, abs=1.0)


def test_mirrored_crosswinds_mirror_the_drift_and_headwind_has_none(ctx):  # noqa: F811
    from ai_caddie.caddie.course.strategy import AimWind

    hole, ball, _ = _approach(ctx)
    bearing = ctx.course.projector.true_bearing(ball, hole.pin)
    cfg_only_pin = StrategyConfig(grid_m=1000)  # aim fixed at the pin: compare drift alone
    drifts = {}
    for name, frm in {"left": bearing - 90, "right": bearing + 90, "head": bearing}.items():
        a = best_aim(ctx.course, hole, ctx.player, ball, approach_club=ctx.player.club("7i"), config=cfg_only_pin,
                     wind=AimWind(from_deg=frm, speed_10m_ms=4.5))
        drifts[name] = a.wind_drift_yards
    assert drifts["left"] > 0 and drifts["left"] == pytest.approx(-drifts["right"], abs=0.2)
    assert abs(drifts["head"]) < 0.2


def test_flight_drift_is_used_when_clubs_have_launch_data(ctx):  # noqa: F811
    from ai_caddie.caddie.course.strategy import AimWind
    from ai_caddie.caddie.plays_like import club_launch

    hole, ball, _ = _approach(ctx)
    bearing = ctx.course.projector.true_bearing(ball, hole.pin)
    launches = {c.name: club_launch(c, 1.225)[0] for c in ctx.player.clubs}
    wind = AimWind(from_deg=bearing - 90, speed_10m_ms=6.7, density_kg_m3=1.225, launches=launches)
    a = best_aim(ctx.course, hole, ctx.player, ball, approach_club=ctx.player.club("7i"),
                 config=StrategyConfig(grid_m=1000), wind=wind)
    assert a.wind_drift_yards > 5 and any("ball-flight model" in n for n in a.notes)
