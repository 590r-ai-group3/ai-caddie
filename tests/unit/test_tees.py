import pytest
from shapely.geometry import Point

from ai_caddie.caddie.course.hole_builder import build_course
from ai_caddie.caddie.course.models import CourseOverrides
from ai_caddie.caddie.course.overpass import parse_elements
from ai_caddie.caddie.course.queries import tee_position

from .osm_fixture import OX, OY, PROJ, local, tee_course_json

YD = 0.9144
BACK_YD, FWD_YD = 400 / YD, 303 / YD  # ~437.4 and ~331.4


def _names(hole):
    return [t.name for t in hole.tees]


def test_forward_tee_attached_mid_line_and_sorted_longest_first():
    c = build_course(parse_elements(tee_course_json()))
    a = c.hole("A")
    assert _names(a) == ["A back", "A forward"]
    assert a.quality.tee_playing_yards == pytest.approx([BACK_YD, FWD_YD], abs=0.2)
    assert not c.unassigned or all(f.kind.value != "tee" for f in c.unassigned)


def test_parallel_hole_tee_not_attached_to_neighbour():
    c = build_course(parse_elements(tee_course_json()))
    assert "B tee" not in _names(c.hole("A"))
    assert _names(c.hole("B")) == ["B tee"]


def test_forward_tee_thresholds_are_config():
    from ai_caddie.caddie.course.hole_builder import BuildConfig

    c = build_course(parse_elements(tee_course_json()), config=BuildConfig(fwd_tee_lateral_m=5.0))
    assert _names(c.hole("A")) == ["A back"]
    assert any(f.name == "A forward" for f in c.unassigned)


def test_card_to_tee_matching_with_one_set_unmatched():
    ov = CourseOverrides.model_validate({"holes": {"A": {
        "scorecard_yards": {"Black": 440, "red": 335, "blue": 390},
    }}})
    c = build_course(parse_elements(tee_course_json()), ov)
    a = c.hole("A")
    sets = {m.name: m for m in a.quality.tee_sets}
    assert sets["black"].source == "matched" and sets["black"].tee_osm_id == a.tees[0].osm_id
    assert sets["red"].source == "matched" and sets["red"].tee_osm_id == a.tees[1].osm_id
    assert sets["blue"].source == "unmatched" and sets["blue"].tee_osm_id is None
    assert any("no mapped tee within 5% or 10 yd of the blue yardage" in w for w in a.quality.warnings)
    assert not any("black" in w or "red" in w for w in a.quality.warnings)
    # Queries start the hole from the set's tee; unmatched sets refuse to guess.
    assert tee_position(a, "red").distance(local(8, 100)) < 0.5
    assert tee_position(a, "BLACK").distance(local(0, -5)) < 0.5
    with pytest.raises(LookupError, match="blue"):
        tee_position(a, "blue")
    with pytest.raises(LookupError, match="gold"):
        tee_position(a, "gold")


def test_tee_override_resolves_unmatched_set():
    lat, lon = PROJ.to_latlon(OX + 0, OY + 45)
    ov = CourseOverrides.model_validate({"holes": {"A": {
        "scorecard_yards": {"blue": 390}, "tees": {"blue": [lat, lon]},
    }}})
    a = build_course(parse_elements(tee_course_json()), ov).hole("A")
    (m,) = a.quality.tee_sets
    assert m.source == "override" and m.playing_yards == pytest.approx(350 / YD, abs=0.2)
    assert m.diff_pct is not None and m.diff_pct < 5
    assert not any("tee" in w for w in a.quality.warnings)
    assert tee_position(a, "blue").distance(Point(OX, OY + 45)) < 0.5


# ---- tee assignment: on-line beats near-another-start ---------------------------

def test_forward_tee_near_other_holes_start_goes_to_the_line_it_sits_on():
    from shapely.geometry import box as _box

    from .osm_fixture import _poly

    data = tee_course_json()
    # On hole A's line (2 m right) at 170 m: 48 m from hole B's line start,
    # 170 m from A's. Nearest-start alone would hand it to B.
    data["elements"].append(_poly(_box(-2, 166, 6, 174), {"golf": "tee", "name": "A mid"}))
    c = build_course(parse_elements(data))
    assert "A mid" in _names(c.hole("A")) and "A mid" not in _names(c.hole("B"))


# ---- tolerance floor and multi-box tee polygons ---------------------------------

def _short_hole(tee_box, cards, length=200):
    from shapely.geometry import box as _box

    from .osm_fixture import _poly, _way

    data = {"elements": [
        _way([(0, 0), (0, length)], {"golf": "hole", "ref": "1", "par": "3"}),
        _poly(Point(0, length - 5).buffer(10, quad_segs=16), {"golf": "green"}),
        _poly(_box(*tee_box), {"golf": "tee"}),
    ]}
    return parse_elements(data), CourseOverrides.model_validate({"holes": {"1": {"scorecard_yards": cards}}})


def test_yard_floor_accepts_small_misses_on_short_holes():
    from ai_caddie.caddie.course.hole_builder import BuildConfig

    # Tee plays 115 m = 125.8 yd; card 117 is 8.8 yd (7.5%) off: inside the 10 yd floor.
    raw, ov = _short_hole((-4, -4, 4, 4), {"white": 117}, length=120)
    (m,) = build_course(raw, ov).hole(1).quality.tee_sets
    assert m.source == "matched" and not m.placed_in_complex
    (strict,) = build_course(raw, ov, config=BuildConfig(card_match_yd=0)).hole(1).quality.tee_sets
    assert strict.source == "unmatched"


def test_sets_placed_inside_a_multi_box_tee_polygon():
    # One polygon from 50 m behind the line start to 10 m in front of it:
    # plays ~268 yd at the back corners down to ~207 yd at the front ones.
    raw, ov = _short_hole((-4, -50, 4, 10), {"black": 265, "white": 235, "red": 210})
    h = build_course(raw, ov).hole(1)
    sets = {m.name: m for m in h.quality.tee_sets}
    for name, card in [("black", 265), ("white", 235), ("red", 210)]:
        m = sets[name]
        assert m.source == "matched" and m.placed_in_complex, name
        assert m.playing_yards == pytest.approx(card, abs=1.0), name
        assert h.tees[0].geom.buffer(0.01).covers(tee_position(h, name)), name
    # Black tees off behind red on the same polygon.
    assert tee_position(h, "black").y < tee_position(h, "white").y < tee_position(h, "red").y
    # Outside the polygon's range: still unmatched.
    raw2, ov2 = _short_hole((-4, -50, 4, 10), {"tips": 300})
    (m2,) = build_course(raw2, ov2).hole(1).quality.tee_sets
    assert m2.source == "unmatched"
