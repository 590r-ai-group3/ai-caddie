"""Air and wind for a shot on a hole.

    uv run python -m ai_caddie.caddie.course.conditions --name "Cedar Hills Golf Club, Cedar Hills, Utah" \\
        --overrides data/courses/cedar-hills-ut.yaml --player data/players/me.yaml [--clubs driver,7i] \\
        [--at 2026-11-20T09:00] [--holes 1,13]

Air density is evaluated at the ball's elevation (lidar where available), with
the model's surface pressure moved to that height. Wind is scaled from 10 m to
the shot's apex height.
"""
from __future__ import annotations

import argparse
from datetime import datetime
from typing import Literal

from pydantic import BaseModel
from shapely.geometry import Point

from ..conditions import (
    AirDensity,
    ShotWind,
    Weather,
    air_density,
    pressure_at_elevation,
    shot_wind,
)
from ..conditions.physics import WIND_ALPHA_OPEN
from ..elevation import ElevationService, ElevationSource
from ..player import Club
from .models import Course, Hole
from .queries import tee_position


class ShotConditions(BaseModel):
    hole: str
    start: Literal["tee", "ball"]
    club: str | None
    weather_time: str
    weather_kind: Literal["current", "forecast"]
    air: AirDensity
    wind: ShotWind
    elevation_source: ElevationSource


def shot_conditions(
    course: Course,
    hole: Hole,
    weather: Weather,
    elevation: ElevationService,
    apex_m: float | None = None,
    club: Club | None = None,
    tee_set: str | None = None,
    ball: Point | None = None,
    target: Point | None = None,
    alpha: float = WIND_ALPHA_OPEN,
) -> ShotConditions:
    """Conditions for one shot. Give the club (its apex scales the wind) or an explicit apex_m.

    `tee_set` is normally PlayerProfile.tee_set.
    """
    if (club is None) == (apex_m is None):
        raise ValueError("give exactly one of club or apex_m")
    if club is not None:
        if club.apex_m is None:
            raise ValueError(f"club {club.name!r} has no apex_ft in the player profile; wind needs it")
        apex_m = club.apex_m
    start = ball if ball is not None else tee_position(hole, tee_set)
    aim = target if target is not None else hole.pin
    elev = elevation.sample(*course.projector.to_latlon(start.x, start.y))
    p = pressure_at_elevation(
        weather.surface_pressure_hpa, weather.model_elevation_m, elev.elevation_m,
        weather.temperature_c, weather.relative_humidity_pct,
    )
    return ShotConditions(
        hole=hole.ref,
        start="ball" if ball is not None else "tee",
        club=club.name if club is not None else None,
        weather_time=weather.time,
        weather_kind=weather.kind,
        air=air_density(p, weather.temperature_c, weather.relative_humidity_pct, elev.elevation_m),
        wind=shot_wind(
            weather.wind_speed_10m_ms, weather.wind_from_deg, course.projector.true_bearing(start, aim),
            apex_m, weather.wind_gusts_10m_ms, alpha,
        ),
        elevation_source=elev.source,
    )


def main(argv: list[str] | None = None) -> None:
    from ..conditions import OpenMeteoWeather
    from ..player import PlayerProfile
    from .cache import OsmCache
    from .hole_builder import build_course
    from .models import CourseOverrides
    from .overpass import build_query, fetch, geocode, parse_elements, select_course

    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--name")
    ap.add_argument("--lat", type=float)
    ap.add_argument("--lon", type=float)
    ap.add_argument("--radius", type=int, default=1500)
    ap.add_argument("--overrides")
    ap.add_argument("--sub-course")
    ap.add_argument("--player", help="player profile YAML (supplies tee set and club apexes)")
    ap.add_argument("--tee-set", help="overrides the profile's tee set")
    ap.add_argument("--clubs", help="comma-separated clubs from the profile; wind at each club's apex")
    ap.add_argument("--holes", help="comma-separated hole refs (default: all)")
    ap.add_argument("--at", help="course-local tee time, e.g. 2026-11-20T09:00 (default: now)")
    ap.add_argument("--apex", default="10,20,30", help="apex heights in metres to show wind for")
    ap.add_argument("--cache-dir", default="data/processed/osm")
    args = ap.parse_args(argv)
    if args.lat is None or args.lon is None:
        if not args.name:
            ap.error("give --lat/--lon or --name")
        args.lat, args.lon = geocode(args.name)

    raw, name = select_course(
        parse_elements(fetch(build_query(args.lat, args.lon, args.radius), OsmCache(args.cache_dir))),
        args.lat, args.lon,
    )
    ovr = CourseOverrides.from_yaml(args.overrides) if args.overrides else None
    course = build_course(raw, ovr, name=name, sub_course=args.sub_course)
    wx_client = OpenMeteoWeather()
    wx = wx_client.at(args.lat, args.lon, datetime.fromisoformat(args.at)) if args.at else wx_client.current(args.lat, args.lon)
    player = PlayerProfile.from_yaml(args.player) if args.player else None
    tee_set = args.tee_set or (player.tee_set if player else None)
    if args.clubs:
        if player is None:
            ap.error("--clubs needs --player")
        shots = [(c.name, {"club": c}) for c in (player.club(n) for n in args.clubs.split(","))]
    else:
        shots = [(f"apex {float(a):g} m", {"apex_m": float(a)}) for a in args.apex.split(",")]
    elev = ElevationService()

    print(f"{course.name}: {wx.kind} weather for {wx.time} ({wx.timezone})")
    gust = f", gusts {wx.wind_gusts_10m_ms:.1f}" if wx.wind_gusts_10m_ms is not None else ""
    print(f"  {wx.temperature_c:.1f} C, RH {wx.relative_humidity_pct:.0f}%, {wx.surface_pressure_hpa:.1f} hPa at "
          f"{wx.model_elevation_m:.0f} m; wind {wx.wind_speed_10m_ms:.1f} m/s{gust} from {wx.wind_from_deg:.0f} deg")
    head = "  ".join(f"{label:>17}" for label, _ in shots)
    print(f"{'Hole':>4} {'Tee m':>7} {'Density':>8} {'vs std':>7} {'Bearing':>7}  {head}")
    print(f"{'':>40}" + "  ".join(f"{'head/cross mph':>17}" for _ in shots))
    for ref in (args.holes.split(",") if args.holes else list(course.holes)):
        try:
            rows = [shot_conditions(course, course.hole(ref), wx, elev, tee_set=tee_set, **kw) for _, kw in shots]
        except (LookupError, ValueError) as err:
            print(f"{ref:>4}  {err}")
            continue
        c = rows[0]
        winds = "  ".join(f"{r.wind.headwind_mph:>+8.1f}/{r.wind.crosswind_mph:>+7.1f}" for r in rows)
        print(f"{ref:>4} {c.air.elevation_m:>7.0f} {c.air.density_kg_m3:>8.3f} {c.air.ratio_to_sea_level_std:>7.3f} "
              f"{c.wind.shot_bearing_deg:>7.0f}  {winds}")
    print("Density in kg/m3; 'vs std' = ratio to sea-level standard air (1.225). Head + = into you; cross + = pushes right.")


if __name__ == "__main__":
    main()
