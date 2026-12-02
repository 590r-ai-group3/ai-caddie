"""The caddie's tools: deterministic course, conditions and plays-like math.

The model never computes a distance itself. It calls these, and they return
JSON numbers (yards, feet, mph) plus notes on anything uncertain. Positions
come only from the golfer (yards out on a hole, or GPS lat/lon), never from
the model guessing.
"""
from __future__ import annotations

import json
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

import httpx
from shapely.geometry import Point

from ..conditions import Weather
from ..conditions.physics import RHO_SEA_LEVEL_STD
from ..course.models import Course, Hole
from ..course.plays_like import shot_plays_like
from ..course.queries import (
    bends,
    distances_to_green,
    hazards_in_play,
    locate,
    point_yards_out,
    tee_position,
)
from ..course.strategy import AimWind, StrategyConfig, best_aim
from ..elevation import ElevationService, ElevationUnavailable
from ..player import PlayerProfile
from ..plays_like import PlaysLikeConfig, club_launch
from ..tracing import span

WEATHER_MAX_AGE_S = 30 * 60
WEATHER_STALE_OK_S = 3 * 60 * 60  # if a refresh fails, keep using a reading up to this old
HAZARD_BEYOND_YARDS = 30.0  # look this far past the shot's reach for trouble
TEE_BOX_M = 15.0  # a ball this close to one of the hole's tee boxes is a tee shot


@dataclass
class CaddieContext:
    course: Course
    player: PlayerProfile
    weather_source: Callable[[], Weather]  # e.g. lambda: OpenMeteoWeather().current(lat, lon)
    elevation: ElevationService
    config: PlaysLikeConfig = field(default_factory=PlaysLikeConfig)
    clock: Callable[[], float] = time.monotonic
    _weather: Weather | None = None
    _weather_at: float = 0.0
    weather_note: str | None = None  # set when an old reading is being used because a refresh failed
    _weather_lock: threading.Lock = field(default_factory=threading.Lock)

    def weather(self, refresh: bool = False) -> Weather:
        # One fetch at a time: simultaneous requests (the web UI) would otherwise all fetch at once
        # and get rate-limited.
        with self._weather_lock:
            if refresh or self._weather is None or self.clock() - self._weather_at > WEATHER_MAX_AGE_S:
                try:
                    self._weather, self._weather_at = self.weather_source(), self.clock()
                    self.weather_note = None
                except httpx.HTTPError as err:
                    age = self.clock() - self._weather_at
                    if self._weather is None or age > WEATHER_STALE_OK_S:
                        raise WeatherUnavailable(f"weather service unavailable ({err}); try again in a minute") from err
                    self.weather_note = (f"weather refresh failed, using the reading from {age / 60:.0f} min ago "
                                         f"({self._weather.time})")
            return self._weather


class WeatherUnavailable(RuntimeError):
    pass


def _nullable(t: str, description: str) -> dict[str, Any]:
    return {"anyOf": [{"type": t}, {"type": "null"}], "description": description}


def _schema(props: dict[str, Any]) -> dict[str, Any]:
    return {"type": "object", "properties": props, "required": list(props), "additionalProperties": False}


HOLE = {"type": "string", "description": "Hole number as on the scorecard, e.g. \"7\"."}

TOOLS: list[dict[str, Any]] = [
    {
        "name": "hole_overview",
        "description": (
            "Layout of one hole from the player's tee: par, card and measured yardage, elevation change "
            "tee to green, doglegs (direction, how sharp, distance from the tee to the corner; empty if "
            "straight), and hazards within reach of the player's longest club. Use it to plan a hole "
            "or a tee shot."
        ),
        "input_schema": _schema({"hole": HOLE}),
    },
    {
        "name": "shot",
        "description": (
            "Full numbers for one shot: actual and plays-like distance (elevation, wind, air) with the "
            "breakdown, suggested club with neighbours and margin, crosswind, front/centre/back of the "
            "green, and hazards along the line. Position: the tee (all position fields null), or "
            "yards_out from the pin plus offset_yards (+ right, - left of the hole line), or the "
            "golfer's GPS lat/lon. Only use positions the golfer gave you. Pass club to evaluate a "
            "specific club instead of the suggested one. Off the tee, Driver is never suggested (a tee "
            "club); don't recommend it from the fairway unless the golfer asks about it."
        ),
        "input_schema": _schema({
            "hole": HOLE,
            "yards_out": _nullable("number", "Golfer-stated distance to the pin, in yards."),
            "offset_yards": _nullable("number", "Yards right (+) or left (-) of the hole line; null = on it."),
            "lat": _nullable("number", "GPS latitude from the golfer's device."),
            "lon": _nullable("number", "GPS longitude from the golfer's device."),
            "club": _nullable("string", "Club name from the bag, to evaluate instead of choosing."),
        }),
    },
    {
        "name": "aim",
        "description": (
            "Where to aim, from the player's miss pattern and the mapped hazards: the target with the "
            "lowest expected stroke cost (approach: a spot on the green; tee/lay-up: a club and landing "
            "spot), its plays-like distance and club, the chance of each outcome (green/fairway/rough/"
            "bunker/water), and how it compares with aiming straight at the pin or down the line. Same "
            "position fields as shot."
        ),
        "input_schema": _schema({
            "hole": HOLE,
            "yards_out": _nullable("number", "Golfer-stated distance to the pin, in yards."),
            "offset_yards": _nullable("number", "Yards right (+) or left (-) of the hole line; null = on it."),
            "lat": _nullable("number", "GPS latitude from the golfer's device."),
            "lon": _nullable("number", "GPS longitude from the golfer's device."),
        }),
    },
    {
        "name": "bag",
        "description": "The player's clubs (carry, total, apex, dispersion), tee set, and gaps in the profile.",
        "input_schema": _schema({}),
    },
    {
        "name": "conditions",
        "description": "Current weather at the course: temperature, humidity, pressure, wind speed/gusts/direction.",
        "input_schema": _schema({"refresh": {"type": "boolean", "description": "Fetch fresh weather now."}}),
    },
]


def _hole(ctx: CaddieContext, ref: str) -> Hole:
    try:
        return ctx.course.hole(str(ref))
    except (KeyError, LookupError):
        raise LookupError(f"no hole {ref!r} (holes: {', '.join(ctx.course.holes)})") from None


def _position(ctx: CaddieContext, hole: Hole, args: dict[str, Any]) -> tuple[Point | None, str]:
    lat, lon, out = args.get("lat"), args.get("lon"), args.get("yards_out")
    if (lat is None) != (lon is None):
        raise ValueError("give both lat and lon, or neither")
    if lat is not None:
        return Point(*ctx.course.projector.to_local(lat, lon)), "gps"
    if out is not None:
        return point_yards_out(hole, out, args.get("offset_yards") or 0.0, reference="pin"), "yards_out"
    if args.get("offset_yards"):
        raise ValueError("offset_yards needs yards_out")
    return None, "tee"


def _on_tee(hole: Hole, ball: Point | None) -> bool:
    if ball is None:
        return True
    return (any(t.geom.distance(ball) <= TEE_BOX_M for t in hole.tees)
            or any(p.distance(ball) <= TEE_BOX_M for p in hole.tee_set_points.values()))


def shot_bag(player: PlayerProfile, hole: Hole, ball: Point | None) -> tuple[PlayerProfile, str | None]:
    """The clubs to choose from for this shot. Driver is a tee club: off the tee it's left out
    (unless it's the only club), since a driver off the deck is a low-percentage shot that the
    distance and dispersion numbers, all measured off a tee, don't capture."""
    if _on_tee(hole, ball):
        return player, None
    from ..lie import club_kind

    keep = [c for c in player.clubs if club_kind(c.name)[0] != "driver"]
    if not keep or len(keep) == len(player.clubs):
        return player, None
    gone = ", ".join(c.name for c in player.clubs if c not in keep)
    return player.model_copy(update={"clubs": keep}), f"{gone} left out: the ball isn't on a tee"


def hole_overview(ctx: CaddieContext, hole: str) -> dict[str, Any]:
    h = _hole(ctx, hole)
    tee_set = ctx.player.tee_set
    tee = tee_position(h, tee_set)
    card = h.quality.scorecard_yards.get(tee_set) if tee_set else None
    reach = max((c.total_yards or c.carry_yards for c in ctx.player.clubs), default=250.0) + HAZARD_BEYOND_YARDS
    s, g = ctx.elevation.samples([ctx.course.projector.to_latlon(p.x, p.y) for p in (tee, h.green_center)])
    green = distances_to_green(h, tee) if h.green is not None else None
    return {
        "hole": h.ref,
        "par": h.par,
        "handicap": h.handicap,
        "tee_set": tee_set,
        "card_yards": card,
        "to_pin_yards": round(tee.distance(h.pin) / 0.9144, 1),
        "hole_line_yards": h.quality.line_length_yards,
        "green": green.model_dump() if green else None,
        "elevation_tee_to_green_ft": round((g.elevation_m - s.elevation_m) / 0.3048, 1),
        "elevation_source": f"{s.source} ~{s.resolution_m or '?'} m",
        "doglegs": [b.model_dump() for b in bends(h.line, tee)],  # empty = straight
        "hazards_from_tee": [z.model_dump() for z in hazards_in_play(h, tee, max_yards=reach)],
        "hazard_search_yards": round(reach),
        "data_warnings": h.quality.warnings,
    }


def shot(ctx: CaddieContext, hole: str, yards_out=None, offset_yards=None, lat=None, lon=None, club=None) -> dict[str, Any]:
    h = _hole(ctx, hole)
    args = {"yards_out": yards_out, "offset_yards": offset_yards, "lat": lat, "lon": lon}
    ball, how = _position(ctx, h, args)
    # A club the golfer names is evaluated as asked; otherwise choose from this shot's bag.
    player, bag_note = (ctx.player, None) if club else shot_bag(ctx.player, h, ball)
    c = player.club(club) if club else None
    r = shot_plays_like(ctx.course, h, player, ctx.weather(), ctx.elevation, ball=ball, club=c, config=ctx.config)
    pos = ball if ball is not None else tee_position(h, player.tee_set)
    chosen = player.club(r.club.club)
    reach = (chosen.total_yards or chosen.carry_yards) + HAZARD_BEYOND_YARDS
    notes = list(r.notes) + ([bag_note] if bag_note else [])
    if r.club.out_of_range:
        notes.append("the pin is out of reach in one shot: plan to a landing area or lay-up distance")
    if ctx.weather_note:
        notes.append(ctx.weather_note)
    if chosen.side_sd_yards is None:
        notes.append(f"no dispersion data for {chosen.name}: don't claim how wide the misses are")
    return {
        "hole": h.ref,
        "par": h.par,
        "position": how,
        "where": locate(h, pos).model_dump(),
        "plays_like": r.plays_like.model_dump(),
        "club": r.club.model_dump(),
        "club_detail": chosen.model_dump(exclude={"name"}),
        "crosswind_mph": r.crosswind_mph,
        "green": distances_to_green(h, pos).model_dump() if h.green is not None else None,
        "hazards": [z.model_dump() for z in hazards_in_play(h, pos, max_yards=reach)],
        "air_density_ratio_to_sea_level": r.conditions.air.ratio_to_sea_level_std,
        "weather_time": r.conditions.weather_time,
        "notes": notes,
    }


def aim(ctx: CaddieContext, hole: str, yards_out=None, offset_yards=None, lat=None, lon=None,
        miss_weight: float = 1.0) -> dict[str, Any]:
    """`miss_weight` > 1: a cautious target (see StrategyConfig.miss_weight); the sequential caddie's
    "play safer" uses it. Not in the agent's tool schema."""
    h = _hole(ctx, hole)
    ball, how = _position(ctx, h, {"yards_out": yards_out, "offset_yards": offset_yards, "lat": lat, "lon": lon})
    player, bag_note = shot_bag(ctx.player, h, ball)
    start = ball if ball is not None else tee_position(h, player.tee_set)
    wx = ctx.weather()
    to_pin = shot_plays_like(ctx.course, h, player, wx, ctx.elevation, ball=ball, config=ctx.config)
    p = to_pin.plays_like
    scale = p.actual_yards / p.plays_like_yards if p.plays_like_yards > 0 else 1.0
    approach = None if to_pin.club.out_of_range else player.club(to_pin.club.club)
    w = to_pin.conditions.wind
    launches = None
    if (ctx.config or PlaysLikeConfig()).model == "flight":
        ref = player.carries_measured.density().density_kg_m3 if player.carries_measured else RHO_SEA_LEVEL_STD
        launches = {c.name: cl[0] for c in player.clubs if (cl := club_launch(c, ref)) is not None}
    wind = AimWind(from_deg=w.wind_from_deg, speed_10m_ms=w.speed_10m_ms, alpha=w.alpha,
                   density_kg_m3=to_pin.conditions.air.density_kg_m3, launches=launches)
    a = best_aim(ctx.course, h, player, start, distance_scale=scale, approach_club=approach, wind=wind,
                 config=StrategyConfig(miss_weight=miss_weight))
    target = Point(*ctx.course.projector.to_local(a.aim_lat, a.aim_lon))
    extra: list[str] = []
    if a.mode == "approach":
        # The aim is on the green, a few yards from the pin: reuse the pin's (already fetched)
        # height rather than waiting on a new elevation lookup. Greens rarely change more than a
        # foot or two over that distance, i.e. under a yard of plays-like.
        pin_elev = ctx.elevation.sample(*ctx.course.projector.to_latlon(h.pin.x, h.pin.y)).elevation_m
        r = shot_plays_like(ctx.course, h, player, wx, ctx.elevation, ball=ball, target=target,
                            config=ctx.config, target_elevation_m=pin_elev)
        if (a.aim_offset_from_pin_yards or 0) >= 2:
            extra.append(f"elevation at the aim point taken from the pin ({a.aim_offset_from_pin_yards:.0f} yd away)")
    else:
        r = shot_plays_like(ctx.course, h, player, wx, ctx.elevation, ball=ball, target=target,
                            club=player.club(a.club), config=ctx.config)
    notes = list(a.notes) + list(r.notes) + extra + ([ctx.weather_note] if ctx.weather_note else [])
    if bag_note:
        notes.append(bag_note)
    if a.mode == "approach" and r.club.club != a.club:
        notes.append(f"club re-picked for the aim point: {r.club.club} (pin distance suggested {a.club})")
    return {
        "hole": h.ref,
        "par": h.par,
        "position": how,
        "aim": a.model_dump(exclude={"notes", "ellipse_1sd", "ellipse_2sd"}),
        "plays_like_to_aim": r.plays_like.model_dump(),
        "club": r.club.model_dump(),
        "crosswind_mph": r.crosswind_mph,
        "notes": notes,
        "_ellipses": {"1sd": a.ellipse_1sd, "2sd": a.ellipse_2sd},
    }


def bag(ctx: CaddieContext) -> dict[str, Any]:
    p = ctx.player
    return {
        "name": p.name,
        "tee_set": p.tee_set,
        "carries_measured": p.carries_measured.model_dump() if p.carries_measured else None,
        "clubs": [c.model_dump() for c in p.clubs],
        "profile_gaps": p.warnings(),
    }


def conditions(ctx: CaddieContext, refresh: bool = False) -> dict[str, Any]:
    w = ctx.weather(refresh)
    d = w.model_dump()
    d["wind_speed_10m_mph"] = round(w.wind_speed_10m_ms * 2.2369, 1)
    d["wind_gusts_10m_mph"] = round(w.wind_gusts_10m_ms * 2.2369, 1) if w.wind_gusts_10m_ms is not None else None
    d["note"] = "wind_from_deg is the TRUE bearing the wind blows from; per-shot head/cross comes from the shot tool"
    return d


_HANDLERS: dict[str, Callable[..., dict[str, Any]]] = {
    "hole_overview": hole_overview, "shot": shot, "aim": aim, "bag": bag, "conditions": conditions,
}


def run_tool(ctx: CaddieContext, name: str, args: dict[str, Any]) -> tuple[str, bool]:
    """Execute a tool call. Returns (JSON text, is_error). Bad input comes back as an error the model can read."""
    with span(name, "tool", inputs=args) as run:
        out, is_error = _run_tool(ctx, name, args)
        if run is not None:
            run.end(outputs={"output": out, "is_error": is_error}, error=out if is_error else None)
        return out, is_error


def _run_tool(ctx: CaddieContext, name: str, args: dict[str, Any]) -> tuple[str, bool]:
    fn = _HANDLERS.get(name)
    if fn is None:
        return json.dumps({"error": f"unknown tool {name!r}"}), True
    try:
        return json.dumps(fn(ctx, **args), default=str), False
    except (LookupError, ValueError, TypeError) as err:
        return json.dumps({"error": str(err)}), True
    except (WeatherUnavailable, ElevationUnavailable) as err:
        return json.dumps({"error": str(err)}), True
    except httpx.HTTPError as err:
        return json.dumps({"error": f"a data service failed ({type(err).__name__}: {err}); try again"}), True
