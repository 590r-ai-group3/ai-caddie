"""Shot log (hit / finish / measure) on the synthetic course, and learning the bag from logged shots."""
import statistics

import pytest
from shapely.geometry import Point

from ai_caddie.caddie.course.queries import tee_position
from ai_caddie.caddie.shots import Round, Shot, ShotLog, finish, hit, learn

from .test_agent import ctx  # noqa: F401  (fixture)

YD = 0.9144


def _ll(c, p):
    return c.course.projector.to_latlon(p.x, p.y)


def _along(c, hole, frac, right_m=0.0):
    """A point on the hole line (a fraction of the way), moved `right_m` to the right."""
    line = c.course.hole(hole).line
    a, b = line.interpolate(frac, normalized=True), line.interpolate(min(frac + 0.01, 1), normalized=True)
    dx, dy = b.x - a.x, b.y - a.y
    n = (dx * dx + dy * dy) ** 0.5
    return Point(a.x + dy / n * right_m, a.y - dx / n * right_m)


def test_round_hit_measure_and_finish(ctx, tmp_path):  # noqa: F811
    log = ShotLog(tmp_path)
    r = log.start("Test", "Synthetic", None)
    h = ctx.course.hole("1")
    tee = tee_position(h, None)
    landing = _along(ctx, "1", 0.5, right_m=5)  # fairway (0.6 is the pond)
    aim = _along(ctx, "1", 0.5)

    drive = hit(ctx, r, "1", "driver", None, aim=_ll(ctx, aim))
    assert drive.lie == "tee" and drive.open and r.open_shot is drive
    second = hit(ctx, r, "1", "7i", _ll(ctx, landing), accuracy_m=4)
    assert drive.end_how == "next_shot" and drive.end_accuracy_m == 4
    assert drive.actual_yards == pytest.approx(tee.distance(landing) / YD, abs=0.2)
    assert drive.side_yards == pytest.approx(5 / YD, abs=0.3) and abs(drive.long_yards) < 1
    assert drive.standard_yards is not None  # flat course, synthetic weather: close to actual
    assert drive.standard_yards == pytest.approx(drive.actual_yards, rel=0.1)
    assert second.lie == "fairway" and second.open

    done = finish(ctx, r, "holed", None)
    assert done is second and second.end_how == "holed"
    assert second.actual_yards == pytest.approx(landing.distance(h.pin) / YD, abs=0.2)
    with pytest.raises(ValueError, match="no shot in the air"):
        finish(ctx, r, "on_green", None)

    log.save(r)
    assert log.current().shots[0].club == "Driver"  # saved, names as in the bag
    third = hit(ctx, r, "1", "PW", _ll(ctx, landing))
    hit(ctx, r, "2", "Driver", None)  # moved on without saying where the PW finished
    assert third.end_how == "unknown" and third.actual_yards is None
    with pytest.raises(LookupError):
        hit(ctx, r, "2", "3 wood", None)  # not in the bag
    log.end(r)
    assert log.current() is None and r.shots[-1].end_how == "unknown"


def _shot(club, std, side=0.0, **kw):
    base = dict(id="x", hole="1", club=club, start=(0, 0), lie="fairway", hit_at="t", end=(0, 0),
                end_how="next_shot", actual_yards=std, standard_yards=std, side_yards=side)
    return Shot(**{**base, **kw})


def test_learn_blends_distance_and_spread(ctx):  # noqa: F811
    stds = [158, 162, 160, 161, 159, 163, 157, 160, 100]  # last: a chunk
    sides = [-8, 6, 2, -4, 10, -2, 4, 0, 0]
    shots = [_shot("7i", d, s) for d, s in zip(stds, sides, strict=True)]
    shots += [_shot("7i", 170, lie="rough"), _shot("7i", 175, excluded=True), _shot("PW", 30),
              _shot("PW", 118, start_accuracy_m=40), _shot("5 wood", 200)]
    r = Round(id="r", player="Test", started_at="t", shots=shots)
    p, per, notes = learn(ctx.player, [r], prior_shots=10)

    seven = next(c for c in per if c.club == "7i")
    good = stds[:-1]
    assert (seven.shots, seven.dropped) == (8, 1) and seven.standard_yards == statistics.median(good)
    want = 150 + 8 * (statistics.median(good) - 150) / 18  # 7i: 150 carry, worth 10 shots
    assert p.club("7i").carry_yards == pytest.approx(want, abs=0.05)
    assert seven.side_sd_yards == pytest.approx(statistics.stdev(sides[:-1]), abs=0.05)
    # The profile's 8 yd spread, worth 10 shots, pooled with 8 observed shots.
    obs = statistics.stdev(sides[:-1])
    assert p.club("7i").side_sd_yards == pytest.approx(((10 * 64 + 8 * obs**2) / 18) ** 0.5, abs=0.05)
    assert p.club("Driver") == ctx.player.club("Driver")  # no shots: untouched
    assert "PW" not in {c.club for c in per}  # one too short, one with poor GPS
    assert any("5 wood" in n and "isn't in the bag" in n for n in notes)

    driver = [_shot("Driver", 250, lie="tee") for _ in range(3)]
    p2, per2, notes2 = learn(ctx.player, [Round(id="r2", player="Test", started_at="t", shots=driver)])
    d = p2.club("Driver")  # 230 carry / 250 total: on-course total 250 = no change
    assert (d.carry_yards, d.total_yards) == (230, 250) and per2[0].change_yards == 0
    assert any("spread needs 8+" in n for n in notes2)

    # A lone topped drive is a mishit against the profile's number, not a new typical distance.
    topped = [_shot("Driver", 140, lie="tee")]
    p3, per3, notes3 = learn(ctx.player, [Round(id="r3", player="Test", started_at="t", shots=topped)])
    assert p3.club("Driver") == ctx.player.club("Driver") and not per3
    assert any("treated as mishits" in n for n in notes3)
