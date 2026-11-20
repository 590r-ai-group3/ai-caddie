"""Real-world regression: Augusta National from a fixed OSM snapshot.

Pins down how well the course pipeline reproduces a published scorecard. See
tests/fixtures/README.md for the data source and licence.
"""
import gzip
import json
from pathlib import Path

import pytest

from ai_caddie.caddie.course.hole_builder import build_course
from ai_caddie.caddie.course.models import CourseOverrides
from ai_caddie.caddie.course.overpass import parse_elements, select_course
from ai_caddie.caddie.course.queries import tee_position

FIXTURE = Path(__file__).parents[1] / "fixtures" / "augusta_national_overpass.json.gz"
LAT, LON = 33.500558, -82.0225816

# Standard 2026 Masters setup (GOLF.com, 2026-04-09): sums to 3,775 / 3,790 / 7,565, par 72.
CARD = {
    1: (4, 445), 2: (5, 585), 3: (4, 350), 4: (3, 240), 5: (4, 495), 6: (3, 180),
    7: (4, 450), 8: (5, 570), 9: (4, 460), 10: (4, 495), 11: (4, 520), 12: (3, 155),
    13: (5, 545), 14: (4, 440), 15: (5, 550), 16: (3, 170), 17: (4, 450), 18: (4, 465),
}


@pytest.fixture(scope="module")
def raw():
    with gzip.open(FIXTURE, "rt", encoding="utf-8") as f:
        feats, name = select_course(parse_elements(json.load(f)), LAT, LON)
    assert name == "Augusta National Golf Club"
    return feats


@pytest.fixture(scope="module")
def course(raw):
    ov = CourseOverrides.model_validate({
        "tee_tags": {"masters": "championship"},
        "holes": {str(h): {"scorecard_yards": {"masters": yd}} for h, (_, yd) in CARD.items()},
    })
    return build_course(raw, ov)


def test_card_totals_are_the_published_ones():
    assert sum(yd for h, (_, yd) in CARD.items() if h <= 9) == 3775
    assert sum(yd for h, (_, yd) in CARD.items() if h > 9) == 3790
    assert sum(p for p, _ in CARD.values()) == 72


def test_eighteen_holes_and_par3_course_split_off(course):
    assert list(course.holes) == [str(h) for h in range(1, 19)]
    assert all(h.green is not None for h in course.holes.values())
    assert any("'Par 3 Course'" in w for w in course.warnings)
    assert not any("duplicate line" in w for w in course.warnings)


def test_par_matches_card(course):
    assert {int(r): h.par for r, h in course.holes.items()} == {h: p for h, (p, _) in CARD.items()}


def test_hole_line_lengths_within_5pct_of_card(course):
    # Independent of tee matching: the mapper's centre line vs the published yardage.
    off = {r: abs(h.quality.line_length_yards - CARD[int(r)][1]) / CARD[int(r)][1] * 100
           for r, h in course.holes.items()}
    assert max(off.values()) < 5.0, off
    assert sorted(off.values())[9] < 2.0, off  # median under 2%


def test_masters_tee_matched_by_tag_on_every_hole(course):
    for r, h in course.holes.items():
        (m,) = h.quality.tee_sets
        assert m.source == "matched" and m.matched_by == "tag", (r, m)
        tee = next(t for t in h.tees if t.osm_id == m.tee_osm_id)
        assert "championship" in tee.tags.get("tee", "").lower(), r
        assert tee.geom.buffer(0.01).covers(tee_position(h, "masters")), r


# Forward tees that sit on one hole's line but are nearer another hole's tee
# end; a nearest-start rule used to attach them to the wrong hole.
NEIGHBOUR_TEES = {
    "w855188613": "8", "w930478523": "18", "w854913183": "2",
    "w930478522": "11", "w854949689": "7", "w856563239": "15",
}


def test_forward_tees_on_the_hole_they_sit_on(course):
    owner = {t.osm_id: r for r, h in course.holes.items() for t in h.tees}
    assert {k: owner.get(k) for k in NEIGHBOUR_TEES} == NEIGHBOUR_TEES


def test_longest_tee_close_to_line_start(course):
    # No hole should claim a tee far behind its line start (the old symptom).
    for r, h in course.holes.items():
        assert h.quality.tee_playing_yards[0] - h.quality.line_length_yards < 15, r


def test_par3_course_buildable_on_request(raw):
    p3 = build_course(raw, sub_course="Par 3 Course")
    assert list(p3.holes) == [str(h) for h in range(1, 10)]
    assert all(h.par == 3 and h.green is not None for h in p3.holes.values())
