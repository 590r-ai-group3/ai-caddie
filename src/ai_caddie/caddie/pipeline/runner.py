"""The sequential caddie: intake agent -> code (resolve, tools, fact sheet) -> strategist agent -> writer agent -> grounding check.

    split=True         three agents: intake, strategist (structured decision), writer
    split=False        two agents: intake, advisor (decides and writes in one call)
    approve_plan=True  the golfer approves (or changes) the strategist's plan before the writer runs
    competition=True   Rule 4.3: distances, forecast and bag only, no advice
    rules=RulesChat    Rules questions (intent rules) go to the Rules official, a RAG over the Rule book

Each agent sees one short prompt and nothing else: no tool definitions, no raw
tool JSON, no chat history. What carries over between questions (hole, ball
position) lives in RoundState, in code. That keeps every prompt small, which is
the point on a local model with a short context window.
"""
from __future__ import annotations

import json
import re
import time
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from pydantic import BaseModel, ValidationError

from ..agent.tools import CaddieContext
from ..competition import DISTANCE_ONLY, NOTICE
from ..grounding import allowed_numbers, club_mentions, ungrounded
from ..llm import ChatModel, ChatResult, LLMError, parse_json
from ..tracing import _jsonable, span
from . import prompts
from .facts import _bag_club, fact_sheet, gather, remember, resolve, sanity
from .models import Decision, PipelineReply, Resolved, RoundState, ShotQuery, Stage

DECIDES = {"shot_advice", "tee_plan", "club_check"}  # intents that get a strategist decision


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
_SAFER = re.compile(r"\b(safer|play (it )?safe|more conservative|less risk|lay ?up)\b", re.IGNORECASE)
_RISK = {"attack": 2, "safe": 1, "info": 1, "lay_up": 0}


@dataclass
class _Pending:
    """A plan waiting for the golfer, and what the writer needs once they answer."""

    reply: PipelineReply
    text: str  # the golfer's question
    allowed: list[float]
    since: float  # perf_counter when the plan went out


def plan_text(d: Decision) -> str:
    """The plan as the golfer sees it before approving (built in code, from the checked decision)."""
    play = {"attack": "attack", "safe": "play safe", "lay_up": "lay up", "info": ""}[d.play]
    lines = [f"Plan: **{d.club}**, {d.target.rstrip('.')}" + (f" ({play})" if play else "") + "."]
    lines += [f"- {r.rstrip('.')}." for r in d.reasons]
    if d.risk:
        lines.append(f"Avoid: {d.risk.rstrip('.')}.")
    lines.append("Approve it, pick another club, or ask for a safer play.")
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
    (still on in competition mode: the Rules are public information, not advice)."""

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
        # 3. code: run the tools this intent needs, then the fact sheet
        reply.tool_outputs = self._code(reply, "tools", lambda: gather(ctx, r))
        reply.facts = self._code(reply, "fact sheet", lambda: fact_sheet(ctx, r, reply.tool_outputs))
        reply.stages[-1].detail["chars"] = len(reply.facts)
        allowed = allowed_numbers([reply.facts, text, *(o[2] for o in reply.tool_outputs)])

        # 4. strategist (split, or when the golfer approves plans) or advisor (merged)
        if r.intent in DECIDES and (self.split or self.approve_plan):
            self._decide(reply, text, allowed)
            if self.approve_plan:  # human checkpoint: the writer waits for the golfer
                self.pending = _Pending(reply, text, allowed, time.perf_counter())
                reply.awaiting_approval = True
                reply.text = plan_text(reply.decision)
                return
            system, stage, model = self._writer_system(reply), "writer", self.writer_model
        elif r.intent in DECIDES:
            system, stage = prompts.ADVISOR.format(player=player, facts=reply.facts), "advisor"
            model = self.strategist_model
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

    def _decide(self, reply: PipelineReply, text: str, allowed: list[float],
                safer_than: Decision | None = None) -> Decision:
        """Strategist call, then code checks: a club from the bag, and no reason or risk with an invented number
        (the golfer reads these in the plan before anything is written)."""
        user, stage = text, "strategist"
        if safer_than is not None:
            user += ("\n\nThe golfer wants a safer play than this one: " + safer_than.model_dump_json()
                     + ". Keep the ball further from the main risk, even if it costs distance.")
            stage = "strategist (safer)"
        d: Decision = self._structured(reply, stage, self.strategist_model,
                                       prompts.STRATEGIST.format(player=self.ctx.player.name, facts=reply.facts),
                                       user, Decision)
        detail = reply.stages[-1].detail
        clubs = self.clubs
        if fixed := self._check_decision(d, clubs, reply):
            detail["club_corrected"] = f"{d.club} -> {fixed}"
            d.club = fixed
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
        if len(core.split()) > 6:
            return None
        if _APPROVE.fullmatch(core):
            return "approve", None
        if _CANCEL.fullmatch(core):
            return "cancel", None
        if _SAFER.search(core):
            return "safer", None
        hits = club_mentions(core, self.clubs)
        return ("club", hits[0]) if len(hits) == 1 else None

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
            try:
                new = self._decide(reply, p.text, p.allowed, safer_than=d)
            except (LLMError, ValidationError) as err:
                reply.error = f"{type(err).__name__}: {str(err)[:300]}"
                reply.decision = d
                reply.text = "I couldn't find a safer play. " + plan_text(d)
                return reply
            p.since = time.perf_counter()
            same = new.club == d.club and new.play == d.play
            reply.text = ("I'd still play it this way. " if same else "") + plan_text(new)
            return reply
        note = ""
        if action == "club":
            name = _bag_club(self.ctx, club or "")
            if name is None:
                reply.text = f"I don't see a {club} in your bag ({', '.join(self.clubs)}). " + plan_text(d)
                return reply
            if name != d.club:
                d.club, d.reasons = name, []  # the strategist's reasons argued for its own club
                note = prompts.GOLFER_CLUB.format(club=name)
        self.pending, reply.awaiting_approval = None, False
        try:
            self._write(reply, "writer", self.writer_model, self._writer_system(reply, note), p.text, p.allowed)
        except LLMError as err:
            reply.error = f"{type(err).__name__}: {str(err)[:300]}"
            reply.text, reply.fallback_used = plan_text(d).rsplit("\n", 1)[0], True  # the plan itself, approved
        return reply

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
