import pytest
from shapely.geometry import box

from ai_caddie.caddie.course.hole_builder import build_course
from ai_caddie.caddie.course.models import CourseOverrides
from ai_caddie.caddie.course.overpass import parse_elements

from .osm_fixture import _poly, local, subcourse_json, tee_course_json

YD = 0.9144


# ---- sub-courses (golf:course:name) ------------------------------------------

def test_main_course_chosen_and_other_course_features_dropped():
    c = build_course(parse_elements(subcourse_json()))
    assert list(c.holes) == ["1", "2"]
    h1 = c.hole(1)
    assert h1.line.length == pytest.approx(350, abs=0.5)  # Main's line, not the longer short-course one
    assert h1.green.geom.centroid.distance(local(0, 345)) < 1
    assert len(h1.tees) == 1
    # Short-course green/tee are dropped outright, not reported as unassigned.
    assert not any(f.geom.centroid.distance(local(430, 335)) < 15 for f in c.unassigned)
    assert any("2 courses" in w and "'Main'" in w and "'Short Course'" in w for w in c.warnings)
    assert not any("duplicate line" in w for w in c.warnings)


def test_sub_course_can_be_requested():
    c = build_course(parse_elements(subcourse_json()), sub_course="short course")
    assert list(c.holes) == ["1"]
    h = c.hole(1)
    assert h.line.length == pytest.approx(380, abs=0.5)
    assert h.green is not None and h.green.geom.centroid.distance(local(430, 335)) < 1
    assert len(h.tees) == 1


def test_unknown_sub_course_raises():
    with pytest.raises(ValueError, match="Short Course"):
        build_course(parse_elements(subcourse_json()), sub_course="Par 3")


def test_single_course_data_untouched():
    c = build_course(parse_elements(tee_course_json()))
    assert not any("courses" in w for w in c.warnings)


# ---- tee=* tags as a matching hint -------------------------------------------

def _with_tags(extra_back2: dict[str, str] | None = None, forward_tag: str | None = None):
    data = tee_course_json()
    if forward_tag:
        for e in data["elements"]:
            if (e.get("tags") or {}).get("name") == "A forward":
                e["tags"]["tee"] = forward_tag
    if extra_back2 is not None:
        # 10 m behind "A back": plays 410 m (~448 yd) vs A back's 400 m (~437 yd).
        data["elements"].append(_poly(box(-4, -19, 4, -11), {"golf": "tee", "name": "A back2", **extra_back2}))
    return parse_elements(data)


def _match(c, set_name):
    return next(m for m in c.hole("A").quality.tee_sets if m.name == set_name)


def test_tagged_tee_preferred_over_closer_distance():
    ov = {"tee_tags": {"Masters": "Championship"}, "holes": {"A": {"scorecard_yards": {"masters": 440}}}}
    c = build_course(_with_tags({"tee": "championship"}), CourseOverrides.model_validate(ov))
    m = _match(c, "masters")
    back2 = next(t for t in c.hole("A").tees if t.name == "A back2")
    assert m.source == "matched" and m.matched_by == "tag" and m.tee_osm_id == back2.osm_id
    # Without the alias, "masters" names no tag, so distance picks "A back" (0.6% vs 1.9%).
    plain = build_course(_with_tags({"tee": "championship"}), CourseOverrides.model_validate(
        {"holes": {"A": {"scorecard_yards": {"masters": 440}}}}))
    assert _match(plain, "masters").matched_by == "distance"
    assert _match(plain, "masters").tee_osm_id == plain.hole("A").tees[1].osm_id  # A back


def test_shared_box_tag_and_set_name_default():
    ov = {"holes": {"A": {"scorecard_yards": {"red": 335}}}}
    c = build_course(_with_tags(forward_tag="White;Red"), CourseOverrides.model_validate(ov))
    m = _match(c, "red")
    assert m.matched_by == "tag" and m.playing_yards == pytest.approx(303 / YD, abs=0.2)


def test_tagged_tee_out_of_tolerance_falls_back_with_warning():
    ov = {"holes": {"A": {"scorecard_yards": {"white": 437}}}}
    c = build_course(_with_tags(forward_tag="white"), CourseOverrides.model_validate(ov))
    m = _match(c, "white")
    assert m.source == "matched" and m.matched_by == "distance"
    assert m.tee_osm_id == c.hole("A").tees[0].osm_id  # A back, ~437 yd
    assert any("tee=white" in w and "fell back" in w for w in c.hole("A").quality.warnings)
