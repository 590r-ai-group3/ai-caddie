"""A synthetic two-hole course, written in local metres and emitted as Overpass JSON.

Origin is near Cedar Hills, UT so the UTM zone (12N) matches the real thing.
Layout (x east, y north, metres from origin):
  Hole 1, par 4: straight north (0,0)->(0,350). Green r=15 at (0,345). Pin (5,350).
    Fairway x[-20,20] y[40,300]. Creek across y[200,215] tagged as lateral (red).
    Greenside bunker r=6 at (25,340). OB strip x[-80,-60] down the left.
  Hole 2, par 3: tee (60,380) east to green r=12 at (355,380). Its line is drawn
    BACKWARDS (green->tee) to exercise re-orientation. No fairway.
"""
from __future__ import annotations

from typing import Any

from shapely.geometry import Point, box

from ai_caddie.caddie.course.projection import LocalProjector

ORIGIN_LAT, ORIGIN_LON = 40.416, -111.752
PROJ = LocalProjector(ORIGIN_LAT, ORIGIN_LON)
OX, OY = PROJ.to_local(ORIGIN_LAT, ORIGIN_LON)


def local(x: float, y: float) -> Point:
    """Fixture offset (m) -> the builder's local UTM coordinates."""
    return Point(OX + x, OY + y)


def _ll(x: float, y: float) -> dict[str, float]:
    lat, lon = PROJ.to_latlon(OX + x, OY + y)
    return {"lat": lat, "lon": lon}


_next_id = iter(range(1000, 100000))


def _way(coords: list[tuple[float, float]], tags: dict[str, str]) -> dict[str, Any]:
    return {"type": "way", "id": next(_next_id), "tags": tags, "geometry": [_ll(x, y) for x, y in coords]}


def _poly(shape: Any, tags: dict[str, str]) -> dict[str, Any]:
    return _way(list(shape.exterior.coords), tags)


def overpass_json() -> dict[str, Any]:
    els = [
        _poly(box(-150, -50, 450, 450), {"leisure": "golf_course", "name": "Synthetic Hills GC"}),
        # Hole 1
        _way([(0, 0), (0, 350)], {"golf": "hole", "ref": "1", "par": "4", "handicap": "5"}),
        _poly(Point(0, 345).buffer(15, quad_segs=32), {"golf": "green"}),
        _poly(box(-6, -8, 6, 4), {"golf": "tee"}),
        _poly(box(-20, 40, 20, 300), {"golf": "fairway"}),
        _poly(box(-40, 200, 40, 215), {"golf": "lateral_water_hazard", "name": "Dry Creek"}),
        _poly(Point(25, 340).buffer(6, quad_segs=16), {"golf": "bunker"}),
        _poly(box(-80, 0, -60, 350), {"golf": "out_of_bounds"}),
        {"type": "node", "id": next(_next_id), "tags": {"golf": "pin"}, **_ll(5, 350)},
        # Hole 2 (line drawn backwards)
        _way([(360, 380), (60, 380)], {"golf": "hole", "ref": "2", "par": "3"}),
        _poly(Point(355, 380).buffer(12, quad_segs=32), {"golf": "green"}),
        _poly(box(55, 375, 65, 385), {"golf": "tee"}),
        # Irrelevant tag that must be ignored
        _way([(0, -40), (100, -40)], {"highway": "service"}),
    ]
    # One multipolygon relation: a pond with an island, far from both holes.
    outer = [(300, 0), (400, 0), (400, 100), (300, 100), (300, 0)]
    inner = [(340, 40), (360, 40), (360, 60), (340, 60), (340, 40)]
    els.append({
        "type": "relation", "id": next(_next_id), "tags": {"type": "multipolygon", "natural": "water"},
        "members": [
            {"type": "way", "role": "outer", "geometry": [_ll(x, y) for x, y in outer]},
            {"type": "way", "role": "inner", "geometry": [_ll(x, y) for x, y in inner]},
        ],
    })
    return {"elements": els}


def tee_course_json() -> dict[str, Any]:
    """Two parallel holes for tee-attachment tests (local metres, x east, y north).

    Hole A, par 4: (0,0) north to (0,400); green r=12 at (0,395).
      Back tee centred (0,-5): start-snapped. Playing 400 m.
      Forward tee centred (8,100): 100 m from the start, 8 m right of the line,
      25% of the way along -> attached by the forward-tee pass. Playing 303 m.
    Hole B, par 4: (40,200) south to (40,-150); green r=12 at (40,-145).
      Its tee centred (30,205) is 30 m from hole A's line at 51% of A's length,
      i.e. a forward-tee candidate for A, but it sits on B's line start.
    """
    els = [
        _poly(box(-150, -250, 200, 500), {"leisure": "golf_course", "name": "Tee Test GC"}),
        _way([(0, 0), (0, 400)], {"golf": "hole", "ref": "A", "par": "4"}),
        _poly(Point(0, 395).buffer(12, quad_segs=32), {"golf": "green"}),
        _poly(box(-4, -9, 4, -1), {"golf": "tee", "name": "A back"}),
        _poly(box(4, 96, 12, 104), {"golf": "tee", "name": "A forward"}),
        _way([(40, 200), (40, -150)], {"golf": "hole", "ref": "B", "par": "4"}),
        _poly(Point(40, -145).buffer(12, quad_segs=32), {"golf": "green"}),
        _poly(box(26, 201, 34, 209), {"golf": "tee", "name": "B tee"}),
    ]
    return {"elements": els}


def subcourse_json() -> dict[str, Any]:
    """The two-hole course tagged as "Main", plus a one-hole "Short Course".

    The short course's hole "1" is a 380 m line at x=430 (longer than Main's
    350 m hole 1, so "keep the longer duplicate" would pick the wrong one).
    Its green and tee are untagged and must be dropped by proximity.
    """
    data = overpass_json()
    for e in data["elements"]:
        if (e.get("tags") or {}).get("golf") == "hole":
            e["tags"]["golf:course:name"] = "Main"
    data["elements"] += [
        _way([(430, -40), (430, 340)], {"golf": "hole", "ref": "1", "par": "4", "golf:course:name": "Short Course"}),
        _poly(Point(430, 335).buffer(10, quad_segs=16), {"golf": "green"}),
        _poly(box(425, -48, 435, -40), {"golf": "tee"}),
    ]
    return data
