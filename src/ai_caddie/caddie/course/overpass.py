"""Fetch golf course features from OSM (Overpass) and parse them into Features.

Geometries returned here are in lon/lat (shapely's x, y). The hole builder
projects them to local metres.
"""
from __future__ import annotations

import time
from typing import Any

import httpx
from shapely import ops
from shapely.geometry import LineString, Point, Polygon
from shapely.geometry.base import BaseGeometry

from .cache import OsmCache
from .models import Feature, FeatureKind

OVERPASS_URL = "https://overpass-api.de/api/interpreter"
# Public instances tried in order. The main one often returns 502/504 under load.
OVERPASS_URLS = (
    OVERPASS_URL,
    "https://overpass.kumi.systems/api/interpreter",
    "https://overpass.private.coffee/api/interpreter",
)
_RETRYABLE_STATUS = {429, 502, 503, 504}
NOMINATIM_URL = "https://nominatim.openstreetmap.org/search"
USER_AGENT = "ai-caddie/0.1 (personal golf project)"

_GOLF_TAGS = {
    "hole": FeatureKind.HOLE,
    "tee": FeatureKind.TEE,
    "green": FeatureKind.GREEN,
    "fairway": FeatureKind.FAIRWAY,
    "rough": FeatureKind.ROUGH,
    "bunker": FeatureKind.BUNKER,
    "water_hazard": FeatureKind.WATER,  # pre-2019 tagging; yellow penalty area
    "lateral_water_hazard": FeatureKind.WATER,  # pre-2019 tagging; red penalty area
    "out_of_bounds": FeatureKind.OUT_OF_BOUNDS,
    # Practice ground is out of bounds at almost every course, and a ball there is never in play.
    # Without this the aim search sees the range as plain rough and will happily aim into it.
    "driving_range": FeatureKind.OUT_OF_BOUNDS,
    "cartpath": FeatureKind.CART_PATH,
    "path": FeatureKind.CART_PATH,
    "pin": FeatureKind.PIN,
}
_AREA_KINDS = {
    FeatureKind.COURSE, FeatureKind.TEE, FeatureKind.GREEN, FeatureKind.FAIRWAY,
    FeatureKind.ROUGH, FeatureKind.BUNKER, FeatureKind.WATER, FeatureKind.TREES,
    FeatureKind.OUT_OF_BOUNDS,
}


def build_query(lat: float, lon: float, radius_m: int = 1500) -> str:
    # Features are taken from inside the course polygon. Hazards that sit just
    # outside it (boundary OB, a lake the course wraps around) can be missed;
    # widen to a buffered bbox later if coverage reports show that happening.
    return f"""[out:json][timeout:90];
nwr["leisure"="golf_course"](around:{radius_m},{lat},{lon})->.c;
.c out geom;
.c map_to_area->.a;
(
  nwr(area.a)["golf"];
  nwr(area.a)["natural"~"^(water|wood|tree_row|scrub)$"];
  nwr(area.a)["landuse"="forest"];
);
out geom;"""


def geocode(name: str) -> tuple[float, float]:
    """Nominatim lookup. Policy: identify yourself, max 1 request/second."""
    resp = httpx.get(
        NOMINATIM_URL,
        params={"q": name, "format": "jsonv2", "limit": 1},
        headers={"User-Agent": USER_AGENT},
        timeout=30,
    )
    resp.raise_for_status()
    hits = resp.json()
    if not hits:
        raise LookupError(f"Nominatim found nothing for {name!r}")
    return float(hits[0]["lat"]), float(hits[0]["lon"])


def fetch(query: str, cache: OsmCache | None = None) -> dict[str, Any]:
    if cache is not None and (hit := cache.get(query)) is not None:
        return hit
    data = _post_with_fallback(query)
    if cache is not None:
        cache.put(query, data)
    return data


def _post_with_fallback(
    query: str, urls: tuple[str, ...] = OVERPASS_URLS, rounds: int = 2, backoff_s: float = 5.0
) -> dict[str, Any]:
    """POST to each Overpass instance in turn, retrying overload/network errors.

    Non-retryable HTTP errors (e.g. 400 for a bad query) are raised immediately.
    """
    errors: list[str] = []
    for attempt in range(rounds):
        if attempt:
            time.sleep(backoff_s * attempt)
        for url in urls:
            try:
                resp = httpx.post(
                    url, data={"data": query}, headers={"User-Agent": USER_AGENT}, timeout=120
                )
            except httpx.TransportError as e:
                errors.append(f"{url}: {type(e).__name__}")
                continue
            if resp.status_code in _RETRYABLE_STATUS:
                errors.append(f"{url}: HTTP {resp.status_code}")
                continue
            resp.raise_for_status()
            result: dict[str, Any] = resp.json()
            return result
    raise RuntimeError("All Overpass servers failed:\n  " + "\n  ".join(errors))


def select_course(
    raw: list[Feature], lat: float, lon: float, edge_m: float = 30.0
) -> tuple[list[Feature], str | None]:
    """Keep only the features of the course at (lat, lon).

    The query radius often catches neighbouring courses whose hole refs collide.
    Picks the course polygon containing the point (else the nearest one) and
    keeps features whose representative point lies within it, plus an
    ``edge_m`` margin for hole lines and tees that sit just over the boundary.
    """
    courses = [f for f in raw if f.kind is FeatureKind.COURSE]
    if len(courses) <= 1:
        return raw, (courses[0].tags.get("name") if courses else None)
    here = Point(lon, lat)
    chosen = min(courses, key=lambda f: f.geom.distance(here))
    zone = chosen.geom.buffer(edge_m / 111_000)  # degrees; fine at this scale
    others = [f.geom for f in courses if f is not chosen]
    kept = []
    for f in raw:
        if f.kind is FeatureKind.COURSE:
            if f is chosen:
                kept.append(f)
            continue
        pt = f.geom.representative_point()
        if chosen.geom.contains(pt) or (
            zone.contains(pt) and not any(o.contains(pt) for o in others)
        ):
            kept.append(f)
    return kept, chosen.tags.get("name")


def classify(tags: dict[str, str]) -> FeatureKind | None:
    golf = tags.get("golf")
    if golf in _GOLF_TAGS:
        return _GOLF_TAGS[golf]
    if tags.get("leisure") == "golf_course":
        return FeatureKind.COURSE
    if tags.get("natural") == "water":
        return FeatureKind.WATER
    if tags.get("natural") in {"wood", "tree_row", "scrub"} or tags.get("landuse") == "forest":
        return FeatureKind.TREES
    return None


def _coords(geometry: list[dict[str, float]]) -> list[tuple[float, float]]:
    return [(p["lon"], p["lat"]) for p in geometry if p is not None]


def _way_geom(coords: list[tuple[float, float]], kind: FeatureKind) -> BaseGeometry | None:
    if len(coords) < 2:
        return None
    closed = len(coords) >= 4 and coords[0] == coords[-1]
    if closed and kind in _AREA_KINDS:
        poly = Polygon(coords)
        return poly if poly.is_valid else poly.buffer(0)
    return LineString(coords)


def _relation_geom(el: dict[str, Any]) -> BaseGeometry | None:
    outer, inner = [], []
    for m in el.get("members", []):
        if m.get("type") != "way" or "geometry" not in m:
            continue
        line = LineString(_coords(m["geometry"]))
        (inner if m.get("role") == "inner" else outer).append(line)
    if not outer:
        return None
    shell = ops.unary_union(list(ops.polygonize(ops.linemerge(outer))))
    if inner:
        shell = shell.difference(ops.unary_union(list(ops.polygonize(ops.linemerge(inner)))))
    return None if shell.is_empty else shell


def parse_elements(data: dict[str, Any]) -> list[Feature]:
    features: list[Feature] = []
    seen: set[str] = set()
    for el in data.get("elements", []):
        tags = el.get("tags") or {}
        kind = classify(tags)
        if kind is None:
            continue
        osm_id = f"{el['type'][0]}{el['id']}"
        if osm_id in seen:
            continue
        seen.add(osm_id)
        geom: BaseGeometry | None
        if el["type"] == "node":
            geom = Point(el["lon"], el["lat"])
        elif el["type"] == "way":
            geom = _way_geom(_coords(el.get("geometry", [])), kind)
        else:
            geom = _relation_geom(el)
        if geom is not None and not geom.is_empty:
            tags = dict(tags)
            if tags.get("golf") == "driving_range":
                tags.setdefault("name", "Driving range")
            features.append(Feature(osm_id=osm_id, kind=kind, tags=tags, geom=geom))
    return features
