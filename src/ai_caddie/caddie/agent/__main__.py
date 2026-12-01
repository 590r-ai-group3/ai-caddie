"""Talk to the caddie.

    export ANTHROPIC_API_KEY=...        # or `ant auth login`
    uv run python -m ai_caddie.caddie.agent --name "Cedar Hills Golf Club, Cedar Hills, Utah" \\
        --overrides data/courses/cedar-hills-ut.yaml --player data/players/me.yaml

Then ask things like "what's the play off 3?" or "I'm 160 out on 4, a bit left".
Commands: /tools (show the tool calls so far), /quit.
"""
from __future__ import annotations

import argparse


def main(argv: list[str] | None = None) -> None:
    import anthropic

    from ..conditions import OpenMeteoWeather
    from ..course.cache import OsmCache
    from ..course.hole_builder import build_course
    from ..course.models import CourseOverrides
    from ..course.overpass import (
        build_query,
        fetch,
        geocode,
        parse_elements,
        select_course,
    )
    from ..elevation import ElevationService
    from ..player import PlayerProfile
    from .session import MODEL, CaddieError, CaddieSession
    from .tools import CaddieContext

    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--name")
    ap.add_argument("--lat", type=float)
    ap.add_argument("--lon", type=float)
    ap.add_argument("--radius", type=int, default=1500)
    ap.add_argument("--overrides")
    ap.add_argument("--sub-course")
    ap.add_argument("--player", required=True)
    ap.add_argument("--model", default=MODEL)
    ap.add_argument("--effort", default="medium", choices=["low", "medium", "high", "xhigh", "max"])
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
    player = PlayerProfile.from_yaml(args.player)
    wx = OpenMeteoWeather()
    ctx = CaddieContext(course, player, lambda: wx.current(args.lat, args.lon), ElevationService())
    session = CaddieSession(anthropic.Anthropic(), ctx, model=args.model, effort=args.effort)

    print(f"Caddie ready: {course.name}, {player.name} on the {player.tee_set or 'default'} tees. /quit to stop.")
    for gap in player.warnings():
        print(f"  (profile: {gap})")
    while True:
        try:
            text = input("\nyou> ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            break
        if not text:
            continue
        if text in {"/quit", "/q", "/exit"}:
            break
        if text == "/tools":
            for n, a, err in session.tool_log:
                print(f"  {n}({a}){'  ERROR' if err else ''}")
            continue
        try:
            print(f"\ncaddie> {session.ask(text)}")
        except CaddieError as err:
            print(f"\ncaddie> ({err})")
        except anthropic.AuthenticationError:
            print("No valid Anthropic credentials: set ANTHROPIC_API_KEY or run `ant auth login`.")
            break
        except anthropic.RateLimitError:
            print("(rate limited; try again in a moment)")
        except anthropic.APIConnectionError:
            print("(couldn't reach the API; check the connection)")
        except anthropic.APIStatusError as err:
            print(f"(API error {err.status_code}: {err.message})")


if __name__ == "__main__":
    main()
