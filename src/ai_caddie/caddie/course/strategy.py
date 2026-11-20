"""Where to aim: the target that costs the fewest strokes on average, given the player's miss pattern.

For each candidate aim point, shots are spread around it with the player's
dispersion (a fixed 15 x 15 grid of normal quantiles, so results are
repeatable), each landing spot is classified (green, fairway, rough, bunker,
water, trees, out of bounds) and given an approximate stroke cost, and the
candidate with the lowest mean cost wins.

- Approach (the green is in range): candidates cover the green; a green
  landing costs putting distance to the pin, misses cost more by type.
- Tee / lay-up (out of range): each club is tried at its own distance across
  an arc of directions; cost is the landing type plus the distance still left.

The stroke costs are rough strokes-gained-style penalties (StrategyConfig),
not a fitted model: good for ranking targets, not for quoting expected scores.
"""
from __future__ import annotations

import math
from statistics import NormalDist
from typing import Literal

import numpy as np
import shapely
from pydantic import BaseModel
from shapely.geometry import Point
from shapely.ops import unary_union

from ..player import Club, PlayerProfile
from .models import Course, FeatureKind, Hole

M_PER_YD = 0.9144

_Z = [NormalDist().inv_cdf((i + 0.5) / 15) for i in range(15)]
Z_LONG, Z_SIDE = (np.array(a).ravel() for a in np.meshgrid(_Z, _Z))  # 225 equally weighted samples

LandingKind = Literal["green", "fairway", "rough", "bunker", "water", "trees", "out_of_bounds"]


class StrategyConfig(BaseModel):
    # Dispersion when the profile has none, as a fraction of shot distance (1 standard deviation).
    # Rough default: Shot Scope reports ~48% of amateur drives finding the fairway (about +/-0.64 sd
    # across a ~32 yd fairway => side sd ~25 yd on a ~235 yd drive, ~10%), and that even scratch
    # players land within +/-5 yd of their own 7-iron average only ~18.5% of the time.
    default_side_frac: float = 0.10
    default_long_frac: float = 0.08
    # Approximate stroke costs of where the ball ends up (relative to a good outcome).
    rough: float = 0.30
    bunker: float = 0.50
    trees: float = 0.60
    water: float = 1.30  # penalty stroke plus the drop
    out_of_bounds: float = 2.00  # stroke and distance
    putt_per_yd: float = 0.008  # on the green: farther from the pin costs more putts
    remaining_per_yd: float = 0.006  # tee/lay-up: each yard still to go
    grid_m: float = 2.0  # approach candidate spacing
    arc_deg: float = 24.0  # tee/lay-up: +/- this many degrees around the hole direction
    arc_step_deg: float = 2.0


class Outcomes(BaseModel):
    green: float = 0.0
    fairway: float = 0.0
    rough: float = 0.0
    bunker: float = 0.0
    water: float = 0.0
    trees: float = 0.0
    out_of_bounds: float = 0.0


class Aim(BaseModel):
    mode: Literal["approach", "tee_or_layup"]
    club: str
    aim_lat: float
    aim_lon: float
    distance_yards: float  # ball to aim, actual
    aim_offset_from_pin_yards: float | None  # approach: how far the aim is from the pin
    aim_side_of_line: Literal["left", "right", "on_line"]  # approach: vs ball -> pin; tee/lay-up: vs the hole line at that distance
    aim_lateral_yards: float  # signed, + right of that line
    expected_cost: float  # approximate strokes (lower is better); compare, don't quote
    baseline: str  # what the cost is compared against
    baseline_cost: float
    outcomes: Outcomes  # chance of each landing type, 0-1
    side_sd_yards: float
    long_sd_yards: float
    dispersion_source: Literal["profile", "default"]
    ellipse_1sd: list[tuple[float, float]]  # [lat, lon] ring: ~39% of shots inside
    ellipse_2sd: list[tuple[float, float]]  # ~86% of shots inside
    notes: list[str]


class _Ground:
    """Landing classification for one hole (geometry unioned by kind)."""

    ORDER: tuple[LandingKind, ...] = ("out_of_bounds", "water", "bunker", "trees", "green", "fairway")

    def __init__(self, hole: Hole) -> None:
        by: dict[str, list] = {k: [] for k in self.ORDER}
        for f in hole.hazards:
            key = {FeatureKind.WATER: "water", FeatureKind.BUNKER: "bunker", FeatureKind.TREES: "trees",
                   FeatureKind.OUT_OF_BOUNDS: "out_of_bounds"}.get(f.kind)
            if key and f.geom.geom_type in ("Polygon", "MultiPolygon"):
                by[key].append(f.geom)
        if hole.green is not None:
            by["green"].append(hole.green.geom)
        by["fairway"] = [f.geom for f in hole.fairways]
        self.geoms = {k: unary_union(v) for k, v in by.items() if v}
        for g in self.geoms.values():
            shapely.prepare(g)

    def classify(self, x: np.ndarray, y: np.ndarray) -> np.ndarray:
        out = np.full(x.shape, "rough", dtype=object)
        todo = np.ones(x.shape, dtype=bool)
        for kind in self.ORDER:
            g = self.geoms.get(kind)
            if g is None:
                continue
            hit = todo & shapely.contains_xy(g, x, y)
            out[hit] = kind
            todo &= ~hit
        return out


def _dispersion(club: Club, dist_yd: float, cfg: StrategyConfig) -> tuple[float, float, float, bool]:
    if club.side_sd_yards is not None and club.carry_sd_yards is not None:
        return club.side_sd_yards, club.carry_sd_yards, club.side_bias_yards, True
    return cfg.default_side_frac * dist_yd, cfg.default_long_frac * dist_yd, club.side_bias_yards, False


def _samples(ball: Point, aim: tuple[float, float], side_m: float, long_m: float, bias_m: float):
    dx, dy = aim[0] - ball.x, aim[1] - ball.y
    n = math.hypot(dx, dy) or 1.0
    ux, uy = dx / n, dy / n
    rx, ry = uy, -ux  # right of the line of play
    a, s = Z_LONG * long_m, Z_SIDE * side_m + bias_m
    return aim[0] + ux * a + rx * s, aim[1] + uy * a + ry * s


def _cost(kinds: np.ndarray, x: np.ndarray, y: np.ndarray, pin: Point, cfg: StrategyConfig, approach: bool) -> np.ndarray:
    to_pin_yd = np.hypot(x - pin.x, y - pin.y) / M_PER_YD
    base = np.select(
        [kinds == "green", kinds == "fairway", kinds == "rough", kinds == "bunker", kinds == "trees",
         kinds == "water", kinds == "out_of_bounds"],
        [0.0, 0.0 if not approach else cfg.rough * 0.8, cfg.rough, cfg.bunker, cfg.trees, cfg.water, cfg.out_of_bounds],
    )
    per_yd = cfg.putt_per_yd if approach else cfg.remaining_per_yd
    return base + per_yd * to_pin_yd


def _outcomes(kinds: np.ndarray) -> Outcomes:
    n = len(kinds)
    return Outcomes(**{k: round(float((kinds == k).sum()) / n, 3) for k in Outcomes.model_fields})


def _ellipse(course: Course, ball: Point, aim: tuple[float, float], side_m: float, long_m: float, bias_m: float,
             k: float) -> list[tuple[float, float]]:
    dx, dy = aim[0] - ball.x, aim[1] - ball.y
    n = math.hypot(dx, dy) or 1.0
    ux, uy, rx, ry = dx / n, dy / n, dy / n, -dx / n
    ring = []
    for t in np.linspace(0, 2 * math.pi, 37):
        a, s = k * long_m * math.cos(t), k * side_m * math.sin(t) + bias_m
        lat, lon = course.projector.to_latlon(aim[0] + ux * a + rx * s, aim[1] + uy * a + ry * s)
        ring.append((round(lat, 7), round(lon, 7)))
    return ring


def _lateral(origin: Point, toward: Point, p: tuple[float, float]) -> float:
    dx, dy = toward.x - origin.x, toward.y - origin.y
    n = math.hypot(dx, dy) or 1.0
    return ((p[0] - origin.x) * dy - (p[1] - origin.y) * dx) / n  # + right


def _point_on_line_at(hole: Hole, ball: Point, dist_m: float) -> Point:
    """First point along the hole line (past the ball) whose straight distance from the ball is dist_m."""
    s0 = hole.line.project(ball)
    s = s0
    while s < hole.line.length and hole.line.interpolate(s).distance(ball) < dist_m:
        s += 2.0
    return hole.line.interpolate(min(s, hole.line.length))


def best_aim(
    course: Course,
    hole: Hole,
    player: PlayerProfile,
    ball: Point,
    distance_scale: float = 1.0,
    approach_club: Club | None = None,
    config: StrategyConfig | None = None,
) -> Aim:
    """Lowest-expected-cost target from `ball`.

    distance_scale converts club yardages to actual yards today (actual / plays-like for the
    shot, from the plays-like model). approach_club: the club the plays-like model picked for
    the pin; if given, the approach search is used.
    """
    cfg = config or StrategyConfig()
    ground = _Ground(hole)
    pin = hole.pin
    notes: list[str] = []
    if hole.green is None and approach_club is not None:
        notes.append("no green mapped: aiming at the pin")

    if approach_club is not None and hole.green is not None:
        dist_yd = ball.distance(pin) / M_PER_YD
        side, long_, bias, from_profile = _dispersion(approach_club, dist_yd, cfg)
        g = hole.green.geom
        minx, miny, maxx, maxy = g.bounds
        xs, ys = np.meshgrid(np.arange(minx, maxx, cfg.grid_m), np.arange(miny, maxy, cfg.grid_m))
        inside = shapely.contains_xy(g.buffer(2.0), xs.ravel(), ys.ravel())
        cands = [(float(x), float(y)) for x, y in zip(xs.ravel()[inside], ys.ravel()[inside], strict=True)]
        cands.append((pin.x, pin.y))

        def score(a: tuple[float, float]) -> tuple[float, np.ndarray]:
            x, y = _samples(ball, a, side * M_PER_YD, long_ * M_PER_YD, bias * M_PER_YD)
            k = ground.classify(x, y)
            return float(_cost(k, x, y, pin, cfg, approach=True).mean()), k

        scored = [(score(a), a) for a in cands]
        (cost, kinds), aim = min(scored, key=lambda t: t[0][0])
        base_cost = score((pin.x, pin.y))[0]
        lat_m = _lateral(ball, pin, aim)
        mode, club_name, baseline = "approach", approach_club.name, "aiming straight at the pin"
        offset_pin = round(Point(aim).distance(pin) / M_PER_YD, 1)
    else:
        best = None
        straight = None
        for club in player.clubs:
            # A club whose roll would run past the pin is tried at the pin's distance (driving the green).
            reach_m = min((club.total_yards or club.carry_yards) * M_PER_YD * distance_scale, ball.distance(pin))
            centre = _point_on_line_at(hole, ball, reach_m)
            heading = math.atan2(centre.y - ball.y, centre.x - ball.x)
            side, long_, bias, from_profile_c = _dispersion(club, reach_m / M_PER_YD, cfg)
            for deg in np.arange(-cfg.arc_deg, cfg.arc_deg + 1e-9, cfg.arc_step_deg):
                h = heading + math.radians(deg)
                a = (ball.x + reach_m * math.cos(h), ball.y + reach_m * math.sin(h))
                x, y = _samples(ball, a, side * M_PER_YD, long_ * M_PER_YD, bias * M_PER_YD)
                k = ground.classify(x, y)
                c = float(_cost(k, x, y, pin, cfg, approach=False).mean())
                entry = (c, k, a, club, side, long_, bias, from_profile_c, centre)
                if best is None or c < best[0]:
                    best = entry
                if club is player.clubs[0] and abs(deg) < 1e-9:
                    straight = c
        if best is None:
            raise ValueError(f"{player.name}'s profile has no clubs")
        cost, kinds, aim, club, side, long_, bias, from_profile, centre = best
        approach_club = club
        base_cost = straight if straight is not None else cost
        lat_m = _lateral(ball, centre, aim)  # vs the hole line at the landing distance, so doglegs read right
        mode, club_name, offset_pin = "tee_or_layup", club.name, None
        baseline = f"{player.clubs[0].name} straight down the hole line"
        notes.append("landing spots use each club's total (carry + roll) where known; carry hazards are judged where the ball stops")
        if not hole.fairways:
            notes.append("no fairway mapped on this hole: every non-hazard landing counts as rough")

    lat_yd = lat_m / M_PER_YD
    if not from_profile:
        notes.append(f"no dispersion in the profile for {approach_club.name}: used a default spread "
                     f"({cfg.default_side_frac:.0%} of distance side to side, {cfg.default_long_frac:.0%} long/short)")
    alat, alon = course.projector.to_latlon(*aim)
    return Aim(
        mode=mode,
        club=club_name,
        aim_lat=round(alat, 7),
        aim_lon=round(alon, 7),
        distance_yards=round(ball.distance(Point(aim)) / M_PER_YD, 1),
        aim_offset_from_pin_yards=offset_pin,
        aim_side_of_line="on_line" if abs(lat_yd) < 2 else ("right" if lat_yd > 0 else "left"),
        aim_lateral_yards=round(lat_yd, 1),
        expected_cost=round(cost, 3),
        baseline=baseline,
        baseline_cost=round(base_cost, 3),
        outcomes=_outcomes(kinds),
        side_sd_yards=round(side, 1),
        long_sd_yards=round(long_, 1),
        dispersion_source="profile" if from_profile else "default",
        ellipse_1sd=_ellipse(course, ball, aim, side * M_PER_YD, long_ * M_PER_YD, bias * M_PER_YD, 1.0),
        ellipse_2sd=_ellipse(course, ball, aim, side * M_PER_YD, long_ * M_PER_YD, bias * M_PER_YD, 2.0),
        notes=notes,
    )
