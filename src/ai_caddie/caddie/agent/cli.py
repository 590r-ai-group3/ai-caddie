"""Run one caddie tool from the shell and print its JSON (what the /caddie command uses).

    uv run python -m ai_caddie.caddie.agent.cli shot --hole 4 --yards-out 160 --offset -8
    uv run python -m ai_caddie.caddie.agent.cli hole_overview --hole 3
    uv run python -m ai_caddie.caddie.agent.cli bag
    uv run python -m ai_caddie.caddie.agent.cli conditions

Course and player come from data/caddie.yaml (override with --config).
Exit status 2 means the tool rejected the input; the JSON says why.
"""
from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

import yaml

from ..tracing import adopt_parent
from .tools import CaddieContext, run_tool


def build_from_config(config_path: str | Path):
    """The course described by the caddie config: cached OSM data + overrides + traced features."""
    from ..course.cache import OsmCache
    from ..course.hole_builder import build_course
    from ..course.models import CourseOverrides, load_features
    from ..course.overpass import build_query, fetch, parse_elements, select_course

    c = yaml.safe_load(Path(config_path).read_text())["course"]
    lat, lon = c["lat"], c["lon"]
    raw, name = select_course(parse_elements(fetch(build_query(lat, lon, 1500), OsmCache("data/processed/osm"))), lat, lon)
    ovr = CourseOverrides.from_yaml(c["overrides"]) if c.get("overrides") else CourseOverrides()
    if c.get("features"):
        ovr.features = [*ovr.features, *load_features(c["features"])]
    return build_course(raw, ovr, name=name, sub_course=c.get("sub_course"))


def load_context(config_path: str | Path, grid: bool = True) -> CaddieContext:
    """Course, player, weather and elevation from the caddie config.

    grid: put the pre-fetched course elevation grid first (downloaded on first use if missing).
    """
    from ..conditions import OpenMeteoWeather
    from ..elevation import ElevationService
    from ..elevation.grid import course_grid
    from ..elevation.providers import OpenMeteo, Usgs3dep
    from ..player import PlayerProfile

    cfg = yaml.safe_load(Path(config_path).read_text())
    lat, lon = cfg["course"]["lat"], cfg["course"]["lon"]
    course = build_from_config(config_path)
    wx = OpenMeteoWeather()
    providers = ([course_grid(course, config_path)] if grid else []) + [Usgs3dep(), OpenMeteo()]
    player = PlayerProfile.from_yaml(cfg["player"])
    if cfg.get("tee_set"):  # a course whose card lacks the player's usual set (e.g. Augusta: masters only)
        player = player.model_copy(update={"tee_set": str(cfg["tee_set"]).lower()})
    return CaddieContext(course, player, lambda: wx.current(lat, lon), ElevationService(providers))


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("tool", choices=["shot", "aim", "hole_overview", "bag", "conditions"])
    ap.add_argument("--hole")
    ap.add_argument("--yards-out", type=float, help="golfer-stated distance to the pin")
    ap.add_argument("--offset", type=float, help="yards right (+) / left (-) of the hole line")
    ap.add_argument("--lat", type=float)
    ap.add_argument("--lon", type=float)
    ap.add_argument("--club", help="evaluate this club instead of choosing one")
    ap.add_argument("--refresh", action="store_true", help="conditions: fetch fresh weather")
    ap.add_argument("--config", default="data/caddie.yaml")
    a = ap.parse_args(argv)

    if a.tool in {"shot", "aim", "hole_overview"} and not a.hole:
        ap.error(f"{a.tool} needs --hole")
    args = {
        "shot": {"hole": a.hole, "yards_out": a.yards_out, "offset_yards": a.offset, "lat": a.lat, "lon": a.lon,
                 "club": a.club},
        "aim": {"hole": a.hole, "yards_out": a.yards_out, "offset_yards": a.offset, "lat": a.lat, "lon": a.lon},
        "hole_overview": {"hole": a.hole},
        "bag": {},
        "conditions": {"refresh": a.refresh},
    }[a.tool]
    ctx = load_context(a.config)
    if os.environ.get("CADDIE_FIXED_WEATHER"):  # set by the UI's --fixed-weather, so chat and map agree
        from ..compare.harness import frozen_weather

        frozen_weather(ctx, yaml.safe_load(Path(os.environ["CADDIE_FIXED_WEATHER"]).read_text())["weather"])
    with adopt_parent():  # under the Claude Code agent's turn in LangSmith, when traced
        out, is_error = run_tool(ctx, a.tool, args)
    if a.tool == "aim" and not is_error:  # map outlines are for the UI, not the conversation
        import json

        d = json.loads(out)
        d.pop("_ellipses", None)
        out = json.dumps(d)
    print(out)
    sys.exit(2 if is_error else 0)


if __name__ == "__main__":
    main()
