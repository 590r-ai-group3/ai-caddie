"""The lie and trees in the way: club kinds, the cut-down bag, and reading them from the golfer's words."""
import pytest

from ai_caddie.caddie.lie import club_kind, lie_bag, read_lie, worse
from ai_caddie.caddie.player import PlayerProfile

BAG = PlayerProfile.model_validate({"name": "t", "clubs": [
    {"name": n, "carry_yards": c, **({"total_yards": t} if t else {})} for n, c, t in [
        ("Driver", 230, 250), ("3w", 210, None), ("4h", 190, None), ("5i", 170, None), ("7i", 150, None),
        ("8i", 140, None), ("9i", 130, None), ("PW", 115, None), ("56 deg", 90, None)]]})


@pytest.mark.parametrize("name,kind", [("Driver", ("driver", None)), ("3w", ("wood", 3)), ("4h", ("hybrid", 4)),
                                       ("7 iron", ("iron", 7)), ("PW", ("wedge", None)), ("56 deg", ("wedge", None))])
def test_club_kind(name, kind):
    assert club_kind(name) == kind


def test_clean_lie_changes_nothing():
    assert lie_bag(BAG, "fairway", "none") is None and lie_bag(BAG, "unknown", "clear") is None


def test_deep_rough_rules_out_long_clubs_and_shortens_the_rest():
    b = lie_bag(BAG, "deep_rough", "none")
    assert b.clubs == ["7i", "8i", "9i", "PW", "56 deg"] and b.ruled_out == ["Driver", "3w", "4h", "5i"]
    assert b.player.clubs[0].carry_yards == pytest.approx(120) and b.carry_pct == 80
    assert BAG.clubs[4].carry_yards == 150  # the real bag is untouched
    assert b.fact_lines()[0] == "Lie: deep rough. Won't get out cleanly: Driver, 3w, 4h, 5i."


def test_light_rough_and_bunker():
    assert lie_bag(BAG, "light_rough", "none").ruled_out == ["Driver"]
    assert lie_bag(BAG, "fairway_bunker", "none").ruled_out == ["Driver", "3w"]


def test_trees_mean_a_low_punch_with_an_iron():
    b = lie_bag(BAG, "unknown", "trees")
    assert b.clubs == ["5i", "7i", "8i"]
    c = b.player.clubs[1]
    assert c.carry_yards == c.total_yards == pytest.approx(150 * 0.65) and c.apex_ft == 25
    assert "low punch" in b.fact_lines()[0]
    assert lie_bag(BAG, "deep_rough", "trees").clubs == ["7i", "8i"]  # both: deep rough's limit too


@pytest.mark.parametrize("text,lie,blocked", [
    ("it's deep in rough", "deep_rough", "none"),
    ("150 out, thick rough, ball is sitting down", "deep_rough", "none"),
    ("155 out on 12, right rough", "light_rough", "none"),
    ("I'm in the fairway bunker", "fairway_bunker", "none"),
    ("there is a tree in my way", "unknown", "trees"),
    ("I'm behind a tree in the rough", "light_rough", "trees"),
    ("I've got a gap through the trees", "unknown", "clear"),
    ("150 out, bunker right of the green", "unknown", "none"),  # a hazard ahead, not the lie
    ("trees left of the green, what do I hit?", "unknown", "none"),
])
def test_read_lie(text, lie, blocked):
    assert read_lie(text) == (lie, blocked)


def test_worse():
    assert worse("light_rough", "deep_rough") == "deep_rough" and worse("deep_rough", "unknown") == "deep_rough"
