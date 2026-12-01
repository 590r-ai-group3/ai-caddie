"""Dogleg detection on hole lines (local metres, x east / y north)."""
import pytest
from shapely.geometry import LineString, Point

from ai_caddie.caddie.course.queries import bends

YD = 0.9144


def test_straight_and_tiny_wiggles_are_not_doglegs():
    assert bends(LineString([(0, 0), (0, 400)]), Point(0, 0)) == []
    assert bends(LineString([(0, 0), (3, 200), (0, 400)]), Point(0, 0)) == []  # 3 m kink, simplified away


def test_left_and_right_doglegs():
    left = bends(LineString([(0, 0), (0, 200), (-150, 350)]), Point(0, 0))  # north, then north-west
    assert len(left) == 1 and left[0].direction == "left" and left[0].turn_deg == pytest.approx(45, abs=0.1)
    assert left[0].from_start_yards == pytest.approx(200 / YD, abs=0.1)
    right = bends(LineString([(0, 0), (0, 200), (150, 350)]), Point(0, 0))
    assert right[0].direction == "right"


def test_gentle_curve_counts_as_its_overall_bend():
    curve = LineString([(0, 0), (0, 200), (4, 230), (12, 260), (25, 290), (90, 360)])  # many small turns
    b = bends(curve, Point(0, 0), simplify_m=8)
    assert len(b) == 1 and b[0].direction == "right"


def test_corner_behind_the_players_tee_is_skipped():
    line = LineString([(0, 0), (0, 50), (100, 300)])  # corner 50 m in front of the back tee
    assert len(bends(line, Point(0, 0))) == 1
    assert bends(line, Point(30, 120)) == []  # forward tee is past the corner


def test_separate_doglegs_stay_separate():
    # N, then NW (left), N again (right), then NE (right): three corners 140-200 m apart
    assert [b.direction for b in bends(LineString([(0, 0), (0, 200), (-100, 300), (-100, 500), (0, 600)]), Point(0, 0))] == ["left", "right", "right"]
