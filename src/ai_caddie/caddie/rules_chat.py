"""The Rules of Golf assistant (ai_caddie.rules, a RAG over the Rule book) inside the caddie.

The player asks a Rules question mid-round; this adds what the caddie already knows
about the shot (hole, distance, and what the ball appears to lie in on the course map) so
the answer is about *their* situation, not the Rules in general:

    RulesChat.ask("ball's in the water, what now?", hole="4", ball={"lat": .., "lon": ..})

Any caddie model runs it (`caddie/llm.py`: Ollama, the Anthropic API or Claude Code on a
subscription) through `ChatModelClient`, or the rules assistant's own configured model
(config/models.yaml `rules_answer`).

Rules information is public, not advice (Definition of "Advice", Rule 10.2a), so this stays
on in competition mode; it only ever sees the lie and the distance, never plays-like or clubs.
"""
from __future__ import annotations

import os
import threading
from dataclasses import dataclass
from typing import Any

from pydantic import BaseModel, ValidationError
from shapely.geometry import Point

from .agent.tools import CaddieContext
from .course.models import Course, Feature, FeatureKind, Hole
from .course.queries import locate
from .llm import ChatModel, LLMError, parse_json

# ---- the caddie's models as a rules-assistant LLM client -----------------------------


class ChatModelClient:
    """Adapts a caddie `ChatModel` to the rules assistant's `LLMClient` protocol."""

    def __init__(self, model: ChatModel) -> None:
        self.model_obj = model
        self.provider, _, self.model = model.name.partition(":")

    def chat(self, messages, *, system=None, response_model=None, max_tokens=4096, task=""):
        from ..llm.base import LLMError as RulesLLMError
        from ..llm.base import LLMResponse
        from .pipeline.runner import strict_schema

        msgs = [{"role": m.role, "content": m.content} for m in messages]
        schema = strict_schema(response_model) if response_model else None
        try:
            r = self.model_obj.chat(system or "", msgs, schema=schema)
            parsed = response_model.model_validate(parse_json(r)) if response_model else None
        except (LLMError, ValidationError) as err:
            raise RulesLLMError(f"{self.model_obj.name}: {err}") from err
        return LLMResponse(text=r.text, parsed=parsed, provider=self.provider, model=self.model_obj.name,
                           input_tokens=r.input_tokens, output_tokens=r.output_tokens,
                           latency_ms=r.seconds * 1000)


# ---- where the ball lies, in the Rules' terms ---------------------------------------


class Lie(BaseModel):
    area: str  # the Rules' area of the course, or "unknown"
    detail: str  # what the map shows, in plain words
    search: str  # Rules terms added to the retrieval query


# Most specific first: a bunker inside a fairway polygon is a bunker.
_LIES: list[tuple[FeatureKind, Lie]] = [
    (FeatureKind.WATER, Lie(area="penalty area", detail="in water mapped on the course (a penalty area, "
                            "red or yellow: the map can't tell)", search="ball in penalty area relief options")),
    (FeatureKind.OUT_OF_BOUNDS, Lie(area="out of bounds", detail="beyond a mapped out-of-bounds line",
                                    search="ball out of bounds stroke-and-distance")),
    (FeatureKind.BUNKER, Lie(area="bunker", detail="in a bunker", search="ball in bunker")),
    (FeatureKind.GREEN, Lie(area="putting green", detail="on the green", search="ball on putting green")),
    (FeatureKind.TEE, Lie(area="general area", detail="on a tee box (the teeing area only for the first "
                          "stroke on the hole being played)", search="teeing area")),
    (FeatureKind.CART_PATH, Lie(area="general area", detail="on or by a cart path",
                                search="immovable obstruction cart path free relief")),
    (FeatureKind.TREES, Lie(area="general area", detail="in the trees", search="general area")),
    (FeatureKind.FAIRWAY, Lie(area="general area", detail="in the fairway", search="general area")),
]


def _features(course: Course) -> list[Feature]:
    seen: dict[str, Feature] = {}
    for h in course.holes.values():
        for f in [*h.hazards, *h.fairways, *h.tees, *([h.green] if h.green else [])]:
            seen.setdefault(f.osm_id, f)
    for f in course.unassigned:
        seen.setdefault(f.osm_id, f)
    return list(seen.values())


def lie_at(course: Course, hole: Hole, pos: Point) -> Lie:
    """The Rules' area the ball is in, from the mapped features under it."""
    under = [f for f in _features(course) if f.geom.covers(pos)]
    for kind, lie in _LIES:
        hits = [f for f in under if f.kind == kind]
        if not hits:
            continue
        if kind == FeatureKind.GREEN and hole.green is not None and all(f.osm_id != hole.green.osm_id for f in hits):
            return Lie(area="wrong green", detail="on the green of another hole (a wrong green)",
                       search="wrong green relief")
        return lie
    return Lie(area="general area", detail="off the mapped fairways and hazards (probably rough)",
               search="general area")


def situation(ctx: CaddieContext, hole: str | None, ball: dict[str, float] | None,
              competition: bool = False) -> tuple[str | None, Lie | None]:
    """A few plain facts for the rules assistant: hole, distance and lie. (None, None) if no hole."""
    h = ctx.course.holes.get(str(hole)) if hole else None
    if h is None:
        return None, None
    lines = [f"Hole {h.ref}" + (f", par {h.par}" if h.par else "") + f", {ctx.course.name}."]
    if competition:
        lines.append("This is a competition round.")
    lie = None
    if ball and ball.get("lat") is not None and ball.get("lon") is not None:
        pos = Point(*ctx.course.projector.to_local(float(ball["lat"]), float(ball["lon"])))
        where = locate(h, pos)
        lie = lie_at(ctx.course, h, pos)
        side = "on the line" if where.side == "on_line" else f"{abs(where.offset_yards):.0f} yd {where.side} of the line"
        lines.append(f"The player marked their ball on the map: {where.to_pin_yards:.0f} yd from the pin, {side}.")
        lines.append(f"On the course map the ball is {lie.detail}: area of the course, {lie.area}. "
                     "Map positions are approximate (a few yards).")
    else:
        lines.append("The ball's position isn't marked on the map.")
    return " ".join(lines), lie


# ---- the chat ------------------------------------------------------------------------


@dataclass
class RulesReply:
    answer: dict[str, Any]
    sources: list[dict[str, Any]]
    situation: str | None
    lie: dict[str, Any] | None
    model: str
    invalid_citations: list[str]

    def to_json(self) -> dict[str, Any]:
        return self.__dict__


class RulesChat:
    """A Rules official to ask mid-round. Keeps the last few exchanges for follow-ups."""

    MAX_HISTORY = 3
    SOURCE_TEXT_CHARS = 900

    def __init__(self, model: ChatModel | None = None, service=None) -> None:
        self._model = model
        self._service = service
        self.history: list[tuple[str, str]] = []
        self.lock = threading.Lock()
        self.name = f"Rules official ({model.name if model else 'config/models.yaml rules_answer'})"

    @property
    def service(self):
        if self._service is None:
            from ..rules.service import RulesService

            self._service = RulesService()
        return self._service

    def status(self) -> dict[str, Any]:
        """Whether the Rules corpus is ingested; the UI shows the fix when it isn't."""
        try:
            n = len(self.service.chunks)
        except FileNotFoundError:
            return {"name": self.name, "ready": False,
                    "error": "The Rules aren't ingested yet: run `uv run caddie rules ingest` (see README)."}
        return {"name": self.name, "ready": True, "edition": self.service.settings.rules.edition, "chunks": n}

    def reset(self) -> None:
        self.history = []

    def ask(self, question: str, ctx: CaddieContext | None = None, hole: str | None = None,
            ball: dict[str, float] | None = None, competition: bool = False) -> RulesReply:
        sit, lie = situation(ctx, hole, ball, competition) if ctx else (None, None)
        llm = ChatModelClient(self._model) if self._model else None
        with self.lock:
            res = self.service.ask(question, llm=llm, situation=sit, search_hint=lie.search if lie else None,
                                   history=self.history[-self.MAX_HISTORY:] or None)
            self.history.append((question, res.answer.answer))
        from ..rules import ids

        def is_cited(node_id: str) -> bool:  # citing 17.1d covers the 17.1d(2) source, as validation does
            return any(ids.is_descendant_or_self(node_id, c) for c in res.cited_ids)

        scores = {h.chunk.id: h.score for h in res.retrieval.hits}
        sources, seen = [], set()
        for c in res.retrieval.context:
            if c.node_id in seen:
                continue
            seen.add(c.node_id)
            cited = is_cited(c.node_id)
            sources.append({"id": c.node_id, "type": c.type, "title": c.title, "breadcrumb": c.breadcrumb,
                            "cited": cited, "score": scores.get(c.id),
                            "text": c.text[: self.SOURCE_TEXT_CHARS] if cited else None})
        return RulesReply(answer=res.answer.model_dump(), sources=sources, situation=sit,
                          lie=lie.model_dump() if lie else None, model=res.calls[-1].model,
                          invalid_citations=res.invalid_citations)


def make_rules_chat(spec: str, think: bool | None = None) -> RulesChat:
    """`spec`: "auto", "config" (config/models.yaml rules_answer), or a caddie model spec
    ("claude-code", "ollama:qwen2.5:14b", "anthropic:claude-sonnet-5-5")."""
    from .llm import make_model

    if spec == "auto":  # the API model from the config if there's a key, else the subscription, else local
        if os.environ.get("ANTHROPIC_API_KEY"):
            spec = "config"
        else:
            from .ui.server import find_claude

            spec = "claude-code" if find_claude() else "ollama:qwen2.5:14b"
    if spec == "config":
        return RulesChat()
    return RulesChat(make_model(spec, think=think))
