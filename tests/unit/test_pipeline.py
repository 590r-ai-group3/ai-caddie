# ruff: noqa: F811  (tests take the imported `ctx` fixture as an argument)
"""Sequential caddie, single-agent loop, grounding and the comparison scorer, all offline with scripted models."""
import json

import httpx
import pytest

from ai_caddie.caddie.agent.loop import ToolAgent
from ai_caddie.caddie.compare.harness import Turn, position_ok, score_turn
from ai_caddie.caddie.grounding import (
    allowed_numbers,
    club_mentions,
    numbers_in,
    ungrounded,
)
from ai_caddie.caddie.llm import ChatResult, OllamaModel, ToolCall
from ai_caddie.caddie.pipeline import CaddiePipeline, RoundState, ShotQuery
from ai_caddie.caddie.pipeline.facts import resolve, sanity
from ai_caddie.caddie.pipeline.runner import strict_schema

from .test_agent import ctx  # noqa: F401 - the `ctx` fixture: synthetic two-hole course, 3-club bag


class Scripted:
    """A ChatModel that answers by stage (recognised from the system prompt) from queues of replies."""

    name = "fake:scripted"

    def __init__(self, **replies):
        self.replies = {k: list(v) for k, v in replies.items()}
        self.seen = []

    def _stage(self, system, tools):
        if tools:
            return "agent"
        for key, marker in [("intake", "fill in a form"), ("strategist", "deciding the play"),
                            ("writer", "The decision below is made"), ("advisor", "Decide the shot and fill in"),
                            ("answer", "Answer the question in one")]:
            if marker in system:
                return key
        raise AssertionError(system[:80])

    def chat(self, system, messages, tools=None, schema=None):
        stage = self._stage(system, tools)
        self.seen.append((stage, system, messages, schema))
        if stage == "agent" and not self.replies.get("agent") and "try_club" in system:
            r = "ready"  # the pipeline's consult step, unscripted: no tool calls
        else:
            r = self.replies[stage].pop(0)
        if isinstance(r, ChatResult):
            return r
        text = json.dumps(r) if isinstance(r, dict) else r
        return ChatResult(text, [], {"role": "assistant", "content": text}, 100, 10, 0.01)

    def tool_results(self, results):
        return [{"role": "tool", "content": out} for _, out, _ in results]


def notes(summary, *keep):
    """A writer reply: the summary and things to keep in mind."""
    return {"summary": summary, "keep_in_mind": list(keep)}


def advice(summary, *keep, **decision):
    """A merged advisor reply: the decision and the card's notes in one."""
    base = {"club": "7i", "target": "middle of the green", "play": "attack", "reasons": [], "risk": None}
    return {**base, **decision, **notes(summary, *keep)}


def q(**kw):
    base = dict(intent="shot_advice", hole=None, position="unknown", yards_out=None, offset_yards=None,
                yards_delta=None, club=None)
    return {**base, **kw}


# ---- resolve (code) -------------------------------------------------------------

def test_resolve_relative_move_is_code_arithmetic(ctx):
    state = RoundState(hole="1", yards_out=150, offset_yards=-8)
    r = resolve(ShotQuery(**q(position="same", yards_delta=10)), state, ctx)
    assert r.hole == "1" and r.tool_args["yards_out"] == 160 and r.tool_args["offset_yards"] == -8
    # the model did the sum itself and dropped the offset: code still applies the move to the remembered spot
    r = resolve(ShotQuery(**q(position="yards_out", yards_out=160, yards_delta=10)), state, ctx)
    assert r.tool_args["yards_out"] == 160 and r.tool_args["offset_yards"] == -8


def test_resolve_asks_when_it_must(ctx):
    assert resolve(ShotQuery(**q(position="yards_out", yards_out=140)), RoundState(), ctx).clarify == "Which hole are you on?"
    assert "hole 9" in resolve(ShotQuery(**q(hole="9", position="tee")), RoundState(), ctx).clarify
    assert "3w" in resolve(ShotQuery(**q(hole="1", position="tee", club="3w")), RoundState(), ctx).clarify
    assert resolve(ShotQuery(**q(hole="2")), RoundState(hole="1", yards_out=90), ctx).tool_args["yards_out"] is None
    # same hole, mid-hole, nothing said about where: still on that spot
    assert resolve(ShotQuery(**q(hole="1")), RoundState(hole="1", yards_out=90), ctx).tool_args["yards_out"] == 90


def test_resolve_map_tee_and_bag(ctx):
    ball = {"lat": 40.417, "lon": -111.752}
    r = resolve(ShotQuery(**q(hole="1", position="map")), RoundState(), ctx, ball)
    assert r.tool_args["lat"] == 40.417 and r.tool_args["yards_out"] is None
    assert resolve(ShotQuery(**q(hole="1", intent="tee_plan", position="unknown")), RoundState(), ctx).tool_args == \
        dict.fromkeys(["yards_out", "offset_yards", "lat", "lon"])
    # "how far does my 7 iron go" read as a club check with nothing in play -> a bag question
    assert resolve(ShotQuery(**q(intent="club_check", club="7 iron")), RoundState(), ctx).intent == "bag"
    assert resolve(ShotQuery(**q(hole="1", position="tee", club="seven iron")), RoundState(), ctx).club == "7i"


# ---- the pipeline end to end (fake models, real tools) ------------------------------------

def test_pipeline_three_agents(ctx):
    m = Scripted(
        intake=[q(hole="1", position="yards_out", yards_out=150, offset_yards=-10)],
        strategist=[{"club": "seven iron", "target": "centre of the green", "play": "attack",
                     "reasons": ["plays about 150"], "risk": "bunker right"}],
        writer=[notes("7-iron, centre of the green. It plays 150.", "Smooth tempo", "Miss left, not right")],
    )
    p = CaddiePipeline(ctx, m, split=True)
    r = p.ask("150 out on 1, 10 left")
    assert r.error is None and r.card == {
        "club": "7i", "aim": "centre of the green", "play": "attack", "play_label": "attack",
        "summary": "7-iron, centre of the green. It plays 150.", "keep_in_mind": ["Smooth tempo", "Miss left, not right"],
        "why": ["plays about 150"], "avoid": "bunker right", "plan": False}
    assert r.text == ("**7i** · centre of the green · attack\n7-iron, centre of the green. It plays 150.\n"
                      "Keep in mind:\n- Smooth tempo.\n- Miss left, not right.\nWhy:\n- plays about 150.\n"
                      "Avoid: bunker right.")
    assert [t for t, *_ in r.tool_outputs] == ["shot", "aim"]
    assert r.decision.club == "7i"  # corrected to the bag's name
    assert "Hole 1, par 4. Ball: 151 yd to the pin, 10 yd left" in r.facts and "Best target" in r.facts
    assert [s.name for s in r.stages] == ["intake", "resolve", "tools", "fact sheet", "consult", "strategist", "writer"]
    stages = {s: (sys, msgs, schema) for s, sys, msgs, schema in m.seen}
    assert "fill in a form" in stages["intake"][0] and "- yards_delta" in stages["intake"][0]  # fields in the prompt
    assert stages["intake"][1] == [{"role": "user", "content": "150 out on 1, 10 left"}]
    assert stages["intake"][2]["additionalProperties"] is False  # structured output schema sent
    assert stages["strategist"][1] == [{"role": "user", "content": "150 out on 1, 10 left"}]  # no chat history
    assert "Facts:" in stages["writer"][0] and '"club": "7i"' in stages["writer"][0]
    assert p.state.hole == "1" and p.state.yards_out == 150 and p.state.offset_yards == -10


def test_pipeline_rewrites_then_falls_back_on_invented_numbers(ctx):
    m = Scripted(intake=[q(hole="1", position="yards_out", yards_out=150)] * 2,
                 advisor=[advice("7-iron, it plays 163."), advice("7-iron, plays 150.", "Hold the finish"),
                          advice("7-iron, plays 171.", "Carry it 171"), advice("Still 171.", "Swing easy", "Carry 171")])
    p = CaddiePipeline(ctx, m, split=False)
    r = p.ask("150 out on 1")
    assert r.ungrounded_first_try == [163.0] and not r.fallback_used
    assert r.card["summary"] == "7-iron, plays 150." and r.card["keep_in_mind"] == ["Hold the finish"]
    rewrite = m.seen[-1]
    assert "163" in rewrite[2][-1]["content"] and rewrite[2][-1]["content"].startswith("150 out on 1")
    r = p.ask("150 out on 1")  # still invented after the rewrite: dropped, and code says the summary
    assert r.fallback_used and r.card["summary"] == "7i, middle of the green." and r.card["keep_in_mind"] == ["Swing easy"]
    assert ungrounded(r.text, allowed_numbers([r.facts]), ["Driver", "7i", "PW"]) == []


def test_pipeline_clarifies_without_running_tools(ctx):
    m = Scripted(intake=[q(position="yards_out", yards_out=140), q(intent="other")])
    p = CaddiePipeline(ctx, m)
    r = p.ask("140 out, what do I hit?")
    assert r.text == "Which hole are you on?" and r.tool_outputs == []
    assert "Rules of Golf questions" in p.ask("how was your weekend?").text


def test_pipeline_bad_json_retries_once_then_reports(ctx):
    m = Scripted(intake=["not json", "still not"])
    r = CaddiePipeline(ctx, m).ask("hi")
    assert r.error and "didn't catch that" in r.text and [s.name for s in r.stages] == ["intake", "intake (retry)"]


def test_pipeline_ui_hole_starts_that_hole(ctx):
    m = Scripted(intake=[q(intent="tee_plan", position="tee")],
                 strategist=[{"club": "Driver", "target": "fairway", "play": "safe", "reasons": [], "risk": None}],
                 writer=[notes("Driver, fairway.")])
    p = CaddiePipeline(ctx, m)
    p.state = RoundState(hole="2", yards_out=100)
    r = p.ask("what's the play?", hole="1")
    assert r.resolved.hole == "1" and r.card["summary"] == "Driver, fairway."


def test_strict_schema_requires_everything():
    s = strict_schema(ShotQuery)
    assert s["additionalProperties"] is False and set(s["required"]) == set(s["properties"])
    assert "title" not in s and all("default" not in v for v in s["properties"].values())


# ---- single agent on a generic model ------------------------------------------------------

def test_tool_agent_loop(ctx):
    call = ToolCall("c1", "shot", {"hole": "1", "yards_out": 150})
    m = Scripted(agent=[ChatResult("", [call], {"role": "assistant", "content": ""}, 900, 20, 0.1, "tool_use"),
                        ChatResult("7-iron.", [], {"role": "assistant", "content": "7-iron."}, 1500, 5, 0.1)])
    a = ToolAgent(m, ctx)
    r = a.ask("150 out on 1")
    assert r.text == "7-iron." and [t.name for t in r.tools] == ["shot"] and not r.tools[0].is_error
    assert [c.input_tokens for c in r.calls] == [900, 1500]
    assert a.messages[2]["role"] == "tool" and json.loads(a.messages[2]["content"])["club"]["club"] == "7i"


def test_tool_agent_gives_up(ctx):
    loop = [ChatResult("", [ToolCall(str(i), "bag", {})], {"role": "assistant", "content": ""}, 1, 1, 0, "tool_use")
            for i in range(10)]
    r = ToolAgent(Scripted(agent=loop), ctx, max_rounds=3).ask("hi")
    assert r.error and "gave up" in r.error and len(r.tools) == 3


# ---- Ollama wire format -------------------------------------------------------------------

def test_ollama_request_and_response():
    seen = {}

    def handler(request):
        seen["body"] = json.loads(request.content)
        return httpx.Response(200, json={"message": {"role": "assistant", "content": "", "tool_calls": [
            {"function": {"name": "bag", "arguments": {}}}]}, "prompt_eval_count": 321, "eval_count": 9,
            "done_reason": "stop"})

    m = OllamaModel("qwen3:8b", num_ctx=8192, think=False)
    m._client = httpx.Client(base_url="http://x", transport=httpx.MockTransport(handler))
    tools = [{"name": "bag", "description": "d", "input_schema": {"type": "object", "properties": {}}}]
    r = m.chat("sys", [{"role": "user", "content": "hi"}], tools=tools, schema=None)
    b = seen["body"]
    assert b["messages"][0] == {"role": "system", "content": "sys"} and b["options"]["num_ctx"] == 8192
    assert b["think"] is False and b["tools"][0]["function"]["parameters"] == {"type": "object", "properties": {}}
    assert r.stop == "tool_use" and r.tool_calls[0].name == "bag" and r.input_tokens == 321
    assert m.tool_results([(r.tool_calls[0], "{}", False)]) == [{"role": "tool", "tool_name": "bag", "content": "{}"}]


# ---- grounding and club spotting -----------------------------------------------------------

CLUBS = ["Driver", "4i", "7i", "8i", "PW", "GW", "SW"]


def test_club_mentions_and_number_stripping():
    text = "Hit the eight iron, or a smooth 7-iron if you want. Avoid the PW. Hole 4, par 5, 3rd shot."
    assert club_mentions(text, CLUBS) == ["8i", "7i", "PW"]
    assert club_mentions("gap wedge into the wind", CLUBS) == ["GW"]
    assert numbers_in(text, CLUBS) == []
    assert numbers_in("It plays 144 (actual 150), 31% green, aim 3 yd left", CLUBS) == [144, 150, 31, 3]


def test_ungrounded_tolerance_and_percentages():
    allowed = allowed_numbers([{"plays_like_yards": 144.4, "outcomes": {"green": 0.307}}, "Ball: 150 yd"])
    assert ungrounded("plays 144, 31% green, from 150", allowed) == []
    assert ungrounded("plays 145", allowed) == []  # rounding
    assert ungrounded("plays 147 and 6 shorter", allowed) == [147, 6]


def test_player_club_accepts_spoken_names(ctx):
    assert ctx.player.club("7 iron").name == "7i" and ctx.player.club("pitching wedge").name == "PW"
    with pytest.raises(LookupError):
        ctx.player.club("3 wood")


# ---- comparison scoring ---------------------------------------------------------------------

def test_position_and_turn_scoring(ctx):
    calls = [{"name": "aim", "args": {"hole": "1", "yards_out": 151, "offset_yards": -9}, "error": False}]
    assert position_ok({"hole": "1", "yards_out": 150, "offset_yards": -8}, calls)
    assert not position_ok({"hole": "1", "yards_out": 150}, calls)  # offset -9 vs on the line
    assert position_ok({"hole": "1", "tee": True}, [{"name": "hole_overview", "args": {"hole": 1}, "error": False}])

    out, _ = __import__("ai_caddie.caddie.agent.tools", fromlist=["run_tool"]).run_tool(
        ctx, "aim", {"hole": "1", "yards_out": 150, "offset_yards": None, "lat": None, "lon": None})
    ref = json.loads(out)["club"]["club"]
    turn = Turn(f"{ref}, plays 150. Also 999.", calls, [out], "", 2, 1.0, [100, 200], 30, None)
    s = score_turn(ctx, {"hole": "1", "yards_out": 150, "club": "aim"}, turn, ["150 out on 1"], [])
    assert s["club_exact"] and s["club_within_one"] and s["ungrounded"] == [999] and s["grounded"] is False
    s = score_turn(ctx, {"asks": True}, Turn("Which hole?", [], [], "", 1, 1, [1], 1, None), ["x"], [])
    assert s["asks_ok"] and s["position"] is None


# ---- web UI hookup --------------------------------------------------------------------------

def test_ui_pipeline_chat_gets_map_data(ctx):
    from ai_caddie.caddie.ui.server import App, PipelineChat

    m = Scripted(intake=[q(position="map")], advisor=[advice("7-iron, middle of the green.", "Swing easy")])
    chat = PipelineChat(ctx, m, split=False)
    app = App(ctx, chat)
    status, r = app.handle("POST", "/api/chat", {"message": "what from here? (I'm on hole 1.)", "hole": "1",
                                                 "ball": {"lat": 40.4165, "lon": -111.752}})
    assert status == 200 and r["card"]["club"] == "7i" and r["card"]["keep_in_mind"] == ["Swing easy"]
    assert r["reply"].startswith("**7i** · middle of the green · attack\n7-iron, middle of the green.")
    intake_msg = m.seen[0][2][-1]["content"]
    assert "GPS" not in intake_msg  # the ball arrives as data, not pasted into the prompt
    assert chat.pipeline.state.hole == "1" and chat.pipeline.state.lat == 40.4165
    assert app.handle("POST", "/api/chat", {"reset": True}) == (200, {"reply": None})
    assert chat.pipeline.state.hole is None


def test_pipeline_empty_reply_falls_back_to_the_aim(ctx):
    m = Scripted(intake=[q(hole="1", position="yards_out", yards_out=150)], advisor=["", ""])
    r = CaddiePipeline(ctx, m, split=False).ask("150 out on 1")
    assert r.fallback_used and r.error and r.card["club"] == "7i" and r.card["aim"] == "6 yd left of the pin"
    assert r.text.startswith("**7i** · 6 yd left of the pin\n7i, 6 yd left of the pin.")


def test_sanity_catches_intake_misreads():
    mid = RoundState(hole="6", yards_out=180)
    s = sanity(ShotQuery(**q(hole="6", position="yards_out", yards_out=180, offset_yards=-180)), "180 left.", mid)
    assert s.offset_yards is None and s.yards_out == 180
    s = sanity(ShotQuery(**q(hole="6", intent="tee_plan", position="tee")), "Go for the green or lay up?", mid)
    assert s.position == "same" and s.intent == "shot_advice"
    s = sanity(ShotQuery(**q(hole="6", intent="tee_plan", position="tee")), "Back on the tee, re-tee", mid)
    assert s.position == "tee"
    assert sanity(ShotQuery(**q(hole="7", position="tee")), "what about 7?", mid).position == "tee"  # new hole


# ---- Claude Code (subscription) backends, with the CLI stubbed out ---------------------------

def test_parse_claude_code_tool_commands():
    from ai_caddie.caddie.agent.claude_code import parse_tool_calls

    cmd = ("uv run python -m ai_caddie.caddie.agent.cli aim --hole 4 --yards-out 150 --offset -8 & "
           "uv run python -m ai_caddie.caddie.agent.cli shot --hole 4 --yards-out 150 --offset -8 --club 8i; wait")
    assert parse_tool_calls(cmd) == [
        ("aim", {"hole": "4", "yards_out": 150.0, "offset_yards": -8.0}),
        ("shot", {"hole": "4", "yards_out": 150.0, "offset_yards": -8.0, "club": "8i"}),
    ]
    assert parse_tool_calls("uv run python -m ai_caddie.caddie.agent.cli conditions --refresh") == [
        ("conditions", {"refresh": True})]


def test_claude_code_model_command_and_parsing(monkeypatch):
    import subprocess
    from types import SimpleNamespace

    from ai_caddie.caddie import llm

    seen = {}

    def fake_run(cmd, **kw):
        seen["cmd"], seen["kw"] = cmd, kw
        out = {"is_error": False, "result": '{"a": 1}', "structured_output": {"a": 1},
               "usage": {"input_tokens": 2, "cache_read_input_tokens": 100, "cache_creation_input_tokens": 50,
                         "output_tokens": 7}}
        return SimpleNamespace(stdout=json.dumps(out), stderr="", returncode=0)

    monkeypatch.setattr(llm, "claude_binary", lambda: "/bin/claude")
    monkeypatch.setattr(subprocess, "run", fake_run)
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-test")
    m = llm.make_model("claude-code:sonnet")
    r = m.chat("SYS", [{"role": "user", "content": "hi"}], schema={"type": "object"})
    cmd = seen["cmd"]
    assert cmd[:3] == ["/bin/claude", "-p", "hi"] and cmd[cmd.index("--system-prompt") + 1] == "SYS"
    assert cmd[cmd.index("--tools") + 1] == "" and cmd[cmd.index("--model") + 1] == "sonnet"
    assert json.loads(cmd[cmd.index("--json-schema") + 1]) == {"type": "object"}
    assert "ANTHROPIC_API_KEY" not in seen["kw"]["env"]  # the subscription, never an API key
    assert r.text == '{"a": 1}' and r.input_tokens == 152 and r.output_tokens == 7
    m.chat("SYS", [{"role": "user", "content": "q"}, {"role": "assistant", "content": "a"},
                   {"role": "user", "content": "fix it"}])
    assert "Earlier in this exchange" in seen["cmd"][2] and seen["cmd"][2].endswith("Now: fix it")


# ---- human checkpoint: approve the plan before the writer --------------------------

PLAN = {"club": "7i", "target": "centre of the green", "play": "attack", "reasons": ["plays about 150"],
        "risk": "bunker right"}


def test_plan_waits_for_approval_then_writes(ctx):
    m = Scripted(intake=[q(hole="1", position="yards_out", yards_out=150)], strategist=[PLAN],
                 writer=[notes("7-iron, centre of the green.")])
    p = CaddiePipeline(ctx, m, split=False, approve_plan=True)  # approval brings the strategist in, even merged
    r = p.ask("150 out on 1")
    assert r.awaiting_approval and p.pending is not None
    assert r.text.startswith("Plan: **7i**, centre of the green (attack).") and "Avoid: bunker right." in r.text
    assert [s for s, *_ in m.seen] == ["intake", "agent", "strategist"]  # consult, decide; the writer hasn't run
    r = p.ask("yes (I'm on hole 1.)")  # a typed answer, with the hint the UI appends
    assert not r.awaiting_approval and p.pending is None and r.card["summary"] == "7-iron, centre of the green."
    assert [s.name for s in r.stages][-2:] == ["approval", "writer"] and r.stages[-2].kind == "human"
    assert p.resume("approve").text.startswith("There's no plan waiting")


def test_plan_club_change_and_safer(ctx):
    m = Scripted(intake=[q(hole="1", position="yards_out", yards_out=150)],
                 strategist=[PLAN, {**PLAN, "club": "PW", "play": "lay_up", "target": "short of the bunker"}],
                 writer=[notes("PW short of the bunker, leaves a pitch.")])
    p = CaddiePipeline(ctx, m, approve_plan=True)
    p.ask("150 out on 1")
    r = p.ask("play it safer")
    assert r.awaiting_approval and "Plan: **PW**, short of the bunker (lay up)." in r.text
    assert "wants a safer play" in m.seen[-1][1] and m.seen[-1][2][-1]["content"] == "150 out on 1"
    r = p.resume("club", "driver")  # the golfer overrules the strategist
    assert r.decision.club == "Driver" and r.decision.reasons == []
    writer_system = m.seen[-1][1]
    assert "chose the Driver themselves" in writer_system and '"club": "Driver"' in writer_system
    assert r.stages[-2].detail == {"action": "club", "club": "driver"}


def test_plan_lapses_on_a_new_question_and_cancel(ctx):
    m = Scripted(intake=[q(hole="1", position="yards_out", yards_out=150), q(intent="bag")],
                 strategist=[PLAN], answer=["Driver is your longest club."])
    p = CaddiePipeline(ctx, m, approve_plan=True)
    p.ask("150 out on 1")
    r = p.ask("how far do I hit each club?")
    assert p.pending is None and r.text == "Driver is your longest club."
    p.pending = None
    assert p._plan_answer("no thanks") is None and p._plan_answer("nope") == ("cancel", None)
    assert p._plan_answer("7 iron") == ("club", "7i") and p._plan_answer("lay up") == ("safer", None)


def test_safer_from_the_tee_finds_a_real_safer_target(ctx):
    """The strategist only had one target to choose from, so "safer" came back as the same plan.
    Now code finds a safer target (here a club down into the fairway, away from the water)."""
    drive = {"club": "Driver", "target": "down the hole line", "play": "attack", "reasons": [], "risk": "water"}
    m = Scripted(intake=[q(hole="1", position="tee", intent="tee_plan")],
                 strategist=[drive, drive],  # the strategist ignores the request: code holds it to a change
                 writer=[notes("7-iron down the middle, take the water out of play.")])
    p = CaddiePipeline(ctx, m, approve_plan=True)
    p.ask("how do I play 1?")
    r = p.resume("safer")
    assert "Safer target: about 150 yd, straight down the hole line with the 7i." in r.facts
    assert "Chances with the safer target (approximate): fairway 100%." in r.facts
    assert 'Play the "Safer target"' in m.seen[-1][1]
    assert r.decision.club == "7i" and r.decision.play == "safe" and r.awaiting_approval
    assert r.decision.reasons == ["water drops from 12% to almost nothing"]
    assert r.text.startswith("Plan: **7i**, about 150 yd, straight down the hole line (play safe).")
    assert next(s for s in r.stages if s.name == "strategist (safer)").detail["safer_enforced"] == "Driver -> 7i"
    r = p.ask("sounds good")  # approved: the writer sees the safer plan and its facts
    assert m.seen[-1][0] == "writer" and "Safer target" in m.seen[-1][1] and '"club": "7i"' in m.seen[-1][1]
    assert r.card["summary"] == "7-iron down the middle, take the water out of play." and r.card["club"] == "7i"


def test_safer_when_the_best_target_is_already_safe(ctx):
    m = Scripted(intake=[q(hole="1", position="yards_out", yards_out=150)], strategist=[PLAN, PLAN])
    p = CaddiePipeline(ctx, m, approve_plan=True)
    p.ask("150 out on 1")
    r = p.ask("can we play it a little safer here please?")  # longer than the old 6-word limit
    assert "Safer target" not in r.facts and "no safer target" in m.seen[-1][1]
    assert r.text.startswith("That's already the lowest-risk line I can find")


def test_typed_club_down_takes_the_next_club(ctx):
    m = Scripted(intake=[q(hole="1", position="yards_out", yards_out=150)], strategist=[PLAN])
    p = CaddiePipeline(ctx, m, approve_plan=True)
    p.ask("150 out on 1")
    assert p._plan_answer("club down") == ("club", "PW") and p._plan_answer("take one more club") == ("club", "Driver")
    assert p._plan_answer("lay up from 120") is None  # a new position is a new question


def test_strategist_reasons_with_invented_numbers_are_dropped(ctx):
    m = Scripted(intake=[q(hole="1", position="yards_out", yards_out=150)],
                 strategist=[{**PLAN, "reasons": ["plays about 150", "the green slopes 63 percent"],
                              "risk": "water at 213"}])
    r = CaddiePipeline(ctx, m, approve_plan=True).ask("150 out on 1")
    assert r.decision.reasons == ["plays about 150"] and r.decision.risk is None
    assert r.stages[-1].detail["reasons_dropped"] == 1 and "Avoid" not in r.text


# ---- competition mode (Rule 4.3) ----------------------------------------------------

def test_competition_gives_distances_only(ctx):
    m = Scripted(intake=[q(hole="1", position="yards_out", yards_out=150), q(hole="1", intent="hole_info"),
                         q(intent="bag")], answer=["Driver is your longest club."])
    p = CaddiePipeline(ctx, m, competition=True)
    r = p.ask("150 out on 1, what do I hit?")
    assert r.competition and r.text.startswith("Competition mode is on")
    assert "150 yd to the pin" in r.text and "plays like" not in r.text and "Club for" not in r.text
    assert [s for s, *_ in m.seen] == ["intake"]  # no agent saw the shot
    assert [t for t, *_ in r.tool_outputs] == ["shot"]
    out = json.loads(r.tool_outputs[0][2])
    assert out["competition"] and not {"plays_like", "club", "crosswind_mph", "notes"} & set(out)
    r = p.ask("tell me about hole 1")
    assert "ft above" not in r.text and "ft below" not in r.text and "yd to the pin" in r.text
    assert "elevation_tee_to_green_ft" not in r.tool_outputs[0][2]
    p.ask("how far do I hit my clubs?")
    assert "competition round" in m.seen[-1][1]  # the info agent is told not to advise


def test_ui_modes_plan_card_and_competition_gates(ctx):
    from ai_caddie.caddie.ui.server import App, LocalAgentChat, PipelineChat

    m = Scripted(intake=[q(hole="1", position="yards_out", yards_out=150)], strategist=[PLAN],
                 writer=[notes("7-iron, centre of the green.")])
    app = App(ctx, PipelineChat(ctx, m))
    assert app.modes() == {"competition": False, "approve_plan": False}
    assert app.handle("POST", "/api/modes", {"approve_plan": True}) == (200, {"competition": False, "approve_plan": True})
    status, r = app.handle("POST", "/api/chat", {"message": "150 out on 1"})
    assert status == 200 and r["plan"]["club"] == "7i" and r["plan"]["clubs"] == ["Driver", "7i", "PW"]
    assert r["card"]["plan"] and r["card"]["keep_in_mind"] == [] and r["card"]["why"] == ["plays about 150"]
    assert app.handle("POST", "/api/chat", {"plan_action": "bogus"})[0] == 400
    status, r = app.handle("POST", "/api/chat", {"plan_action": "approve"})
    assert status == 200 and set(r) == {"reply", "card"} and not r["card"]["plan"]
    assert r["card"]["summary"] == "7-iron, centre of the green."

    app.handle("POST", "/api/modes", {"competition": True})
    assert app.pipeline.competition
    status, s = app.handle("POST", "/api/shot", {"hole": "1", "yards_out": 150})
    assert status == 200 and s["competition"] and "plays_like" not in s and "club" not in s
    assert app.handle("POST", "/api/aim", {"hole": "1", "yards_out": 150})[0] == 403
    status, h = app.handle("GET", "/api/hole/1", {})
    assert status == 200 and "elevation_tee_to_green_ft" not in h

    other = App(ctx, LocalAgentChat(ctx, m), competition=True)  # a chat that could still give advice
    assert other.modes() == {"competition": True, "approve_plan": None}
    assert other.handle("POST", "/api/chat", {"message": "150 out on 1"})[0] == 409
    assert other.handle("POST", "/api/modes", {"approve_plan": True})[0] == 409


# ---- the lie and trees in the way ---------------------------------------------------

def test_deep_rough_cuts_the_bag_and_corrects_a_long_club(ctx):
    """The intake missed the lie; code reads it from the words, every tool runs on the lie's bag,
    and a club that won't get out is swapped for the aim search's."""
    m = Scripted(intake=[q(hole="1", position="yards_out", yards_out=150)],
                 strategist=[{**PLAN, "club": "Driver", "reasons": ["Driver gets you closest"]}])
    p = CaddiePipeline(ctx, m, approve_plan=True)
    r = p.ask("150 out on 1, it's deep in the rough")
    assert r.query.lie == "deep_rough" and r.lie.clubs == ["7i", "PW"]
    assert r.facts.startswith("Lie: deep rough. Won't get out cleanly: Driver.\nClubs that work from here: 7i, PW.")
    assert "longest club 7i (carry 120)" in r.facts  # the shot tool ran on the lie's carries
    assert 'pick only from "Clubs that work from here"' in m.seen[-1][1]
    d = r.decision
    assert d.club == "PW" and d.play == "lay_up" and d.reasons == ["the Driver won't get the ball out of this lie"]
    assert r.stages[-1].detail["lie_corrected"] == "Driver -> PW" and r.text.startswith("Plan: **PW**, about ")
    assert p.state.lie == "deep_rough"


def test_lie_stays_with_the_ball_and_a_gap_clears_the_trees(ctx):
    m = Scripted(intake=[q(hole="1", position="yards_out", yards_out=150, lie="light_rough", blocked="trees"),
                         q(hole="1", position="same", club="7 iron", intent="club_check"),
                         q(hole="1", position="same"),
                         q(hole="1", position="yards_out", yards_out=120)],
                 strategist=[PLAN, PLAN, PLAN, PLAN])
    p = CaddiePipeline(ctx, m)
    m.replies["writer"] = [notes("a")] * 4
    r = p.ask("150 out on 1, stuck behind a tree")
    assert r.lie.clubs == ["7i"] and "low punch" in r.facts
    r = p.ask("is it a 7 iron?")  # same spot: still behind the tree
    assert r.resolved.blocked == "trees" and r.lie is not None
    r = p.ask("actually I have a gap through the trees")
    assert r.resolved.blocked == "clear" and r.resolved.lie == "light_rough" and r.lie.clubs == ["7i", "PW"]
    r = p.ask("now 120 out")  # the ball moved: a new lie, unknown until said
    assert r.resolved.lie == "unknown" and r.lie is None and "Lie:" not in r.facts


def test_asked_club_the_lie_rules_out(ctx):
    m = Scripted(intake=[q(hole="1", position="yards_out", yards_out=150, club="driver", intent="club_check",
                           lie="deep_rough")], strategist=[PLAN])
    r = CaddiePipeline(ctx, m, approve_plan=True).ask("150 out on 1 in deep rough, can I hit driver?")
    assert "Asked about the Driver: it won't get the ball out from here." in r.facts
    assert all(a.get("club") is None for t, a, *_ in r.tool_outputs if t == "shot")
    assert r.decision.club == "7i"


# ---- the consult step: the deciding agent may call try_club / safer_target -------------

def tool_use(*calls):
    """A consult reply that calls tools: (name, args) pairs."""
    tc = [ToolCall(f"t{i}", name, args) for i, (name, args) in enumerate(calls)]
    return ChatResult("", tc, {"role": "assistant", "content": "", "tool_calls": [c.name for c in tc]}, 400, 20, 0.01,
                      "tool_use")


DRIVE = {"club": "Driver", "target": "down the hole line", "play": "attack", "reasons": [], "risk": "water"}


def test_consult_checks_a_club_and_a_safer_target_then_decides(ctx):
    m = Scripted(intake=[q(hole="1", position="tee", intent="tee_plan")],
                 agent=[tool_use(("try_club", {"club": "pitching wedge"}), ("safer_target", {})), "ready"],
                 strategist=[{**DRIVE, "club": "7i", "play": "safe", "target": "the fairway"}],
                 writer=[notes("7-iron to the fairway.")])
    p = CaddiePipeline(ctx, m, split=True)
    r = p.ask("how do I play 1?")
    assert r.error is None and r.decision.club == "7i"
    assert ("\nChecked before deciding:\nWith the PW: PW (carry 115), the pin is out of reach in one shot.\n"
            "Safer target: about 150 yd, straight down the hole line with the 7i.") in r.facts
    assert "Safer target: about 150 yd, straight down the hole line with the 7i." in r.facts
    # the tools ran at the resolved spot (the tee): the agent picks the club, never the position
    assert [(n, a.get("club"), a.get("miss_weight")) for n, a, *_ in r.tool_outputs][2:] == \
        [("shot", "PW", None), ("aim", None, 3.0)]
    assert all(a["yards_out"] is None and a["hole"] == "1" for _, a, *_ in r.tool_outputs[2:])
    consult = [x for x in m.seen if x[0] == "agent"]
    assert len(consult) == 2 and "try_club" in consult[0][1] and "Best target" in consult[0][1]
    assert [x["content"].split(":")[0] for x in consult[1][2] if x["role"] == "tool"] == ["With the PW", "Safer target"]
    assert "Checked before deciding" in next(x[1] for x in m.seen if x[0] == "strategist")
    assert "Checked before deciding" in next(x[1] for x in m.seen if x[0] == "writer")
    names = [s.name for s in r.stages]
    assert names == ["intake", "resolve", "tools", "fact sheet", "consult", "consult: try_club",
                     "consult: safer_target", "consult", "strategist", "writer"]
    assert r.stages[4].detail["calls"] == ['try_club({"club": "pitching wedge"})', "safer_target({})"]


def test_consult_without_a_tool_call_leaves_the_facts_alone(ctx):
    m = Scripted(intake=[q(hole="1", position="yards_out", yards_out=150)], agent=["ready"],
                 advisor=[advice("7-iron, centre of the green.")])
    p = CaddiePipeline(ctx, m, split=False)
    r = p.ask("150 out on 1")
    assert r.error is None and "Checked before deciding" not in r.facts
    assert [s for s, *_ in m.seen] == ["intake", "agent", "advisor"]
    assert "Decide the shot and fill in" in m.seen[1][1]  # the merged design consults the advisor


def test_consult_bad_club_and_model_failure(ctx):
    from ai_caddie.caddie.llm import ClaudeCodeModel, LLMError

    m = Scripted(intake=[q(hole="1", position="yards_out", yards_out=150)],
                 agent=[tool_use(("try_club", {"club": "3 wood"})), "ready"], strategist=[PLAN],
                 writer=[notes("7-iron.")])
    r = CaddiePipeline(ctx, m).ask("150 out on 1")
    assert r.error is None and "Checked before deciding" not in r.facts
    tool_msg = next(x for x in m.seen[2][2] if x["role"] == "tool")
    assert tool_msg["content"].startswith("No 3 wood in the bag. Clubs: Driver, 7i, PW.")

    class Down(Scripted):
        def chat(self, system, messages, tools=None, schema=None):
            if tools:
                raise LLMError("model does not support tools")
            return super().chat(system, messages, tools, schema)

    m = Down(intake=[q(hole="1", position="yards_out", yards_out=150)], strategist=[PLAN], writer=[notes("7-iron.")])
    r = CaddiePipeline(ctx, m).ask("150 out on 1")
    assert r.error is None and r.card["club"] == "7i"
    assert next(s for s in r.stages if s.name == "consult").detail["error"] == "model does not support tools"

    class NoTools(Scripted):  # like claude-code: the consult is skipped, the pipeline goes on
        supports_tools = False

    m = NoTools(intake=[q(hole="1", position="yards_out", yards_out=150)], strategist=[PLAN], writer=[notes("7-iron.")])
    r = CaddiePipeline(ctx, m).ask("150 out on 1")
    assert r.error is None and [s for s, *_ in m.seen] == ["intake", "strategist", "writer"]
    consult = next(s for s in r.stages if s.name == "consult")
    assert consult.kind == "code" and "can't call tools" in consult.detail["skipped"]
    assert not ClaudeCodeModel().supports_tools


def test_consult_safer_target_stays_out_of_a_later_safer_search(ctx):
    """A safer target found in the consult is in the plan's facts, but the golfer's own "safer" starts again
    from the best target, so the sheet never shows two safer targets."""
    m = Scripted(intake=[q(hole="1", position="tee", intent="tee_plan")],
                 agent=[tool_use(("safer_target", {})), "ready"], strategist=[DRIVE, DRIVE])
    p = CaddiePipeline(ctx, m, approve_plan=True)
    r = p.ask("how do I play 1?")
    assert "Safer target" in r.facts and "Safer target" not in p.pending.base_facts
    r = p.resume("safer")
    assert r.facts.count("Safer target:") == 1 and r.decision.club == "7i"
