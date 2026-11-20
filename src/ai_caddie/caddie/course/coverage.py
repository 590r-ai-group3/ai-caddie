"""How well is a course mapped? Run before trusting a course.

    uv run python -m ai_caddie.caddie.course.coverage --name "Cedar Hills Golf Club, Cedar Hills, Utah"
    uv run python -m ai_caddie.caddie.course.coverage --lat 40.41 --lon -111.75 --overrides data/courses/cedar-hills.yaml
"""
from __future__ import annotations

import argparse

from .cache import OsmCache
from .hole_builder import build_course
from .models import Course, CourseOverrides
from .overpass import build_query, fetch, geocode, parse_elements, select_course


def report(course: Course) -> str:
    head = f"{'Hole':>4} {'Par':>3} {'Line':>8} {'Len yd':>7} {'Tee yd':>6} {'Green':>5} {'Tees':>4} {'FW':>3} {'Bunk':>4} {'Water':>5} {'Trees':>5} {'Pin':>14}"
    rows = [f"Course: {course.name or '(unnamed)'}", head, "-" * len(head)]
    notes: list[str] = []
    for ref, h in course.holes.items():
        q = h.quality
        rows.append(
            f"{ref:>4} {q.par or '?':>3} {q.line_source:>8} {q.line_length_yards:>7.0f} "
            f"{(f'{q.tee_playing_yards[0]:.0f}' if q.tee_playing_yards else '-'):>6} "
            f"{'yes' if q.has_green else 'NO':>5} {q.n_tees:>4} {q.n_fairways:>3} {q.n_bunkers:>4} "
            f"{q.n_water:>5} {q.n_trees:>5} {q.pin_source:>14}"
        )
        notes += [f"  hole {ref}: {w}" for w in q.warnings]
    usable = sum(h.quality.usable for h in course.holes.values())
    rows.append(f"\n{usable}/{len(course.holes)} holes usable (have a hole line and a green).")
    if course.warnings:
        rows += ["Course warnings:"] + [f"  {w}" for w in course.warnings]
    if notes:
        rows += ["Hole warnings:"] + notes
    if course.unassigned:
        kinds: dict[str, int] = {}
        for f in course.unassigned:
            kinds[f.kind.value] = kinds.get(f.kind.value, 0) + 1
        rows.append("Unassigned features: " + ", ".join(f"{k} x{n}" for k, n in sorted(kinds.items())))
    return "\n".join(rows)


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--name", help="course name for Nominatim lookup")
    ap.add_argument("--lat", type=float)
    ap.add_argument("--lon", type=float)
    ap.add_argument("--radius", type=int, default=1500, help="metres around the point to look for the course")
    ap.add_argument("--overrides", help="YAML file of manual hole overrides")
    ap.add_argument("--sub-course", help="golf:course:name to build when the facility has several courses")
    ap.add_argument("--cache-dir", default="data/processed/osm")
    args = ap.parse_args(argv)

    if args.lat is None or args.lon is None:
        if not args.name:
            ap.error("give --lat/--lon or --name")
        args.lat, args.lon = geocode(args.name)
        print(f"Geocoded {args.name!r} -> {args.lat:.5f}, {args.lon:.5f}")

    data = fetch(build_query(args.lat, args.lon, args.radius), OsmCache(args.cache_dir))
    raw = parse_elements(data)
    print(f"Overpass returned {len(data.get('elements', []))} elements, {len(raw)} golf-relevant features")
    raw, course_name = select_course(raw, args.lat, args.lon)
    print(f"Selected {course_name or '(unnamed course)'}: {len(raw)} features")
    overrides = CourseOverrides.from_yaml(args.overrides) if args.overrides else None
    print(report(build_course(raw, overrides, name=course_name, sub_course=args.sub_course)))


if __name__ == "__main__":
    main()
