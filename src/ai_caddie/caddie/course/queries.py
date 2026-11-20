"""Geometric questions about a built hole. All outputs in yards.

These are the deterministic tools the course agent exposes. Conventions:
- offset / lateral: positive = RIGHT of the line of play (as the golfer faces the target).
- along: distance forward along the shot line from the ball.
"""
from __future__ import annotations

import math
from typing import Literal

import numpy as np
import shapely
from pydantic import BaseModel
from shapely.geometry import LineString, Point, Polygon

from .models import Hole

M_PER_YD = 0.9144


def _yd(m: float) -> float:
    return round(m / M_PER_YD, 1)


def _tangent(line: LineString, s: float) -> tuple[float, float]:
    a = line.interpolate(max(s - 1.0, 0.0))
    b = line.interpolate(min(s + 1.0, line.length))
    dx, dy = b.x - a.x, b.y - a.y
    n = math.hypot(dx, dy)
    return dx / n, dy / n


class _Frame:
    """Shot frame: origin at the ball, u toward the target, r to the right."""

    def __init__(self, origin: Point, target: Point) -> None:
        dx, dy = target.x - origin.x, target.y - origin.y
        n = math.hypot(dx, dy)
        if n < 0.5:
            raise ValueError("ball and target are the same point")
        self.o = np.array([origin.x, origin.y])
        self.u = np.array([dx / n, dy / n])
        self.r = np.array([self.u[1], -self.u[0]])
        self.dist = n

    def along(self, pts: np.ndarray) -> np.ndarray:
        return (pts - self.o) @ self.u

    def lateral(self, pts: np.ndarray) -> np.ndarray:
        return (pts - self.o) @ self.r

    def point(self, along: float, lateral: float = 0.0) -> tuple[float, float]:
        p = self.o + self.u * along + self.r * lateral
        return float(p[0]), float(p[1])


# ---- where the hole starts -------------------------------------------------

def tee_position(hole: Hole, tee_set: str | None = None) -> Point:
    """Where the hole starts for a player playing `tee_set` (e.g. "white").

    Uses that set's tee override, else the mapped tee matched to its card
    yardage. With no set given, falls back to the start of the hole line.
    Raises LookupError rather than guessing when the set can't be resolved.
    Callers normally pass PlayerProfile.tee_set.
    """
    if tee_set is None:
        return Point(hole.line.coords[0])
    key = tee_set.lower()
    if key in hole.tee_set_points:
        return hole.tee_set_points[key]
    known = {m.name for m in hole.quality.tee_sets}
    if key in known:
        raise LookupError(
            f"hole {hole.ref}: no mapped tee matches the {key} card yardage; "
            f"add holes.{hole.ref}.tees.{key}: [lat, lon] to the course overrides"
        )
    raise LookupError(
        f"hole {hole.ref}: no scorecard yardage for tee set {key!r}"
        f" (known: {', '.join(sorted(known)) or 'none'})"
    )


# ---- shape of the hole ------------------------------------------------------

class Bend(BaseModel):
    direction: Literal["left", "right"]  # as the golfer walks toward the green
    turn_deg: float  # how sharply the hole line turns at the corner
    from_start_yards: float  # straight line, start (tee/ball) to the corner
    corner_to_green_yards: float  # straight line, corner to the green end of the hole line


def bends(
    line: LineString,
    start: Point,
    min_turn_deg: float = 15.0,
    simplify_m: float = 5.0,
    merge_m: float = 80.0,
) -> list[Bend]:
    """Doglegs ahead of `start`, nearest first.

    The line is simplified first to drop mapping wiggles. Turns in the same
    direction within `merge_m` of each other count as one bend (a curving
    hole), placed at their turn-weighted middle. Corners behind the start
    (e.g. between a back tee and the player's tee) are skipped.
    """
    pts = list(line.simplify(simplify_m, preserve_topology=False).coords)
    s0 = line.project(start)
    end = Point(line.coords[-1])

    turns: list[tuple[float, float]] = []  # (distance along the line, signed turn; + = left)
    for prev, v, nxt in zip(pts, pts[1:], pts[2:], strict=False):
        along = line.project(Point(v))
        if along <= s0 + 1.0:
            continue
        d1 = (v[0] - prev[0], v[1] - prev[1])
        d2 = (nxt[0] - v[0], nxt[1] - v[1])
        # Counter-clockwise turn in east/north coordinates = the hole goes left.
        turns.append((along, math.degrees(math.atan2(d1[0] * d2[1] - d1[1] * d2[0], d1[0] * d2[0] + d1[1] * d2[1]))))

    groups: list[list[tuple[float, float]]] = []
    for t in turns:
        g = groups[-1] if groups else None
        if g and (t[1] > 0) == (g[-1][1] > 0) and t[0] - g[-1][0] <= merge_m:
            g.append(t)
        else:
            groups.append([t])

    out: list[Bend] = []
    for g in groups:
        total = sum(t for _, t in g)
        if abs(total) < min_turn_deg:
            continue
        corner = line.interpolate(sum(a * abs(t) for a, t in g) / sum(abs(t) for _, t in g))
        out.append(Bend(
            direction="left" if total > 0 else "right",
            turn_deg=round(abs(total), 1),
            from_start_yards=_yd(start.distance(corner)),
            corner_to_green_yards=_yd(corner.distance(end)),
        ))
    return out


# ---- position on the hole --------------------------------------------------

class PositionOnHole(BaseModel):
    along_hole_yards: float  # from the start of the hole line
    to_green_center_yards: float  # straight line, like a GPS/rangefinder
    to_pin_yards: float
    offset_yards: float  # signed, + right of the hole line
    side: Literal["left", "right", "on_line"]


def locate(hole: Hole, pos: Point, on_line_tolerance_yards: float = 3.0) -> PositionOnHole:
    s = hole.line.project(pos)
    tx, ty = _tangent(hole.line, s)
    on = hole.line.interpolate(s)
    offset_m = (pos.x - on.x) * ty - (pos.y - on.y) * tx
    off = _yd(offset_m)
    side: Literal["left", "right", "on_line"] = (
        "on_line" if abs(off) <= on_line_tolerance_yards else ("right" if off > 0 else "left")
    )
    return PositionOnHole(
        along_hole_yards=_yd(s),
        to_green_center_yards=_yd(pos.distance(hole.green_center)),
        to_pin_yards=_yd(pos.distance(hole.pin)),
        offset_yards=off,
        side=side,
    )


def point_yards_out(
    hole: Hole,
    yards: float,
    offset_yards: float = 0.0,
    reference: Literal["green_center", "pin"] = "green_center",
) -> Point:
    """Resolve '150 out' to a point on the hole line.

    Walks back along the (possibly doglegged) hole line until the STRAIGHT-LINE
    distance to the reference equals `yards`, which matches what a sprinkler-head
    or GPS number means. offset_yards moves the point sideways (+ right).
    """
    target = hole.green_center if reference == "green_center" else hole.pin
    want = yards * M_PER_YD
    hi = hole.line.project(target)  # distance at the target
    if hole.line.interpolate(0).distance(target) < want:
        raise ValueError(
            f"hole {hole.ref}: the tee end is only {_yd(hole.line.interpolate(0).distance(target))} yd "
            f"from the {reference}, so {yards} yd out is off the hole"
        )
    # Coarse 1 m walk back to bracket, then bisect.
    s = hi
    while s > 0 and hole.line.interpolate(s).distance(target) < want:
        s -= 1.0
    lo, hi = max(s, 0.0), min(s + 1.0, hi)
    for _ in range(30):
        mid = (lo + hi) / 2
        if hole.line.interpolate(mid).distance(target) < want:
            hi = mid
        else:
            lo = mid
    p = hole.line.interpolate(lo)
    if offset_yards:
        tx, ty = _tangent(hole.line, lo)
        o = offset_yards * M_PER_YD
        p = Point(p.x + ty * o, p.y - tx * o)
    return p


# ---- distances to the green ------------------------------------------------

class GreenDistances(BaseModel):
    front_yards: float  # where the line from ball to target enters the green
    back_yards: float  # where it exits
    center_yards: float
    pin_yards: float
    target: Literal["pin", "green_center"]


def distances_to_green(hole: Hole, pos: Point, target: Literal["pin", "green_center"] = "pin") -> GreenDistances:
    if hole.green is None:
        raise ValueError(f"hole {hole.ref} has no green mapped")
    tgt = hole.pin if target == "pin" else hole.green_center
    frame = _Frame(pos, tgt)
    ray = LineString([frame.point(0.0), frame.point(frame.dist + 200.0)])
    cut = ray.intersection(hole.green.geom)
    if cut.is_empty:  # target off the green (bad pin override?): aim at the centre instead
        frame = _Frame(pos, hole.green_center)
        ray = LineString([frame.point(0.0), frame.point(frame.dist + 200.0)])
        cut = ray.intersection(hole.green.geom)
    alongs = frame.along(shapely.get_coordinates(cut))
    return GreenDistances(
        front_yards=_yd(float(alongs.min())),
        back_yards=_yd(float(alongs.max())),
        center_yards=_yd(pos.distance(hole.green_center)),
        pin_yards=_yd(pos.distance(hole.pin)),
        target=target,
    )


# ---- hazards in play -------------------------------------------------------

class HazardInPlay(BaseModel):
    osm_id: str
    kind: str
    name: str | None
    penalty_area_color: Literal["red", "yellow"] | None  # from OSM tags; verify on course
    side: Literal["left", "right", "crosses"]
    front_yards: float  # first point of the hazard along the shot line
    back_yards: float  # last point (carry needed to clear a crossing hazard)
    nearest_lateral_yards: float  # 0 if it crosses the line


def hazards_in_play(
    hole: Hole,
    pos: Point,
    target: Point | None = None,
    corridor_half_width_yards: float = 40.0,
    beyond_target_yards: float = 30.0,
    max_yards: float | None = None,
) -> list[HazardInPlay]:
    """Hazards inside a rectangle running from the ball toward the target.

    The default target is the pin. For tee shots on doglegs, pass the intended
    landing area as the target instead.
    """
    tgt = target or hole.pin
    frame = _Frame(pos, tgt)
    length = frame.dist + beyond_target_yards * M_PER_YD
    if max_yards is not None:
        length = min(length, max_yards * M_PER_YD)
    w = corridor_half_width_yards * M_PER_YD
    rect = Polygon([frame.point(0, -w), frame.point(length, -w), frame.point(length, w), frame.point(0, w)])

    out: list[HazardInPlay] = []
    for hz in hole.hazards:
        clip = hz.geom.intersection(rect)
        if clip.is_empty:
            continue
        pts = shapely.get_coordinates(clip)
        al, lat = frame.along(pts), frame.lateral(pts)
        if lat.min() > 0:
            side: Literal["left", "right", "crosses"] = "right"
            nearest = float(lat.min())
        elif lat.max() < 0:
            side, nearest = "left", float(-lat.max())
        else:
            side, nearest = "crosses", 0.0
        out.append(
            HazardInPlay(
                osm_id=hz.osm_id,
                kind=hz.kind.value,
                name=hz.name,
                penalty_area_color=hz.penalty_area_color,
                side=side,
                front_yards=_yd(float(al.min())),
                back_yards=_yd(float(al.max())),
                nearest_lateral_yards=_yd(nearest),
            )
        )
    return sorted(out, key=lambda h: h.front_yards)
