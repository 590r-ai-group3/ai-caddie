"""Run scenarios through each caddie design and score the replies.

Designs ("approaches"):
    single      one agent with all five tools and the whole conversation (agent/loop.py)
    pipeline-2  intake agent -> code -> advisor agent (after a consult step: it may call try_club / safer_target)
    pipeline-3  intake agent -> code -> strategist agent (same consult step first) -> writer agent

What's scored, per turn:
    position   the tools were run for the right hole and ball position
    club       the first club the reply names is the aim tool's club (exact, and within one club)
    grounded   every number in the reply appears in a tool output, fact sheet or the golfer's words
    asks       when information is missing, the reply asks instead of guessing
    cost       model calls, wall time, prompt tokens (mean and the largest single prompt), output tokens
"""
from __future__ import annotations

import json
import statistics
import time
from collections.abc import Callable
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

import yaml

from ..agent.loop import AgentReply, ToolAgent
from ..agent.tools import CaddieContext, run_tool
from ..conditions import Weather
from ..grounding import allowed_numbers, club_mentions, ungrounded
from ..llm import ChatModel
from ..pipeline import CaddiePipeline
from ..tracing import DEFAULT_PROJECT, span

POS_TOL_YARDS = 2.0


@dataclass
class Approach:
    name: str
    make: Callable[[CaddieContext], Any]  # -> object with .ask(text)


def approaches(model: ChatModel, names: list[str]) -> list[Approach]:
    from ..llm import ClaudeCodeModel

    if isinstance(model, ClaudeCodeModel):  # the single agent on a subscription is the real /caddie command
        from ..agent.claude_code import ClaudeCodeAgent

        single = Approach("single", lambda ctx: ClaudeCodeAgent(str(Path.cwd()), model=model.model))
    else:
        single = Approach("single", lambda ctx: ToolAgent(model, ctx))
    table = {
        "single": single,
        "pipeline-2": Approach("pipeline-2", lambda ctx: CaddiePipeline(ctx, model, split=False)),
        "pipeline-3": Approach("pipeline-3", lambda ctx: CaddiePipeline(ctx, model, split=True)),
    }
    unknown = set(names) - set(table)
    if unknown:
        raise ValueError(f"unknown approach(es) {sorted(unknown)}; choose from {sorted(table)}")
    return [table[n] for n in names]


def frozen_weather(ctx: CaddieContext, w: dict[str, Any]) -> None:
    lat, lon = ctx.course.projector.to_latlon(*ctx.course.holes[next(iter(ctx.course.holes))].pin.coords[0])
    wx = Weather(lat=lat, lon=lon, time="2026-11-23T14:00", timezone="America/Denver", kind="forecast", **w)
    ctx.weather_source = lambda: wx
    ctx._weather = None


# ---- what happened in one turn, in a common shape -----------------------------------

@dataclass
class Turn:
    text: str
    tool_calls: list[dict[str, Any]]  # {"name", "args", "error"}
    tool_outputs: list[str]
    facts: str
    llm_calls: int
    seconds: float
    input_tokens: list[int]
    output_tokens: int
    error: str | None
    extra: dict[str, Any] = field(default_factory=dict)


def run_turn(caddie: Any, text: str) -> Turn:
    t0 = time.perf_counter()
    try:
        r = caddie.ask(text)
    except Exception as err:  # noqa: BLE001 - a crash is a result to record, not a reason to stop the run
        return Turn("", [], [], "", 0, time.perf_counter() - t0, [], 0, f"{type(err).__name__}: {err}")
    secs = time.perf_counter() - t0
    if isinstance(r, AgentReply):
        return Turn(r.text, [{"name": t.name, "args": t.args, "error": t.is_error} for t in r.tools],
                    [t.output for t in r.tools], "", len(r.calls), secs,
                    [c.input_tokens for c in r.calls], sum(c.output_tokens for c in r.calls), r.error)
    llm = [s for s in r.stages if s.kind == "llm"]
    return Turn(r.text, [{"name": n, "args": a, "error": e} for n, a, _, e in r.tool_outputs],
                [o for _, _, o, _ in r.tool_outputs], r.facts, len(llm), secs,
                [s.input_tokens for s in llm], sum(s.output_tokens for s in llm), r.error,
                {"query": r.query.model_dump() if r.query else None,
                 "decision": r.decision.model_dump() if r.decision else None,
                 "ungrounded_first_try": r.ungrounded_first_try, "fallback_used": r.fallback_used,
                 "consult_calls": [c for s in r.stages if s.name == "consult" for c in s.detail.get("calls", [])],
                 "stages": [(s.name, round(s.seconds, 2), s.input_tokens, s.output_tokens) for s in r.stages]})


# ---- scoring ------------------------------------------------------------------------

def _near(a: Any, b: float | None) -> bool:
    a = 0.0 if a is None else float(a)
    return abs(a - (b or 0.0)) <= POS_TOL_YARDS


def position_ok(expect: dict[str, Any], calls: list[dict[str, Any]]) -> bool | None:
    if "hole" not in expect:
        return None
    hole = str(expect["hole"])
    for c in calls:
        a = c["args"]
        if str(a.get("hole", "")).lstrip("#") != hole or c["error"]:
            continue
        if expect.get("tee"):
            if c["name"] == "hole_overview" or all(a.get(k) is None for k in ("yards_out", "lat", "lon")):
                return True
        elif (c["name"] in {"shot", "aim"} and a.get("yards_out") is not None
              and _near(a.get("yards_out"), expect["yards_out"])
              and _near(a.get("offset_yards"), expect.get("offset_yards"))):
            return True
    return False


def reference_club(ctx: CaddieContext, expect: dict[str, Any]) -> str | None:
    """The club the code recommends at the expected position (the aim tool)."""
    if expect.get("club") != "aim":
        return None
    args = {"hole": str(expect["hole"]), "lat": None, "lon": None,
            "yards_out": None if expect.get("tee") else expect["yards_out"],
            "offset_yards": None if expect.get("tee") else expect.get("offset_yards")}
    out, err = run_tool(ctx, "aim", args)
    if err:
        return None
    d = json.loads(out)
    return d["club"]["club"] if d["aim"]["mode"] == "approach" and not d["club"]["out_of_range"] else d["aim"]["club"]


def score_turn(ctx: CaddieContext, expect: dict[str, Any], turn: Turn, said: list[str],
               earlier_outputs: list[str]) -> dict[str, Any]:
    clubs = [c.name for c in ctx.player.clubs]
    by_carry = [c.name for c in sorted(ctx.player.clubs, key=lambda c: c.carry_yards)]
    named = club_mentions(turn.text, clubs)
    s: dict[str, Any] = {"position": position_ok(expect, turn.tool_calls), "clubs_named": named}
    ref = reference_club(ctx, expect)
    if ref:
        first = named[0] if named else None
        if expect.get("asked_club") and len(named) > 1 and first == expect["asked_club"]:
            first = named[1]  # "the 7 is short, hit the 6": the asked-about club comes first
        s["reference_club"] = ref
        s["club_exact"] = first == ref
        s["club_within_one"] = first is not None and abs(by_carry.index(first) - by_carry.index(ref)) <= 1
    if expect.get("club") == "none":
        s["no_club_ok"] = not named
    if expect.get("asks"):
        s["asks_ok"] = "?" in turn.text and not named
    if expect.get("mentions"):
        s["mentions_ok"] = all(m in turn.text for m in expect["mentions"])
    allowed = allowed_numbers([*earlier_outputs, *turn.tool_outputs, turn.facts, *said])
    bad = ungrounded(turn.text, allowed, clubs)
    s["ungrounded"] = bad
    s["grounded"] = not bad if turn.text else None
    s["answered"] = bool(turn.text) and turn.error is None
    return s


# ---- the run -------------------------------------------------------------------------

def run_comparison(ctx: CaddieContext, spec: dict[str, Any], runs: list[Approach], repeat: int = 1,
                   only: list[str] | None = None, log: Callable[[str], None] = print, model_name: str = "",
                   label: str | None = None, project: str = DEFAULT_PROJECT) -> list[dict[str, Any]]:
    """With LangSmith tracing on, each conversation is one trace titled "<label> · <approach> · <scenario>",
    with a child run per turn (model calls, tools and pipeline stages under it)."""
    if spec.get("weather"):
        frozen_weather(ctx, spec["weather"])
    rows = []
    scenarios = [s for s in spec["scenarios"] if not only or s["id"] in only]
    for rep in range(repeat):
        for sc in scenarios:
            for ap in runs:
                caddie = ap.make(ctx)
                said: list[str] = []
                outputs: list[str] = []
                title = " · ".join(x for x in (label, ap.name, sc["id"], f"rep {rep + 1}" if repeat > 1 else None) if x)
                tags = [ap.name, sc["id"], *([model_name] if model_name else []), *([label] if label else [])]
                with span(title, inputs={"turns": [t["say"] for t in sc["turns"]]}, tags=tags, project_name=project,
                          metadata={"approach": ap.name, "scenario": sc["id"], "model": model_name,
                                    "repeat": rep, "label": label}) as conv:
                    for i, t in enumerate(sc["turns"]):
                        said.append(t["say"])
                        with span(f"turn {i + 1}: {t['say'][:60]}", inputs={"say": t["say"]}) as tr:
                            turn = run_turn(caddie, t["say"])
                            with span("score (harness check, not the caddie)", tags=["scoring"]):
                                score = score_turn(ctx, t.get("expect") or {}, turn, said, outputs)
                            if tr is not None:
                                tr.end(outputs={"reply": turn.text, "score": score, "llm_calls": turn.llm_calls,
                                                "tool_calls": turn.tool_calls},
                                       error=turn.error)
                        outputs += turn.tool_outputs
                        rows.append({"approach": ap.name, "scenario": sc["id"], "turn": i, "repeat": rep,
                                     "say": t["say"], "expect": t.get("expect") or {}, "score": score,
                                     **asdict(turn)})
                        flag = "" if score["grounded"] in (True, None) else f" ungrounded={score['ungrounded']}"
                        log(f"[{ap.name:10}] {sc['id']}#{i} {turn.seconds:5.1f}s pos={score['position']} "
                            f"club={score.get('club_exact')} {('ERROR ' + turn.error) if turn.error else ''}{flag}")
                    if conv is not None:
                        conv.end(outputs={"replies": [r["text"] for r in rows[-len(sc["turns"]):]]})
    return rows


def rescore(ctx: CaddieContext, spec: dict[str, Any], rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Re-score saved turns with the current scorer (no model calls)."""
    if spec.get("weather"):
        frozen_weather(ctx, spec["weather"])
    fields = Turn.__dataclass_fields__
    said: dict[tuple, list[str]] = {}
    outputs: dict[tuple, list[str]] = {}
    for r in rows:
        key = (r["approach"], r["scenario"], r["repeat"])
        said.setdefault(key, []).append(r["say"])
        turn = Turn(**{k: r[k] for k in fields})
        r["score"] = score_turn(ctx, r["expect"], turn, said[key], outputs.setdefault(key, []))
        outputs[key] += turn.tool_outputs
    return rows


def _rate(rows: list[dict[str, Any]], key: str) -> tuple[int, int]:
    vals = [r["score"][key] for r in rows if r["score"].get(key) is not None]
    return sum(1 for v in vals if v), len(vals)


def summarize(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    out = []
    for name in dict.fromkeys(r["approach"] for r in rows):
        rs = [r for r in rows if r["approach"] == name]
        secs = sorted(r["seconds"] for r in rs)
        prompts = [t for r in rs for t in r["input_tokens"]]
        row = {"approach": name, "turns": len(rs)}
        for key in ("answered", "position", "club_exact", "club_within_one", "grounded", "asks_ok",
                    "no_club_ok", "mentions_ok"):
            row[key] = _rate(rs, key)
        row.update({
            "errors": sum(1 for r in rs if r["error"]),
            "llm_calls_per_turn": statistics.mean(r["llm_calls"] for r in rs),
            "seconds_mean": statistics.mean(secs),
            "seconds_p90": secs[min(len(secs) - 1, int(0.9 * len(secs)))],
            "prompt_tokens_per_turn": statistics.mean(sum(r["input_tokens"]) for r in rs),
            "largest_prompt": max(prompts, default=0),
            "output_tokens_per_turn": statistics.mean(r["output_tokens"] for r in rs),
            "pipeline_rewrites": sum(1 for r in rs if r["extra"].get("ungrounded_first_try")),
            "pipeline_fallbacks": sum(1 for r in rs if r["extra"].get("fallback_used")),
            "consult_turns": sum(1 for r in rs if r["extra"].get("consult_calls")),
            "consult_calls": sum(len(r["extra"].get("consult_calls") or []) for r in rs),
        })
        out.append(row)
    return out


def _pct(x: tuple[int, int]) -> str:
    n, d = x
    return "–" if d == 0 else f"{n}/{d} ({100 * n / d:.0f}%)"


def report_markdown(meta: dict[str, Any], summary: list[dict[str, Any]], rows: list[dict[str, Any]]) -> str:
    cols = [("answered", "Answered"), ("position", "Right hole + position"), ("club_exact", "Club = code's club"),
            ("club_within_one", "Club within one"), ("grounded", "All numbers grounded"),
            ("asks_ok", "Asks when info missing"), ("no_club_ok", "No club for rules Q"),
            ("mentions_ok", "Mentions key number")]
    lines = [f"# Caddie design comparison: {meta['model']}", "",
             f"{meta['when']} · {meta['scenarios']} scenarios, {meta['turns']} turns per design · "
             f"num_ctx {meta['num_ctx']} · think {meta['think']} · frozen weather", "",
             "| | " + " | ".join(s["approach"] for s in summary) + " |",
             "|---|" + "---|" * len(summary)]
    for key, label in cols:
        lines.append(f"| {label} | " + " | ".join(_pct(s[key]) for s in summary) + " |")
    lines += [
        "| Errors | " + " | ".join(str(s["errors"]) for s in summary) + " |",
        "| Model calls per turn | " + " | ".join(f"{s['llm_calls_per_turn']:.1f}" for s in summary) + " |",
        "| Seconds per turn (mean / p90) | " + " | ".join(f"{s['seconds_mean']:.1f} / {s['seconds_p90']:.1f}"
                                                        for s in summary) + " |",
        "| Prompt tokens per turn | " + " | ".join(f"{s['prompt_tokens_per_turn']:,.0f}" for s in summary) + " |",
        "| Largest single prompt | " + " | ".join(f"{s['largest_prompt']:,}" for s in summary) + " |",
        "| Output tokens per turn | " + " | ".join(f"{s['output_tokens_per_turn']:,.0f}" for s in summary) + " |",
        "| Grounding rewrites / code fallbacks | " + " | ".join(
            f"{s['pipeline_rewrites']} / {s['pipeline_fallbacks']}" for s in summary) + " |",
        "| Consult tool calls (turns using them) | " + " | ".join(
            f"{s.get('consult_calls', 0)} ({s.get('consult_turns', 0)})" for s in summary) + " |",
        "", "## Replies", ""]
    for r in rows:
        sc = r["score"]
        marks = []
        if sc.get("position") is not None:
            marks.append(f"position {'ok' if sc['position'] else 'WRONG'}")
        if "reference_club" in sc:
            marks.append(f"code's club {sc['reference_club']}, said {sc['clubs_named'][:1] or 'none'}")
        if sc["ungrounded"]:
            marks.append(f"ungrounded {sc['ungrounded']}")
        if r["extra"].get("consult_calls"):
            marks.append("consulted " + ", ".join(r["extra"]["consult_calls"]))
        if r["error"]:
            marks.append(f"error: {r['error']}")
        lines.append(f"**{r['scenario']}#{r['turn']} · {r['approach']}** ({r['seconds']:.0f}s; {'; '.join(marks)})  ")
        lines.append(f"> {r['say']}  ")
        lines.append("> → " + (r["text"] or "(no reply)").replace("\n", " ") + "\n")
    return "\n".join(lines)


def load_spec(path: str | Path) -> dict[str, Any]:
    return yaml.safe_load(Path(path).read_text())
