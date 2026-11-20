"""Elevation on a hole: tee (or ball), green centre and pin, and the change between them.

    uv run python -m ai_caddie.caddie.course.elevation --name "Cedar Hills Golf Club, Cedar Hills, Utah" \\
        --overrides data/courses/cedar-hills-ut.yaml --player data/players/me.yaml

Sign convention: a positive change means the target is HIGHER than the ball (uphill).
"""
from __future__ import annotations

import argparse
from typing import Literal

from pydantic import BaseModel
from shapely.geometry import Point

from ..elevation import ElevationService, ElevationSource
from .models import Course, Hole
from .queries import tee_position

M_PER_FT = 0.3048
# Below this DEM cell size, point-to-point differences on a golf hole are trustworthy.
RELIABLE_RESOLUTION_M = 10.0


class HoleElevation(BaseModel):
    hole: str
    start: Literal["tee", "ball"]
    tee_set: str | None
    start_m: float
    green_center_m: float
    pin_m: float
    to_green_center_ft: float  # + uphill
    to_pin_ft: float  # + uphill
    source: ElevationSource
    resolution_m: float | None
    reliable: bool  # False on a coarse DEM: don't feed the difference into plays-like
    note: str | None = None


def hole_elevation(
    course: Course,
    hole: Hole,
    svc: ElevationService,
    tee_set: str | None = None,
    ball: Point | None = None,
) -> HoleElevation:
    start = ball if ball is not None else tee_position(hole, tee_set)
    pts = [start, hole.green_center, hole.pin]
    s, g, p = svc.samples([course.projector.to_latlon(pt.x, pt.y) for pt in pts])
    res = s.resolution_m
    reliable = res is not None and res <= RELIABLE_RESOLUTION_M
    return HoleElevation(
        hole=hole.ref,
        start="ball" if ball is not None else "tee",
        tee_set=tee_set if ball is None else None,
        start_m=round(s.elevation_m, 2),
        green_center_m=round(g.elevation_m, 2),
        pin_m=round(p.elevation_m, 2),
        to_green_center_ft=round((g.elevation_m - s.elevation_m) / M_PER_FT, 1),
        to_pin_ft=round((p.elevation_m - s.elevation_m) / M_PER_FT, 1),
        source=s.source,
        resolution_m=res,
        reliable=reliable,
        note=None if reliable else f"{s.source} DEM is ~{res or '?'} m; ball-to-green differences are unreliable",
    )


def main(argv: list[str] | None = None) -> None:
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
    ap.add_argument("--player", help="player profile YAML (supplies the tee set)")
    ap.add_argument("--tee-set", help="start each hole from this set's tee; overrides the profile")
    ap.add_argument("--holes", help="comma-separated hole refs (default: all)")
    ap.add_argument("--cache-dir", default="data/processed/osm")
    args = ap.parse_args(argv)
    if args.player and not args.tee_set:
        from ..player import PlayerProfile

        args.tee_set = PlayerProfile.from_yaml(args.player).tee_set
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
    svc = ElevationService()
    refs = args.holes.split(",") if args.holes else list(course.holes)
    print(f"{course.name} (tee set: {args.tee_set or 'hole-line start'})")
    print(f"{'Hole':>4} {'Tee m':>8} {'Green m':>8} {'To green ft':>11} {'To pin ft':>9}  source")
    for ref in refs:
        try:
            e = hole_elevation(course, course.hole(ref), svc, tee_set=args.tee_set)
        except LookupError as err:
            print(f"{ref:>4}  {err}")
            continue
        src = f"{e.source} {e.resolution_m:g} m" if e.resolution_m else e.source
        print(f"{ref:>4} {e.start_m:>8.1f} {e.green_center_m:>8.1f} {e.to_green_center_ft:>+11.0f} {e.to_pin_ft:>+9.0f}  "
              f"{src}{'' if e.reliable else '  (UNRELIABLE)'}")


if __name__ == "__main__":
    main()
