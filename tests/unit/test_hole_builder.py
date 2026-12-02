import pytest

from ai_caddie.caddie.course.hole_builder import build_course
from ai_caddie.caddie.course.models import CourseOverrides, FeatureKind
from ai_caddie.caddie.course.overpass import parse_elements
from ai_caddie.caddie.course.queries import (
    distances_to_green,
    hazards_in_play,
    locate,
    point_yards_out,
)

from .osm_fixture import OX, OY, PROJ, local, overpass_json

YD = 0.9144


@pytest.fixture(scope="module")
def course():
    return build_course(parse_elements(overpass_json()))


def test_parse_ignores_untagged_and_builds_multipolygon():
    feats = parse_elements(overpass_json())
    kinds = [f.kind for f in feats]
    assert FeatureKind.COURSE in kinds
    pond = [f for f in feats if f.kind is FeatureKind.WATER and f.osm_id.startswith("r")]
    assert len(pond) == 1 and len(pond[0].geom.interiors) == 1  # island preserved


def test_course_name_and_holes(course):
    assert course.name == "Synthetic Hills GC"
    assert list(course.holes) == ["1", "2"]


def test_reversed_line_is_reoriented(course):
    h2 = course.hole(2)
    assert h2.quality.line_reversed
    assert local(60, 380).distance(__import__("shapely").Point(h2.line.coords[0])) < 1


def test_greens_tees_fairways_assigned(course):
    h1, h2 = course.hole(1), course.hole(2)
    assert h1.green is not None and h2.green is not None
    assert h1.green.geom.centroid.distance(local(0, 345)) < 1
    assert h2.green.geom.centroid.distance(local(355, 380)) < 1
    # Hole 2's tee is ~67 m from hole 1's green but belongs to hole 2.
    assert len(h1.tees) == 1 and len(h2.tees) == 1
    assert h2.tees[0].geom.centroid.distance(local(60, 380)) < 1
    assert len(h1.fairways) == 1 and h2.fairways == []


def test_pin_and_par(course):
    h1, h2 = course.hole(1), course.hole(2)
    assert h1.quality.pin_source == "osm" and h1.pin.distance(local(5, 350)) < 0.5
    assert h2.quality.pin_source == "green_centroid"
    assert (h1.par, h1.handicap, h2.par) == (4, 5, 3)


def test_hazards_over_assigned(course):
    # Hole 1's greenside bunker is 40 m from hole 2's line, so both holes own it.
    bunker_ids = {f.osm_id for f in course.hole(1).hazards if f.kind is FeatureKind.BUNKER}
    assert bunker_ids & {f.osm_id for f in course.hole(2).hazards}
    # The far-away pond is unassigned and reported as such.
    assert any(f.kind is FeatureKind.WATER for f in course.unassigned)


def test_point_yards_out_and_locate(course):
    h1 = course.hole(1)
    p = point_yards_out(h1, 150)
    assert p.distance(local(0, 345 - 150 * YD)) < 0.05
    pos = locate(h1, local(10, 100))
    assert pos.side == "right" and pos.offset_yards == pytest.approx(10 / YD, abs=0.1)
    assert locate(h1, local(-10, 100)).side == "left"
    with pytest.raises(ValueError):
        point_yards_out(h1, 500)


def test_point_yards_out_with_offset(course):
    p = point_yards_out(course.hole(1), 150, offset_yards=-15)  # 15 yd left
    assert p.x - OX == pytest.approx(-15 * YD, abs=0.05)


def test_distances_to_green(course):
    d = distances_to_green(course.hole(1), local(0, 200), target="green_center")
    assert d.front_yards == pytest.approx(130 / YD, abs=0.3)
    assert d.back_yards == pytest.approx(160 / YD, abs=0.3)
    assert d.center_yards == pytest.approx(145 / YD, abs=0.1)
    dp = distances_to_green(course.hole(1), local(0, 200))
    assert dp.front_yards < dp.pin_yards < dp.back_yards


def test_hazards_in_play_from_fairway(course):
    hz = hazards_in_play(course.hole(1), local(0, 150), target=local(0, 345))
    kinds = [(h.kind, h.side) for h in hz]
    assert kinds == [("water", "crosses"), ("bunker", "right")]
    creek, bunker = hz
    assert creek.name == "Dry Creek" and creek.penalty_area_color == "red"
    assert creek.front_yards == pytest.approx(50 / YD, abs=0.1)
    assert creek.back_yards == pytest.approx(65 / YD, abs=0.1)
    assert bunker.nearest_lateral_yards == pytest.approx(19 / YD, abs=0.3)
    # OB is 60 m left: outside a 40-yard corridor, inside a 70-yard one.
    wide = hazards_in_play(course.hole(1), local(0, 150), target=local(0, 345), corridor_half_width_yards=70)
    assert any(h.kind == "out_of_bounds" and h.side == "left" for h in wide)


def test_hazard_behind_ball_not_in_play(course):
    # From hole 2's tee, hole 1's greenside bunker is behind/left of the ball.
    hz = hazards_in_play(course.hole(2), local(60, 380))
    assert all(h.kind != "bunker" for h in hz)


def test_overrides_replace_line_pin_and_flag_length(course):
    raw = parse_elements(overpass_json())
    lat0, lon0 = PROJ.to_latlon(OX + 0, OY + 0)
    lat1, lon1 = PROJ.to_latlon(OX + 0, OY + 350)
    pin = PROJ.to_latlon(OX - 5, OY + 340)
    ov = CourseOverrides.model_validate({"holes": {"1": {
        "line": [[lat0, lon0], [lat1, lon1]], "pin": list(pin), "scorecard_yards": {"white": 450},
    }}})
    c = build_course(raw, ov)
    q = c.hole(1).quality
    assert q.line_source == "override" and q.pin_source == "override"
    # The only tee plays ~386 yd (8 m behind the line start) vs the 450 yd card.
    assert any("no mapped tee within 5% or 10 yd of the white yardage" in w for w in q.warnings)


def test_no_hole_lines_degrades_gracefully():
    data = overpass_json()
    data["elements"] = [e for e in data["elements"] if (e.get("tags") or {}).get("golf") != "hole"]
    c = build_course(parse_elements(data))
    assert c.holes == {} and any("no golf=hole lines" in w for w in c.warnings)


def test_true_bearing_north(course):
    b = course.projector.true_bearing(local(0, 0), local(0, 300))
    # Grid north differs from true north by the UTM convergence (~0.8 deg here).
    assert 0.3 < min(b, 360 - b) < 1.5


def test_driving_range_is_out_of_bounds():
    """A practice range must never read as playable rough: the aim search would aim into it."""
    ring = [{"lat": 40.0, "lon": -111.0}, {"lat": 40.0, "lon": -110.999}, {"lat": 40.001, "lon": -110.999},
            {"lat": 40.0, "lon": -111.0}]
    (f,) = parse_elements({"elements": [{"type": "way", "id": 7, "tags": {"golf": "driving_range"}, "geometry": ring}]})
    assert f.kind is FeatureKind.OUT_OF_BOUNDS and f.name == "Driving range" and f.geom.geom_type == "Polygon"
