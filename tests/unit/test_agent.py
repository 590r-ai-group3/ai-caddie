"""Caddie agent: tool execution on the synthetic course, and the conversation loop with a fake client."""
import json
from types import SimpleNamespace as NS

import pytest

from ai_caddie.caddie.agent import (
    TOOLS,
    CaddieContext,
    CaddieError,
    CaddieSession,
    run_tool,
)
from ai_caddie.caddie.course.hole_builder import build_course
from ai_caddie.caddie.course.overpass import parse_elements
from ai_caddie.caddie.elevation import ElevationService
from ai_caddie.caddie.player import PlayerProfile

from .osm_fixture import overpass_json
from .test_conditions import _FlatElevation
from .test_plays_like import _weather


@pytest.fixture
def ctx():
    player = PlayerProfile(name="Test", clubs=[
        {"name": "Driver", "carry_yards": 230, "total_yards": 250, "apex_ft": 100},
        {"name": "7i", "carry_yards": 150, "apex_ft": 85, "side_sd_yards": 8, "carry_sd_yards": 7},
        {"name": "PW", "carry_yards": 115, "apex_ft": 80},
    ])
    calls = []

    def source():
        calls.append(1)
        return _weather()

    c = CaddieContext(build_course(parse_elements(overpass_json())), player, source,
                      ElevationService([_FlatElevation(0.0)], cache_dir=None))
    c.weather_calls = calls
    return c


def test_tool_schemas_are_strict_compatible():
    def check(s):
        if s.get("type") == "object":
            assert s["additionalProperties"] is False and set(s["required"]) == set(s["properties"])
            for v in s["properties"].values():
                check(v)
        for v in s.get("anyOf", []):
            check(v)
        assert not {"minimum", "maximum", "minLength", "maxLength"} & set(s)

    for t in TOOLS:
        check(t["input_schema"])


def test_shot_from_yards_out(ctx):
    out, err = run_tool(ctx, "shot", {"hole": "1", "yards_out": 150, "offset_yards": -10, "lat": None, "lon": None,
                                      "club": None})
    r = json.loads(out)
    assert not err and r["position"] == "yards_out"
    assert r["plays_like"]["actual_yards"] == pytest.approx(150, abs=1) and r["club"]["club"] == "7i"
    assert r["where"]["side"] == "left" and r["green"]["front_yards"] < r["green"]["back_yards"]
    assert not any("dispersion" in n for n in r["notes"])  # 7i has dispersion


def test_shot_from_tee_flags_out_of_reach_and_missing_dispersion(ctx):
    r = json.loads(run_tool(ctx, "shot", dict.fromkeys(["yards_out", "offset_yards", "lat", "lon", "club"]) | {"hole": "1"})[0])
    assert r["position"] == "tee" and r["club"]["out_of_range"]
    assert any("out of reach" in n for n in r["notes"]) and any("no dispersion data for Driver" in n for n in r["notes"])


def test_bad_input_comes_back_as_tool_error(ctx):
    none = dict.fromkeys(["yards_out", "offset_yards", "lat", "lon", "club"])
    out, err = run_tool(ctx, "shot", none | {"hole": "99"})
    assert err and "no hole '99'" in json.loads(out)["error"]
    out, err = run_tool(ctx, "shot", none | {"hole": "1", "lat": 40.4})
    assert err and "both lat and lon" in out
    out, err = run_tool(ctx, "shot", none | {"hole": "1", "yards_out": 150, "club": "3w"})
    assert err and "no club '3w'" in out
    assert run_tool(ctx, "nope", {})[1]


def test_hole_overview_bag_and_weather_cache(ctx):
    h = json.loads(run_tool(ctx, "hole_overview", {"hole": "1"})[0])
    assert h["par"] == 4 and h["elevation_tee_to_green_ft"] == 0 and h["hazard_search_yards"] == 280
    b = json.loads(run_tool(ctx, "bag", {})[0])
    assert [c["name"] for c in b["clubs"]] == ["Driver", "7i", "PW"] and b["profile_gaps"]
    run_tool(ctx, "conditions", {"refresh": False})
    run_tool(ctx, "conditions", {"refresh": False})
    assert len(ctx.weather_calls) == 1  # cached
    run_tool(ctx, "conditions", {"refresh": True})
    assert len(ctx.weather_calls) == 2


# ---- conversation loop ---------------------------------------------------------

def _text(t):
    return NS(type="text", text=t)


def _call(i, name, args):
    return NS(type="tool_use", id=i, name=name, input=args)


class FakeClient:
    def __init__(self, responses):
        self.responses = list(responses)
        self.requests = []
        self.beta = NS(messages=NS(create=self._create))

    def _create(self, **kw):
        self.requests.append({**kw, "messages": list(kw["messages"])})
        return self.responses.pop(0)


def test_session_runs_tools_and_returns_text(ctx):
    none = dict.fromkeys(["yards_out", "offset_yards", "lat", "lon", "club"])
    client = FakeClient([
        NS(stop_reason="tool_use", content=[NS(type="thinking", thinking="", signature="s"),
                                            _call("t1", "shot", none | {"hole": "1", "yards_out": 150}),
                                            _call("t2", "bag", {})]),
        NS(stop_reason="end_turn", content=[_text("7-iron, middle of the green.")]),
    ])
    s = CaddieSession(client, ctx)
    assert s.ask("150 out on 1") == "7-iron, middle of the green."
    req = client.requests[0]
    assert req["model"] == "claude-opus-5-5" and req["fallbacks"] == "default"
    assert all(t["strict"] for t in req["tools"]) and "Test" in req["system"]
    second = client.requests[1]["messages"]
    assert second[1]["content"][0].type == "thinking"  # assistant content replayed unchanged
    results = second[2]["content"]
    assert [r["tool_use_id"] for r in results] == ["t1", "t2"]  # both results in one user message
    assert json.loads(results[0]["content"])["club"]["club"] == "7i"
    assert [n for n, _, _ in s.tool_log] == ["shot", "bag"]


def test_session_refusal_and_runaway_loops(ctx):
    with pytest.raises(CaddieError, match="declined"):
        CaddieSession(FakeClient([NS(stop_reason="refusal", content=[])]), ctx).ask("hi")
    loop = [NS(stop_reason="tool_use", content=[_call(f"t{i}", "bag", {})]) for i in range(20)]
    with pytest.raises(CaddieError, match="gave up"):
        CaddieSession(FakeClient(loop), ctx).ask("hi")


def test_driver_is_a_tee_club(ctx):
    from ai_caddie.caddie.agent.tools import aim, shot, shot_bag
    from ai_caddie.caddie.course.queries import tee_position

    h = ctx.course.hole("1")
    tee = tee_position(h, None)
    assert shot_bag(ctx.player, h, None)[0] is ctx.player  # from the tee: whole bag
    assert shot_bag(ctx.player, h, tee)[0] is ctx.player  # ball clicked on the tee box: still a tee shot
    from shapely.geometry import Point
    fairway = h.line.interpolate(0.5, normalized=True)
    bag, note = shot_bag(ctx.player, h, Point(fairway.x, fairway.y))
    assert [c.name for c in bag.clubs] == ["7i", "PW"] and "Driver left out" in note
    only = ctx.player.model_copy(update={"clubs": ctx.player.clubs[:1]})
    assert shot_bag(only, h, Point(fairway.x, fairway.y))[0] is only  # nothing else to hit

    # Far from the green, off the tee: lay up with the longest non-driver club, and say why.
    far = aim(ctx, "1", yards_out=330)
    assert far["aim"]["club"] != "Driver" and any("Driver left out" in n for n in far["notes"])
    assert aim(ctx, "1")["aim"]["club"] == "Driver"  # off the tee it's still in the bag
    # Asked about by name, it's evaluated as asked.
    assert shot(ctx, "1", yards_out=330, club="Driver")["club"]["club"] == "Driver"
