"""Plays-like distance and club for a shot on a hole.

    uv run python -m ai_caddie.caddie.course.plays_like --name "Cedar Hills Golf Club, Cedar Hills, Utah" \\
        --overrides data/courses/cedar-hills-ut.yaml --player data/players/me.yaml \\
        [--yards-out 150] [--at 2026-11-20T09:00] [--holes 3,5,8]

The club and the conditions depend on each other (wind is taken at the club's
apex), so the club is re-chosen until it stops changing.
"""
from __future__ import annotations

import argparse
import math
from datetime import datetime
from typing import Literal

from pydantic import BaseModel
from shapely.geometry import Point

from ..conditions import Weather
from ..conditions.physics import RHO_SEA_LEVEL_STD
from ..elevation import ElevationService
from ..player import Club, PlayerProfile
from ..plays_like import (
    ClubChoice,
    PlaysLike,
    PlaysLikeConfig,
    choose_club,
    club_launch,
    plays_like,
    plays_like_flight,
)
from .conditions import ShotConditions, shot_conditions
from .elevation import RELIABLE_RESOLUTION_M
from .models import Course, Hole
from .queries import M_PER_YD, tee_position

MAX_ITERATIONS = 4


class ShotPlaysLike(BaseModel):
    hole: str
    start: Literal["tee", "ball"]
    target: Literal["pin", "custom"]
    plays_like: PlaysLike
    club: ClubChoice
    crosswind_mph: float  # at the chosen club's apex; + pushes right
    conditions: ShotConditions
    notes: list[str]


def shot_plays_like(
    course: Course,
    hole: Hole,
    player: PlayerProfile,
    weather: Weather,
    elevation: ElevationService,
    ball: Point | None = None,
    target: Point | None = None,
    club: Club | None = None,
    config: PlaysLikeConfig | None = None,
    target_elevation_m: float | None = None,
) -> ShotPlaysLike:
    """Plays-like distance and club. Pass `club` to fix it instead of choosing one.

    target_elevation_m: use this for the target's height instead of looking it up (e.g. a
    nearby point that's already cached), to skip a slow elevation request.
    """
    notes: list[str] = []
    start = ball if ball is not None else tee_position(hole, player.tee_set)
    aim = target if target is not None else hole.pin
    actual = start.distance(aim) / M_PER_YD

    if target_elevation_m is None:
        s, t = elevation.samples([course.projector.to_latlon(p.x, p.y) for p in (start, aim)])
        target_elevation_m = t.elevation_m
    else:
        (s,) = elevation.samples([course.projector.to_latlon(start.x, start.y)])
    dh = target_elevation_m - s.elevation_m
    if s.resolution_m is None or s.resolution_m > RELIABLE_RESOLUTION_M:
        notes.append(f"elevation left out: {s.source} DEM is ~{s.resolution_m or '?'} m, too coarse for a slope")
        dh = 0.0

    if player.carries_measured is not None:
        ref = player.carries_measured.density().density_kg_m3
    else:
        ref = RHO_SEA_LEVEL_STD
        notes.append("profile has no carries_measured: assumed the carries are sea-level standard air")

    cfg = config or PlaysLikeConfig()
    flight_note: dict[str, str] = {}

    def run(c: Club) -> tuple[ShotConditions, PlaysLike]:
        cond = shot_conditions(course, hole, weather, elevation, club=c, tee_set=player.tee_set, ball=ball, target=aim)
        if cfg.model == "flight":
            launch = club_launch(c, ref)
            if launch is None:
                flight_note[c.name] = f"no launch data for {c.name}: plays-like from the rules, not the ball-flight model"
            else:
                w = cond.wind
                rel = math.radians(w.wind_from_deg - w.shot_bearing_deg)
                try:
                    pl = plays_like_flight(actual, dh, w.speed_10m_ms * math.cos(rel), -w.speed_10m_ms * math.sin(rel),
                                           cond.air.density_kg_m3, ref, launch[0], w.headwind_mph, w.alpha)
                    if launch[1] != "profile":
                        flight_note[c.name] = f"ball flight: {c.name} launch and spin from {launch[1]} (none in the profile)"
                    else:
                        flight_note.pop(c.name, None)
                    return cond, pl
                except ValueError as err:
                    flight_note[c.name] = f"ball-flight model failed for {c.name} ({err}): used the rules"
        return cond, plays_like(actual, dh, cond.wind.headwind_mph, cond.air.density_kg_m3, ref, c.land_angle_deg, cfg)

    if club is not None:
        cond, pl = run(club)
        choice = choose_club(player, pl.plays_like_yards)
        choice = ClubChoice(  # report the fixed club, with the matcher's neighbours for context
            club=club.name, carry_yards=club.carry_yards,
            margin_yards=round(club.carry_yards - pl.plays_like_yards, 1),
            shorter=choice.shorter, longer=choice.longer, out_of_range=choice.out_of_range,
        )
    else:
        c = player.club(choose_club(player, actual).club)
        for _ in range(MAX_ITERATIONS):
            cond, pl = run(c)
            choice = choose_club(player, pl.plays_like_yards)
            if choice.club == c.name:
                break
            c = player.club(choice.club)
        else:
            notes.append(f"club choice didn't settle between clubs; showing {c.name}")
            choice = choose_club(player, pl.plays_like_yards)

    shown = player.club(choice.club) if club is None else club
    if shown.name in flight_note:
        notes.append(flight_note[shown.name])
    return ShotPlaysLike(
        hole=hole.ref,
        start="ball" if ball is not None else "tee",
        target="custom" if target is not None else "pin",
        plays_like=pl,
        club=choice,
        crosswind_mph=cond.wind.crosswind_mph,
        conditions=cond,
        notes=notes,
    )


def main(argv: list[str] | None = None) -> None:
    from ..conditions import OpenMeteoWeather
    from .cache import OsmCache
    from .hole_builder import build_course
    from .models import CourseOverrides
    from .overpass import build_query, fetch, geocode, parse_elements, select_course
    from .queries import point_yards_out

    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--name")
    ap.add_argument("--lat", type=float)
    ap.add_argument("--lon", type=float)
    ap.add_argument("--radius", type=int, default=1500)
    ap.add_argument("--overrides")
    ap.add_argument("--sub-course")
    ap.add_argument("--player", required=True, help="player profile YAML")
    ap.add_argument("--tee-set", help="overrides the profile's tee set")
    ap.add_argument("--holes", help="comma-separated hole refs (default: all)")
    ap.add_argument("--yards-out", type=float, help="play from this far from the pin, on the hole line (default: tee)")
    ap.add_argument("--at", help="course-local tee time, e.g. 2026-11-20T09:00 (default: now)")
    ap.add_argument("--cache-dir", default="data/processed/osm")
    args = ap.parse_args(argv)
    if args.lat is None or args.lon is None:
        if not args.name:
            ap.error("give --lat/--lon or --name")
        args.lat, args.lon = geocode(args.name)

    player = PlayerProfile.from_yaml(args.player)
    if args.tee_set:
        player = player.model_copy(update={"tee_set": args.tee_set.lower()})
    raw, name = select_course(
        parse_elements(fetch(build_query(args.lat, args.lon, args.radius), OsmCache(args.cache_dir))),
        args.lat, args.lon,
    )
    ovr = CourseOverrides.from_yaml(args.overrides) if args.overrides else None
    course = build_course(raw, ovr, name=name, sub_course=args.sub_course)
    wx_client = OpenMeteoWeather()
    wx = wx_client.at(args.lat, args.lon, datetime.fromisoformat(args.at)) if args.at else wx_client.current(args.lat, args.lon)
    elev = ElevationService()

    start = f"{args.yards_out:g} yd out" if args.yards_out else f"{player.tee_set or 'hole-line'} tees"
    print(f"{course.name}, {player.name}, from {start}: {wx.kind} weather {wx.time}, "
          f"{wx.temperature_c:.0f} C, wind {wx.wind_speed_10m_ms * 2.237:.0f} mph from {wx.wind_from_deg:.0f} deg")
    print(f"{'Hole':>4} {'Actual':>6} {'Elev ft':>7} {'Head':>5} {'Elev':>5} {'Wind':>5} {'Air':>5} "
          f"{'Plays':>6}  {'Club':<7}{'Margin':>6} {'Cross':>6}")
    for ref in (args.holes.split(",") if args.holes else list(course.holes)):
        hole = course.hole(ref)
        try:
            ball = point_yards_out(hole, args.yards_out, reference="pin") if args.yards_out else None
            r = shot_plays_like(course, hole, player, wx, elev, ball=ball)
        except (LookupError, ValueError) as err:
            print(f"{ref:>4}  {err}")
            continue
        p, c = r.plays_like, r.club
        club = c.club + ("+" if c.out_of_range else "")
        print(f"{ref:>4} {p.actual_yards:>6.0f} {p.elevation_change_ft:>+7.0f} {p.headwind_mph:>+5.1f} "
              f"{p.elevation_yards:>+5.0f} {p.wind_yards:>+5.0f} {p.air_yards:>+5.0f} {p.plays_like_yards:>6.0f}  "
              f"{club:<7}{c.margin_yards:>+6.0f} {r.crosswind_mph:>+6.1f}" + (f"  ({'; '.join(r.notes)})" if r.notes else ""))
    print("Yards unless noted. Head + = into you (mph, at the club's apex); Cross + = pushes right.\n"
          "Margin = club carry - plays-like. '+' after a club: past your longest club.")


if __name__ == "__main__":
    main()
