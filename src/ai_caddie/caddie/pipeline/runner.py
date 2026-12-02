"""The sequential caddie: intake agent -> code (resolve, tools, fact sheet) -> strategist agent -> writer agent -> grounding check.

    split=True         three agents: intake, strategist (structured decision), writer
    split=False        two agents: intake, advisor (decides and writes in one call)
    approve_plan=True  the golfer approves (or changes) the strategist's plan before the writer runs
    competition=True   Rule 4.3: distances, forecast and bag only, no advice

Before a shot decision the strategist (or advisor) gets a "consult" step: it may call two narrow tools,
try_club and safer_target, to check its thinking. Code still picks and runs the main tools and writes the
fact sheet; the consult's results are added to the facts as extra lines. A model that can't call tools
(claude-code) skips it.
    rules=RulesChat    Rules questions (intent rules) go to the Rules official, a RAG over the Rule book

Each agent sees one short prompt and nothing else: no tool definitions (except the
optional consult step), no raw tool JSON, no chat history. What carries over between questions (hole, ball
position) lives in RoundState, in code. That keeps every prompt small, which is
the point on a local model with a short context window.
"""
from __future__ import annotations

import dataclasses
import json
import re
import time
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from pydantic import BaseModel, ValidationError

from ..agent.tools import CaddieContext, _schema, run_tool
from ..competition import DISTANCE_ONLY, NOTICE
from ..grounding import allowed_numbers, club_mentions, ungrounded
from ..lie import lie_bag
from ..llm import ChatModel, ChatResult, LLMError, parse_json
from ..tracing import _jsonable, span
from . import prompts
from .facts import (
    _bag_club,
    _carry,
    _club_line,
    _hazards,
    aim_club,
    aim_where,
    chances,
    fact_sheet,
    facts_aim,
    gather,
    remember,
    resolve,
    sanity,
)
from .models import (
    Advice,
    Decision,
    PipelineReply,
    Resolved,
    RoundState,
    ShotNotes,
    ShotQuery,
    Stage,
)

DECIDES = {"shot_advice", "tee_plan", "club_check"}  # intents that get a strategist decision

# The consult step's tools. Code fills in the hole and the ball position from the
# resolved question, so the agent can only vary the club or ask for less risk, never move the ball.
CONSULT_TOOLS: list[dict[str, Any]] = [
    {
        "name": "try_club",
        "description": ("Numbers for one club from the bag at the ball's current spot: its carry, whether it has "
                        "yards to spare or comes up short of the pin, and hazards within its reach."),
        "input_schema": _schema({"club": {"type": "string", "description": "A club from the bag, e.g. \"6i\"."}}),
    },
    {
        "name": "safer_target",
        "description": ("A lower-risk target than the best one in the facts: where to aim, the club, its "
                        "plays-like distance and the chance of each outcome. Call again for a still safer one."),
        "input_schema": _schema({}),
    },
]
MAX_CONSULT_ROUNDS = 2  # model calls in the consult step; tool calls in the last round still run


def strict_schema(model: type[BaseModel]) -> dict[str, Any]:
    """A pydantic model's JSON schema with every field required and no extras (what strict
    structured output on the API wants; Ollama is happy with it too)."""
    def fix(s: Any) -> Any:
        if isinstance(s, dict):
            s = {k: fix(v) for k, v in s.items() if k not in {"title", "default"}}
            if s.get("type") == "object" and "properties" in s:
                s["required"] = list(s["properties"])
                s["additionalProperties"] = False
        elif isinstance(s, list):
            s = [fix(v) for v in s]
        return s

    return fix(model.model_json_schema())


def field_guide(model: type[BaseModel]) -> str:
    lines = []
    for name, f in model.model_fields.items():
        t = getattr(f.annotation, "__name__", None) or str(f.annotation).replace("typing.", "")
        lines.append(f"- {name} ({t}): {f.description or ''}".rstrip(": "))
    return "\n".join(lines)


# Short replies to a plan that is waiting for approval (typed instead of using the buttons).
_APPROVE = re.compile(r"(y|yes|yep|yeah|ok|okay|approved?|go|go ahead|sounds good|do it|let'?s go|good|perfect)[\s.!]*",
                      re.IGNORECASE)
_CANCEL = re.compile(r"(no|nope|cancel|skip|scrap it|never ?mind)[\s.!]*", re.IGNORECASE)
_SAFER = re.compile(r"\b(safer|play (it )?safe|more conservative|less (risk|risky|aggressive)|lay ?up|bail out|"
                    r"stay away from|away from (the )?(water|bunkers?|trees|hazards?|trouble))\b", re.IGNORECASE)
_CLUB_STEP = re.compile(r"\b(?:(club|go) (down|up)|(down|up) (a|one) club|(less|more) club)\b", re.IGNORECASE)
_SAFER_WEIGHTS = (1.5, 2.0, 3.0, 5.0, 8.0)  # miss_weight steps for each "safer" (see StrategyConfig.miss_weight)
_TROUBLE = ("water", "out_of_bounds", "bunker", "trees")
_RISK = {"attack": 2, "safe": 1, "info": 1, "lay_up": 0}


@dataclass
class _Pending:
    """A plan waiting for the golfer, and what the writer needs once they answer."""

    reply: PipelineReply
    text: str  # the golfer's question
    allowed: list[float]
    since: float  # perf_counter when the plan went out
    base_facts: str = ""  # the fact sheet before any safer target was added
    weight: float = 1.0  # miss_weight of the target on the table
    aim: dict[str, Any] | None = None  # the aim result on the table (best target, then each safer one)
    ctx: CaddieContext | None = None  # the context the plan was made in (with the lie's bag, if any)


def _aim_output(reply: PipelineReply) -> tuple[dict[str, Any], dict[str, Any]] | None:
    """The aim tool's (args, result) from this reply's tools, if it ran and worked."""
    for name, args, text, err in reply.tool_outputs:
        if name == "aim" and not err:
            return args, json.loads(text)
    return None


def _trouble(d: dict[str, Any]) -> float:
    """Chance (0-1) that an aim result finishes in a bunker, the trees, water or out of bounds."""
    return sum(d["aim"]["outcomes"].get(k, 0.0) for k in _TROUBLE)


def _safer_than(a: dict[str, Any], b: dict[str, Any]) -> bool:
    """`a` is a safer target than `b` in a way a golfer would notice: at least 5 points less trouble."""
    return _trouble(b) - _trouble(a) >= 0.05


def find_safer(ctx: CaddieContext, args: dict[str, Any], than: dict[str, Any],
               weight: float = 1.0) -> tuple[float, dict[str, Any]] | None:
    """The aim search again, weighing misses more each step past `weight`, until it finds a target with clearly
    less trouble than `than`. None when no step does (it's already the safe one) or the tool fails."""
    for w in (w for w in _SAFER_WEIGHTS if w > weight):
        text, err = run_tool(ctx, "aim", {**args, "miss_weight": w})
        if err:
            return None
        out = json.loads(text)
        out.pop("_ellipses", None)
        if _safer_than(out, than):
            return w, out
    return None


def plan_text(d: Decision) -> str:
    """The plan as the golfer sees it before approving (built in code, from the checked decision)."""
    play = {"attack": "attack", "safe": "play safe", "lay_up": "lay up", "info": ""}[d.play]
    lines = [f"Plan: **{d.club}**, {d.target.rstrip('.')}" + (f" ({play})" if play else "") + "."]
    lines += [f"- {r.rstrip('.')}." for r in d.reasons]
    if d.risk:
        lines.append(f"Avoid: {d.risk.rstrip('.')}.")
    lines.append("Approve it, pick another club, or ask for a safer play.")
    return "\n".join(lines)


_PLAY = {"attack": "attack", "safe": "play safe", "lay_up": "lay up", "info": ""}


def shot_card(d: Decision, notes: ShotNotes | None = None, plan: bool = False) -> dict[str, Any]:
    """The shot at a glance, for the UI: club and aim up top, then what to keep in mind, why, and what to avoid.
    `plan`: the strategist's plan, waiting for the golfer (no notes yet)."""
    def clean(x: str) -> str:
        return x.strip().rstrip(".")

    return {"club": d.club, "aim": clean(d.target), "play": d.play, "play_label": _PLAY[d.play],
            "summary": notes.summary.strip() if notes and notes.summary.strip() else None,
            "keep_in_mind": [clean(x) for x in (notes.keep_in_mind if notes else []) if x.strip()],
            "why": [clean(x) for x in d.reasons if x.strip()], "avoid": clean(d.risk) if d.risk else None,
            "plan": plan}


def card_text(c: dict[str, Any]) -> str:
    """The card as plain markdown (the CLI, logs and any client that doesn't draw cards)."""
    lines = [f"**{c['club']}** · {c['aim']}" + (f" · {c['play_label']}" if c["play_label"] else "")]
    if c["summary"]:
        lines.append(c["summary"])
    for title, key in (("Keep in mind", "keep_in_mind"), ("Why", "why")):
        if c[key]:
            lines += [f"{title}:", *(f"- {x}." for x in c[key])]
    if c["avoid"]:
        lines.append(f"Avoid: {c['avoid']}.")
    return "\n".join(lines)


def rules_text(res: Any) -> str:
    """The Rules official's answer as plain chat text (the web UI renders the structured reply instead)."""
    a = res.answer
    lines = [a.get("answer") or ""]
    for o in a.get("options") or []:
        lines.append(f"- **{o['name']}** ({o['penalty']}): {o['procedure']}")
    if a.get("clarifying_question"):
        lines.append(a["clarifying_question"])
    cited = [s["id"] for s in res.sources if s["cited"]]
    if cited:
        lines.append("Rules: " + ", ".join(cited))
    return "\n".join(x for x in lines if x)


class CaddiePipeline:
    """`approve_plan`: stop after the strategist and wait for the golfer (resume() or a short typed reply).
    It needs a structured decision, so it runs strategist + writer even when split is False.
    `competition`: Rule 4.3 mode, distances, forecast and bag only (see ..competition).
    `rules`: a rules_chat.RulesChat; Rules questions get its cited answer for the hole and the ball's lie
    (still on in competition mode: the Rules are public information, not advice).
    Every shot decision starts with a consult step, where the strategist (or advisor) may call try_club and
    safer_target (CONSULT_TOOLS); see _consult."""

    def __init__(self, ctx: CaddieContext, intake: ChatModel, strategist: ChatModel | None = None,
                 writer: ChatModel | None = None, split: bool = True, approve_plan: bool = False,
                 competition: bool = False, rules: Any = None) -> None:
        self.ctx = ctx
        self.rules = rules
        self.last_rules = False  # the last question went to the Rules official (for follow-ups)
        self.intake_model = intake
        self.strategist_model = strategist or intake
        self.writer_model = writer or self.strategist_model
        self.split = split
        self.approve_plan = approve_plan
        self.competition = competition
        self.state = RoundState()
        self.pending: _Pending | None = None

    @property
    def name(self) -> str:
        return "pipeline-3" if self.split else "pipeline-2"

    @property
    def clubs(self) -> list[str]:
        return [c.name for c in self.ctx.player.clubs]

    def reset(self, ctx: CaddieContext | None = None) -> None:
        if ctx is not None:
            self.ctx = ctx
        self.state = RoundState()
        self.pending = None
        self.last_rules = False  # the Rules official's own thread is shared with the UI's Rules tab: kept

    # ---- stages -----------------------------------------------------------------

    def _llm(self, reply: PipelineReply, stage: str, model: ChatModel, system: str, user: str,
             schema: dict[str, Any] | None = None, history: list[dict[str, Any]] | None = None) -> ChatResult:
        msgs = [*(history or []), {"role": "user", "content": user}]
        with span(stage, inputs={"user": user}, tags=["llm-stage"]) as run:
            r = model.chat(system, msgs, schema=schema)
            if run is not None:
                run.end(outputs={"text": r.text})
        reply.stages.append(Stage(stage, "llm", r.seconds, r.input_tokens, r.output_tokens,
                                  {"model": model.name, "prompt_chars": len(system) + len(user)}))
        return r

    def _structured(self, reply: PipelineReply, stage: str, model: ChatModel, system: str, user: str,
                    out: type[BaseModel]) -> Any:
        """A structured call, validated with pydantic; one retry on bad JSON.

        The field list goes in the prompt too: Ollama enforces the schema as a grammar but never
        shows the model the field descriptions."""
        schema = strict_schema(out)
        system = f"{system}\nReply with a JSON object with these fields:\n{field_guide(out)}"
        r = self._llm(reply, stage, model, system, user, schema)
        try:
            return out.model_validate(parse_json(r))
        except (LLMError, ValidationError) as err:
            r = self._llm(reply, stage + " (retry)", model, system,
                          f"{user}\n\nYour last reply was not valid ({str(err)[:200]}). Reply with JSON only.", schema)
            return out.model_validate(parse_json(r))

    def _code(self, reply: PipelineReply, stage: str, fn: Callable[[], Any], **detail: Any) -> Any:
        t0 = time.perf_counter()
        with span(stage, inputs=detail, tags=["code-stage"]) as run:
            result = fn()
            if run is not None:
                run.end(outputs={"result": _jsonable(result)})
        reply.stages.append(Stage(stage, "code", time.perf_counter() - t0, detail=detail))
        return result

    # ---- the run -----------------------------------------------------------------

    def ask(self, text: str, ball: dict[str, float] | None = None, hole: str | None = None) -> PipelineReply:
        """`ball` ({lat, lon}) and `hole`: what the UI map shows, if anything."""
        if self.pending is not None:
            if action := self._plan_answer(text):
                return self.resume(*action)
            self.pending = None  # a new question: the waiting plan lapses
        if hole and hole != self.state.hole:
            self.state = RoundState(hole=str(hole))  # the map moved to another hole: start it from the tee
        reply = PipelineReply(text="", competition=self.competition)
        try:
            self._run(reply, text, ball)
        except (LLMError, ValidationError) as err:
            reply.error = f"{type(err).__name__}: {str(err)[:300]}"
            reply.text = reply.text or "Sorry, I didn't catch that. Can you say it again with the hole and distance?"
            self.pending = None
        return reply

    def _run(self, reply: PipelineReply, text: str, ball: dict[str, float] | None) -> None:
        ctx = self.ctx
        player = ctx.player.name
        # 1. intake agent: message -> form
        q: ShotQuery = self._structured(
            reply, "intake", self.intake_model,
            prompts.INTAKE.format(state=self.state.describe() + (" The golfer has marked their ball on the map."
                                                                  if ball else "")
                                  + (" The last question was a Rules question." if self.last_rules else "")),
            text, ShotQuery)
        q = sanity(q, text, self.state)
        reply.query = q
        # 2. code: fill in from the round state, apply relative moves, decide whether to ask
        r: Resolved = self._code(reply, "resolve", lambda: resolve(q, self.state, ctx, ball))
        reply.resolved = r
        if r.clarify:
            reply.text = r.clarify
            return
        if r.intent == "other" and self.last_rules and self.rules is not None:
            r.intent = "rules"  # a short follow-up to a Rules answer ("they're red stakes")
        self.last_rules = r.intent == "rules"
        if r.intent == "rules":
            self._rules(reply, text, r, ball)
            return
        if r.intent == "other":
            reply.text = prompts.OTHER
            return
        remember(self.state, r)
        # 2b. competition mode: distances only, said by code (no agent sees a question it could advise on)
        if self.competition and r.intent in DISTANCE_ONLY:
            reply.tool_outputs = self._code(reply, "tools", lambda: gather(ctx, r, distances_only=True))
            reply.facts = self._code(reply, "competition",
                                     lambda: fact_sheet(ctx, r, reply.tool_outputs, distances_only=True))
            reply.text = reply.facts if r.intent == "hole_info" else f"{NOTICE}\n\n{reply.facts}"
            return
        # 3. code: the lie (the clubs that get out, at their carries from it), the tools this intent needs,
        # then the fact sheet. Every tool runs on the lie's bag, so the numbers already allow for it.
        if bag := lie_bag(ctx.player, r.lie, r.blocked):
            reply.lie, ctx = bag, dataclasses.replace(ctx, player=bag.player)
            self._code(reply, "lie", lambda: bag.clubs, lie=r.lie, blocked=r.blocked, ruled_out=bag.ruled_out)
        reply.tool_outputs = self._code(reply, "tools", lambda: gather(ctx, r, lie=bag))
        reply.facts = self._code(reply, "fact sheet", lambda: fact_sheet(ctx, r, reply.tool_outputs, lie=bag))
        reply.stages[-1].detail["chars"] = len(reply.facts)
        allowed = allowed_numbers([reply.facts, text, *(o[2] for o in reply.tool_outputs)])
        base_facts = reply.facts

        # 3b. consult: the deciding agent may check another club or a safer target first
        if r.intent in DECIDES:
            decider = (prompts.STRATEGIST if self.split or self.approve_plan else prompts.ADVISOR)
            base_facts = self._consult(reply, ctx, r, text, decider.format(player=player, facts=reply.facts))
            allowed = allowed_numbers([reply.facts, text, *(o[2] for o in reply.tool_outputs)])

        # 4. strategist (split, or when the golfer approves plans) or advisor (merged)
        if r.intent in DECIDES and (self.split or self.approve_plan):
            self._decide(reply, text, allowed)
            if self.approve_plan:  # human checkpoint: the writer waits for the golfer
                found = _aim_output(reply)
                self.pending = _Pending(reply, text, allowed, time.perf_counter(), base_facts,
                                        aim=found[1] if found else None, ctx=ctx)
                reply.awaiting_approval = True
                self._show_plan(reply, plan_text(reply.decision))
                return
            self._write_card(reply, "writer", self.writer_model, self._writer_system(reply), text, allowed)
            return
        elif r.intent in DECIDES:
            system = prompts.ADVISOR.format(player=player, facts=reply.facts)
            self._write_card(reply, "advisor", self.strategist_model, system, text, allowed, decide=True)
            return
        else:
            rules = prompts.COMPETITION_RULES if self.competition else ""
            system, stage = prompts.INFO.format(player=player, facts=reply.facts, rules=rules), "answer"
            model = self.strategist_model
        self._write(reply, stage, model, system, text, allowed)

    def _rules(self, reply: PipelineReply, text: str, r: Resolved, ball: dict[str, float] | None) -> None:
        """Hand a Rules question to the Rules official with the hole and the ball (marked now, or on
        the last question on this hole). The round state stays as it was: no shot was played."""
        if self.rules is None:
            reply.text = prompts.RULES_OFF.format(why="the caddie was started without one (--rules-model none).")
            return
        status = self.rules.status()
        if not status["ready"]:
            reply.text = prompts.RULES_OFF.format(why=status["error"])
            return
        hole = r.hole or self.state.hole
        if ball is None and hole == self.state.hole and self.state.lat is not None:
            ball = {"lat": self.state.lat, "lon": self.state.lon}
        from ...llm.base import LLMError as RulesLLMError

        t0 = time.perf_counter()
        with span("rules official", inputs={"question": text, "hole": hole, "ball": ball}, tags=["llm-stage"]) as run:
            try:
                res = self.rules.ask(text, self.ctx, hole=hole, ball=ball, competition=self.competition)
            except RulesLLMError as err:
                raise LLMError(str(err)) from err
            if run is not None:
                run.end(outputs=_jsonable(res.answer))
        reply.stages.append(Stage("rules official", "llm", time.perf_counter() - t0,
                                  detail={"model": res.model, "hole": hole, "lie": (res.lie or {}).get("area"),
                                          "cited": [s["id"] for s in res.sources if s["cited"]]}))
        reply.rules = res
        reply.text = rules_text(res)

    def _consult(self, reply: PipelineReply, ctx: CaddieContext, r: Resolved, text: str, system: str) -> str:
        """3b. The deciding agent's tool loop: it may call try_club / safer_target, code runs
        them for the resolved hole and position, and the answers go to the facts as "Checked before deciding"
        lines, so the decision call that follows (and the writer) see them like any other fact. The decision
        itself stays a separate structured call: tools and a JSON grammar in one request is unreliable on Ollama.

        Returns the fact sheet without any safer target found here, for a later "safer" from the golfer (which
        searches again from the best target). A model or tool failure just ends the consult, and a model that
        can't call tools (claude-code) skips it."""
        model = self.strategist_model
        if not getattr(model, "supports_tools", True):
            reply.stages.append(Stage("consult", "code", 0.0, detail={"skipped": f"{model.name} can't call tools"}))
            return reply.facts
        msgs: list[dict[str, Any]] = [{"role": "user", "content": text}]
        checked: list[str] = []
        safer: list[str] = []
        base = _aim_output(reply)
        look = {"weight": 1.0, "than": base[1] if base else None, "args": base[0] if base else None}
        for _ in range(MAX_CONSULT_ROUNDS):
            try:
                with span("consult", inputs={"user": text}, tags=["llm-stage"]) as run:
                    res = model.chat(system + prompts.CONSULT, msgs, tools=CONSULT_TOOLS)
                    if run is not None:
                        run.end(outputs={"text": res.text, "calls": [c.name for c in res.tool_calls]})
            except LLMError as err:
                reply.stages.append(Stage("consult", "llm", 0.0, detail={"error": str(err)[:200]}))
                break
            reply.stages.append(Stage("consult", "llm", res.seconds, res.input_tokens, res.output_tokens,
                                      {"model": model.name, "calls": [f"{c.name}({json.dumps(c.args)})"
                                                                      for c in res.tool_calls]}))
            if not res.tool_calls:
                break
            msgs.append(res.assistant_message)
            results = []
            for call in res.tool_calls:
                out, err, lines, is_safer = self._code(
                    reply, f"consult: {call.name}",
                    lambda c=call: self._consult_tool(reply, ctx, r, c.name, c.args, look), args=call.args)
                (safer if is_safer else checked).extend(x for x in lines if x not in checked and x not in safer)
                results.append((call, out, err))
            msgs.extend(model.tool_results(results))
        if not checked and not safer:
            return reply.facts
        head = "\nChecked before deciding:\n"
        base_facts = reply.facts + (head + "\n".join(checked) if checked else "")
        reply.facts += head + "\n".join(checked + safer)
        return base_facts

    def _consult_tool(self, reply: PipelineReply, ctx: CaddieContext, r: Resolved, name: str,
                      args: dict[str, Any], look: dict[str, Any]) -> tuple[str, bool, list[str], bool]:
        """One consult tool call -> (text for the model, is_error, fact lines, lines are a safer target).
        The model sees the same short lines the fact sheet gets, not raw tool JSON."""
        if name == "try_club":
            asked = str(args.get("club") or "")
            club = _bag_club(self.ctx, asked)
            if club is None:
                return f"No {asked} in the bag. Clubs: {', '.join(self.clubs)}.", True, [], False
            if reply.lie is not None and club not in reply.lie.clubs:
                line = f"The {club} won't get the ball out from here."
                return line, False, [line], False
            targs = {"hole": r.hole, **r.tool_args, "club": club}
            text, err = run_tool(ctx, "shot", targs)
            reply.tool_outputs.append(("shot", targs, text, err))
            d = json.loads(text)
            if err:
                return f"error: {d.get('error')}", True, [], False
            if d["club"]["out_of_range"]:  # _club_line words this as the longest club, wrong for an asked one
                lines = [f"With the {club}: {_carry(ctx, club)}, the pin is out of reach in one shot."]
            else:
                lines = [_club_line(ctx, d["club"], f"With the {club}")]
            new = [x for x in _hazards(d.get("hazards") or []) if x not in reply.facts]
            if new:
                lines += [f"Hazards within reach of the {club}:", *new]
            return "\n".join(lines), False, lines, False
        if name == "safer_target":
            if look["than"] is None:
                return "No target search for this shot, so nothing to compare.", True, [], False
            found = find_safer(ctx, look["args"], look["than"], look["weight"])
            if found is None:
                line = "No safer target: the best target is already the lowest-risk line."
                return line, False, [line], False
            look["weight"], look["than"] = found
            w, out = found
            reply.tool_outputs.append(("aim", {**look["args"], "miss_weight": w}, json.dumps(out), False))
            lines = facts_aim(ctx, out, safer=True)
            return "\n".join(lines), False, lines, True
        return f"unknown tool {name!r}", True, [], False

    def _decide(self, reply: PipelineReply, text: str, allowed: list[float],
                safer_than: Decision | None = None) -> Decision:
        """Strategist call, then code checks: a club from the bag, and no reason or risk with an invented number
        (the golfer reads these in the plan before anything is written)."""
        stage = "strategist"
        system = prompts.STRATEGIST.format(player=self.ctx.player.name, facts=reply.facts)
        if safer_than is not None:
            stage = "strategist (safer)"
            how = prompts.SAFER_FOUND if "\nSafer target:" in reply.facts else prompts.SAFER_NONE
            system += prompts.SAFER.format(plan=safer_than.model_dump_json(), how=how)
        d: Decision = self._structured(reply, stage, self.strategist_model, system, text, Decision)
        return self._checked(reply, d, allowed, safer_than)

    def _checked(self, reply: PipelineReply, d: Decision, allowed: list[float],
                 safer_than: Decision | None = None) -> Decision:
        """Code checks on a decision (the last stage's): a club from the bag that gets out of the lie, and no
        reason or risk with an invented number. Sets reply.decision."""
        detail = reply.stages[-1].detail
        clubs = self.clubs
        if fixed := self._check_decision(d, clubs, reply):
            detail["club_corrected"] = f"{d.club} -> {fixed}"
            d.club = fixed
        if reply.lie is not None and d.club not in reply.lie.clubs:  # a club that won't get out of this lie
            # play the aim search's target instead, which was made with the lie's bag
            found = _aim_output(reply)
            detail["lie_corrected"] = f"{d.club} -> {aim_club(found[1]) if found else reply.lie.clubs[0]}"
            lie = "from behind the trees" if reply.lie.blocked == "trees" else "out of this lie"
            d.reasons = [f"the {d.club} won't get the ball {lie}"]
            if found:
                d.club, d.target = aim_club(found[1]), aim_where(found[1])
                d.play = "lay_up" if found[1]["aim"]["mode"] != "approach" else "safe"
            else:
                d.club = reply.lie.clubs[0]
        kept = [x for x in d.reasons if not ungrounded(x, allowed, clubs)]
        if len(kept) < len(d.reasons):
            detail["reasons_dropped"] = len(d.reasons) - len(kept)
            d.reasons = kept
        if d.risk and ungrounded(d.risk, allowed, clubs):
            detail["risk_dropped"] = d.risk
            d.risk = None
        if safer_than is not None and _RISK[d.play] > _RISK[safer_than.play]:
            detail["not_safer"] = f"{safer_than.play} -> {d.play}"
        reply.decision = d
        return d

    def _writer_system(self, reply: PipelineReply, note: str = "") -> str:
        return prompts.WRITER.format(player=self.ctx.player.name, facts=reply.facts,
                                     decision=reply.decision.model_dump_json(indent=1), note=note)

    def _show_plan(self, reply: PipelineReply, text: str) -> None:
        reply.text, reply.card = text, shot_card(reply.decision, plan=True)

    def _write_card(self, reply: PipelineReply, stage: str, model: ChatModel, system: str, text: str,
                    allowed: list[float], decide: bool = False) -> None:
        """5. The talking agent fills in the card (summary, things to keep in mind; with `decide`, the decision
        too), then code: every number must come from the facts. One rewrite; then anything still ungrounded
        is dropped, and a summary built in code stands in. Without `decide`, a failed call falls back to the
        decision's own card (with `decide`, the aim search's target)."""
        clubs = self.clubs
        out_type = Advice if decide else ShotNotes

        def call(user: str, name: str) -> Any:
            o = self._structured(reply, name, model, system, user, out_type)
            if decide:
                self._checked(reply, Decision(**o.model_dump(include=set(Decision.model_fields))), allowed)
            return o

        try:
            o = call(text, stage)
            bad = [n for x in [o.summary, *o.keep_in_mind] for n in ungrounded(x, allowed, clubs)]
            reply.ungrounded_first_try = bad
            if bad:
                o = call(f"{text}\n\n" + prompts.RETRY.format(numbers=", ".join(f"{b:g}" for b in bad)),
                         stage + " (rewrite)")
        except (LLMError, ValidationError) as err:
            found = _aim_output(reply)
            if decide and found:  # the aim search's target, said by code
                reply.decision = Decision(club=aim_club(found[1]), target=aim_where(found[1]), play="info",
                                          reasons=[], risk=None)
            elif reply.decision is None:
                raise
            reply.error, o = f"{type(err).__name__}: {str(err)[:300]}", None
        d = reply.decision
        notes = ShotNotes(summary="", keep_in_mind=[])
        if o is not None:
            keep = [x for x in o.keep_in_mind if x.strip() and not ungrounded(x, allowed, clubs)][:3]
            notes = ShotNotes(summary=o.summary if not ungrounded(o.summary, allowed, clubs) else "", keep_in_mind=keep)
        if not notes.summary.strip():
            notes.summary = f"{d.club}, {d.target.strip().rstrip('.')}."
            reply.fallback_used = True
        reply.card = shot_card(d, notes)
        reply.text = card_text(reply.card)

    def _write(self, reply: PipelineReply, stage: str, model: ChatModel, system: str, text: str,
               allowed: list[float]) -> None:
        """5. The talking agent, then code: every number must come from the facts; one rewrite, then a
        code-built reply."""
        clubs = self.clubs
        first = self._llm(reply, stage, model, system, text)
        out = first.text
        bad = ungrounded(out, allowed, clubs)
        reply.ungrounded_first_try = bad
        if not out.strip():  # e.g. a thinking model spent its whole output budget reasoning
            reply.text, reply.fallback_used = self._template(reply), True
            return
        if bad:
            hist = [{"role": "user", "content": text}, first.assistant_message]
            again = self._llm(reply, stage + " (rewrite)", model, system,
                              prompts.RETRY.format(numbers=", ".join(f"{b:g}" for b in bad)), history=hist)
            out = again.text
            if ungrounded(out, allowed, clubs):
                out = self._template(reply)
                reply.fallback_used = True
        reply.text = out

    # ---- the human checkpoint -------------------------------------------------------

    def _plan_answer(self, text: str) -> tuple[str, str | None] | None:
        """A short typed reply to a waiting plan ("yes", "safer", "6 iron"), or None for a new question."""
        core = re.sub(r"\s*\([^)]*\)\s*$", "", text).strip()  # the UI may append "(I'm on hole 3.)"
        words = len(core.split())
        if words > 15 or re.search(r"\b\d{2,3}\b", core):  # a new position ("from 150") is a new question
            return None
        if _APPROVE.fullmatch(core):
            return "approve", None
        if _CANCEL.fullmatch(core):
            return "cancel", None
        hits = club_mentions(core, self.clubs)
        if len(hits) == 1 and words <= 8:  # "lay up with the 9 iron": the golfer named the club
            return "club", hits[0]
        if (step := _CLUB_STEP.search(core)) and self.pending is not None:
            down = "down" in step.group(0).lower() or "less" in step.group(0).lower()
            if (name := self._club_step(self.pending.reply.decision.club, down)) is not None:
                return "club", name
        if _SAFER.search(core):
            return "safer", None
        return None

    def _club_step(self, club: str, down: bool) -> str | None:
        """The next club shorter (`down`) or longer than `club` in the bag, if there is one."""
        names = self.clubs  # longest first
        if club not in names:
            return None
        i = names.index(club) + (1 if down else -1)
        return names[i] if 0 <= i < len(names) else None

    def resume(self, action: str, club: str | None = None) -> PipelineReply:
        """The golfer's answer to the waiting plan: approve, club (use `club` instead), safer (ask the
        strategist again; the new plan waits too) or cancel."""
        if action not in {"approve", "club", "safer", "cancel"}:
            raise ValueError(f"unknown plan action {action!r}")
        p = self.pending
        if p is None:
            return PipelineReply(text="There's no plan waiting. Ask me about a shot.", competition=self.competition)
        reply, d = p.reply, p.reply.decision
        reply.stages.append(Stage("approval", "human", time.perf_counter() - p.since,
                                  detail={"action": action, **({"club": club} if club else {})}))
        reply.error = None
        if action == "cancel":
            self.pending, reply.awaiting_approval = None, False
            reply.text = "OK, scrap that plan. Ask again when you're ready."
            return reply
        if action == "safer":
            return self._safer(reply, p, d)
        note = ""
        if action == "club":
            name = _bag_club(self.ctx, club or "")
            if name is None:
                self._show_plan(reply, f"I don't see a {club} in your bag ({', '.join(self.clubs)}). " + plan_text(d))
                return reply
            if name != d.club:
                d.club, d.reasons = name, []  # the strategist's reasons argued for its own club
                note = prompts.GOLFER_CLUB.format(club=name)
        self.pending, reply.awaiting_approval = None, False
        # a failed writer falls back to the approved plan's own card (in _write_card)
        self._write_card(reply, "writer", self.writer_model, self._writer_system(reply, note), p.text, p.allowed)
        return reply

    def _safer_aim(self, reply: PipelineReply, p: _Pending) -> tuple[float, dict[str, Any]] | None:
        """3. code: the aim search again, weighing misses more each step, until it finds a target with
        clearly less trouble than the one on the table. None when no step does (it's already the safe one)."""
        found = _aim_output(reply)
        if found is None or p.aim is None:
            return None
        return find_safer(p.ctx or self.ctx, found[0], p.aim, p.weight)

    def _safer(self, reply: PipelineReply, p: _Pending, d: Decision) -> PipelineReply:
        """The golfer wants less risk than plan `d`: code finds a safer target and adds it to the facts, the
        strategist picks the new plan from it, and code holds it to a real change (another club or line)."""
        found = None
        try:
            found = self._code(reply, "safer target", lambda: self._safer_aim(reply, p), weight_from=p.weight)
            if found:
                p.weight, p.aim = found
                reply.facts = p.base_facts + "\n" + "\n".join(facts_aim(p.ctx or self.ctx, p.aim, safer=True))
                p.allowed = allowed_numbers([reply.facts, p.text, *(o[2] for o in reply.tool_outputs)])
                reply.stages[-1].detail.update(club=aim_club(p.aim), target=aim_where(p.aim))
            new = self._decide(reply, p.text, p.allowed, safer_than=d)
        except (LLMError, ValidationError) as err:
            reply.error = f"{type(err).__name__}: {str(err)[:300]}"
            if not found:
                reply.decision = d
                self._show_plan(reply, "I couldn't find a safer play. " + plan_text(d))
                return reply
            new = None
        p.since = time.perf_counter()
        if found and (new is None or (new.club == d.club and (aim_club(p.aim) != d.club
                                                              or new.target.strip().lower() == d.target.strip().lower()))):
            # The strategist handed back the plan the golfer turned down: play the safer target as code found it.
            if new is not None:
                reply.stages[-1].detail["safer_enforced"] = f"{new.club} -> {aim_club(p.aim)}"
            new = reply.decision = self._safer_decision(reply, p, d)
        if not found and new.club == d.club and new.play == d.play:
            self._show_plan(reply, "That's already the lowest-risk line I can find, so I'd still play it this way. "
                            + plan_text(new))
        else:
            self._show_plan(reply, plan_text(new))
        return reply

    def _safer_decision(self, reply: PipelineReply, p: _Pending, d: Decision) -> Decision:
        """The safer target as a plan, built in code (every number is on the fact sheet)."""
        found = _aim_output(reply)
        before, after = chances(found[1]) if found else {}, chances(p.aim)
        reasons = [f"{k.replace('_', ' ')} drops from {before[k]}% to "
                   + (f"{after[k]}%" if k in after else "almost nothing")
                   for k in _TROUBLE if before.get(k, 0) > after.get(k, 0)][:2]
        return Decision(club=aim_club(p.aim), target=aim_where(p.aim), play="safe",
                        reasons=reasons or ["further from the trouble"], risk=d.risk)

    def _check_decision(self, d: Decision, clubs: list[str], reply: PipelineReply) -> str | None:
        """Return a corrected club name if the strategist named one that isn't in the bag."""
        if d.club in clubs:
            return None
        hits = club_mentions(d.club, clubs)
        if hits:
            return hits[0]
        for name, _, text, err in reply.tool_outputs:  # fall back to the aim tool's club
            if name == "aim" and not err:
                return json.loads(text)["aim"]["club"]
        return None

    def _template(self, reply: PipelineReply) -> str:
        """Last resort: the fact sheet's own lines, which are grounded by construction."""
        lines = reply.facts.splitlines()
        order = ("Best target", "Club for the target", "To the target", "Club for", "To the pin")
        best = sorted((x for x in lines if x.startswith(order)),
                      key=lambda x: next(i for i, p in enumerate(order) if x.startswith(p)))
        return " ".join(best[:3] or lines[:3])


def summary(reply: PipelineReply) -> dict[str, Any]:
    """Compact trace for printing (--explain) or the UI."""
    return {
        "query": reply.query.model_dump() if reply.query else None,
        "resolved": None if reply.resolved is None else {
            "intent": reply.resolved.intent, "hole": reply.resolved.hole, **reply.resolved.tool_args,
            "club": reply.resolved.club, "clarify": reply.resolved.clarify},
        "decision": reply.decision.model_dump() if reply.decision else None,
        "tools": [n for n, *_ in reply.tool_outputs],
        "stages": [{"stage": s.name, "kind": s.kind, "s": round(s.seconds, 2), "in": s.input_tokens,
                    "out": s.output_tokens} for s in reply.stages],
        "ungrounded_first_try": reply.ungrounded_first_try,
        "fallback_used": reply.fallback_used,
        "awaiting_approval": reply.awaiting_approval,
        "competition": reply.competition,
        "error": reply.error,
    }


def dumps(reply: PipelineReply) -> str:
    return json.dumps(summary(reply), indent=1, default=str)
