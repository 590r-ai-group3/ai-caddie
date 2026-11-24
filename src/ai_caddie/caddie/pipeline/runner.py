"""The sequential caddie: intake agent -> code (resolve, tools, fact sheet) -> strategist agent -> writer agent -> grounding check.

    split=True   three agents: intake, strategist (structured decision), writer
    split=False  two agents: intake, advisor (decides and writes in one call)

Each agent sees one short prompt and nothing else: no tool definitions, no raw
tool JSON, no chat history. What carries over between questions (hole, ball
position) lives in RoundState, in code. That keeps every prompt small, which is
the point on a local model with a short context window.
"""
from __future__ import annotations

import json
import time
from collections.abc import Callable
from typing import Any

from pydantic import BaseModel, ValidationError

from ..agent.tools import CaddieContext
from ..grounding import allowed_numbers, club_mentions, ungrounded
from ..llm import ChatModel, ChatResult, LLMError, parse_json
from . import prompts
from .facts import fact_sheet, gather, remember, resolve, sanity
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


class CaddiePipeline:
    def __init__(self, ctx: CaddieContext, intake: ChatModel, strategist: ChatModel | None = None,
                 writer: ChatModel | None = None, split: bool = True) -> None:
        self.ctx = ctx
        self.intake_model = intake
        self.strategist_model = strategist or intake
        self.writer_model = writer or self.strategist_model
        self.split = split
        self.state = RoundState()

    @property
    def name(self) -> str:
        return "pipeline-3" if self.split else "pipeline-2"

    def reset(self, ctx: CaddieContext | None = None) -> None:
        if ctx is not None:
            self.ctx = ctx
        self.state = RoundState()

    # ---- stages -----------------------------------------------------------------

    def _llm(self, reply: PipelineReply, stage: str, model: ChatModel, system: str, user: str,
             schema: dict[str, Any] | None = None, history: list[dict[str, Any]] | None = None) -> ChatResult:
        msgs = [*(history or []), {"role": "user", "content": user}]
        r = model.chat(system, msgs, schema=schema)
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
        result = fn()
        reply.stages.append(Stage(stage, "code", time.perf_counter() - t0, detail=detail))
        return result

    # ---- the run -----------------------------------------------------------------

    def ask(self, text: str, ball: dict[str, float] | None = None, hole: str | None = None) -> PipelineReply:
        """`ball` ({lat, lon}) and `hole`: what the UI map shows, if anything."""
        if hole and hole != self.state.hole:
            self.state = RoundState(hole=str(hole))  # the map moved to another hole: start it from the tee
        reply = PipelineReply(text="")
        try:
            self._run(reply, text, ball)
        except (LLMError, ValidationError) as err:
            reply.error = f"{type(err).__name__}: {str(err)[:300]}"
            reply.text = reply.text or "Sorry, I didn't catch that. Can you say it again with the hole and distance?"
        return reply

    def _run(self, reply: PipelineReply, text: str, ball: dict[str, float] | None) -> None:
        ctx = self.ctx
        player = ctx.player.name
        # 1. intake agent: message -> form
        q: ShotQuery = self._structured(
            reply, "intake", self.intake_model,
            prompts.INTAKE.format(state=self.state.describe() + (" The golfer has marked their ball on the map."
                                                                  if ball else "")),
            text, ShotQuery)
        q = sanity(q, text, self.state)
        reply.query = q
        # 2. code: fill in from the round state, apply relative moves, decide whether to ask
        r: Resolved = self._code(reply, "resolve", lambda: resolve(q, self.state, ctx, ball))
        reply.resolved = r
        if r.clarify:
            reply.text = r.clarify
            return
        if r.intent == "other":
            reply.text = prompts.OTHER
            return
        remember(self.state, r)
        # 3. code: run the tools this intent needs, then the fact sheet
        reply.tool_outputs = self._code(reply, "tools", lambda: gather(ctx, r))
        reply.facts = self._code(reply, "fact sheet", lambda: fact_sheet(ctx, r, reply.tool_outputs))
        reply.stages[-1].detail["chars"] = len(reply.facts)
        clubs = [c.name for c in ctx.player.clubs]
        allowed = allowed_numbers([reply.facts, text, *(o[2] for o in reply.tool_outputs)])

        # 4. strategist (split) or advisor (merged)
        if r.intent in DECIDES and self.split:
            d: Decision = self._structured(
                reply, "strategist", self.strategist_model,
                prompts.STRATEGIST.format(player=player, facts=reply.facts), text, Decision)
            fixed = self._check_decision(d, clubs, reply)
            if fixed:
                reply.stages[-1].detail["club_corrected"] = f"{d.club} -> {fixed}"
                d.club = fixed
            reply.decision = d
            system = prompts.WRITER.format(player=player, facts=reply.facts,
                                           decision=d.model_dump_json(indent=1))
            stage = "writer"
        elif r.intent in DECIDES:
            system, stage = prompts.ADVISOR.format(player=player, facts=reply.facts), "advisor"
        else:
            system, stage = prompts.INFO.format(player=player, facts=reply.facts), "answer"
        model = self.writer_model if stage == "writer" else self.strategist_model
        first = self._llm(reply, stage, model, system, text)
        out = first.text
        # 5. code: every number must come from the facts; one rewrite, then a code-built reply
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
        "error": reply.error,
    }


def dumps(reply: PipelineReply) -> str:
    return json.dumps(summary(reply), indent=1, default=str)
