"""Typed hand-offs between the pipeline's stages."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Literal

from pydantic import BaseModel, Field

from ..lie import Blocked, Lie

Intent = Literal["shot_advice", "tee_plan", "club_check", "hole_info", "bag", "conditions", "rules", "other"]
PositionKind = Literal["tee", "yards_out", "same", "map", "unknown"]


class ShotQuery(BaseModel):
    """What the intake agent reads out of the golfer's message. No arithmetic: a relative move
    ("10 yards further back") comes back as yards_delta and code applies it."""

    intent: Intent = Field(description=(
        "shot_advice: what to hit / where to aim from a position. tee_plan: how to play a hole from the tee. "
        "club_check: the golfer asks about one specific club. hole_info: layout/yardage facts only. "
        "bag: their clubs and distances. conditions: weather. rules: a Rules of Golf question (relief, drops, "
        "penalties, what is allowed). other: anything else (chit-chat)."))
    hole: str | None = Field(description="Hole number if the golfer names one, else null.")
    position: PositionKind = Field(description=(
        "tee: on the tee. yards_out: a distance to the pin is given. same: the same spot as the last "
        "question (incl. a relative move). map: they point at the ball on the map / 'here'. unknown: not said."))
    yards_out: float | None = Field(description="Distance to the pin the golfer stated, in yards.")
    offset_yards: float | None = Field(description="Yards right (+) or left (-) of the hole line, if stated.")
    yards_delta: float | None = Field(description=(
        "Change from the last position, in yards: + farther from the pin, - closer. Only for 'same'."))
    club: str | None = Field(description="Club the golfer names, as they wrote it, else null.")
    lie: Lie = Field(default="unknown", description=(
        "Where the ball sits, if the golfer says: fairway, light_rough ('in the rough', 'right rough'), "
        "deep_rough ('deep/thick rough', 'buried', 'sitting down'), fairway_bunker, else unknown."))
    blocked: Blocked = Field(default="none", description=(
        "trees: a tree or branches are in the way of the shot ('behind a tree', 'blocked', 'in the trees'). "
        "clear: they say they have a gap or a clear shot after all. Else none."))


class Decision(BaseModel):
    """The strategist agent's call: which club, where, and why. No new numbers allowed."""

    club: str = Field(description="One club from the bag, exactly as named in the facts.")
    target: str = Field(description="Where to aim, in words (e.g. 'just left of the pin', 'centre of the fairway').")
    play: Literal["attack", "safe", "lay_up", "info"]
    reasons: list[str] = Field(description="One to three short reasons, using only numbers from the facts.")
    risk: str | None = Field(description="The main thing to avoid, or null.")


class ShotNotes(BaseModel):
    """The writer's part of the caddie's card: the decision is already made, this is how to say and play it."""

    summary: str = Field(description="One short sentence a caddie would say: the club and the target.")
    keep_in_mind: list[str] = Field(description=(
        "Two or three short swing thoughts or things to keep in mind for this shot, each under 12 words "
        "(tempo, ball position, the lie, where the safe miss is, what the wind will do)."))


class Advice(Decision):
    """The advisor's call when one agent decides and writes (merged pipeline)."""

    summary: str = Field(description="One short sentence a caddie would say: the club and the target.")
    keep_in_mind: list[str] = Field(description=(
        "Two or three short swing thoughts or things to keep in mind for this shot, each under 12 words "
        "(tempo, ball position, the lie, where the safe miss is, what the wind will do)."))


@dataclass
class RoundState:
    """What the pipeline remembers between questions, in code rather than in the chat history."""

    hole: str | None = None
    yards_out: float | None = None
    offset_yards: float | None = None
    lat: float | None = None
    lon: float | None = None
    lie: Lie = "unknown"  # what the golfer said about the ball at that position
    blocked: Blocked = "none"

    def describe(self) -> str:
        if self.hole is None:
            return "No hole or position yet."
        if self.lat is not None:
            pos = "a spot marked on the map"
        elif self.yards_out is not None:
            side = "" if not self.offset_yards else f", {abs(self.offset_yards):g} yd {'right' if self.offset_yards > 0 else 'left'}"
            pos = f"{self.yards_out:g} yd from the pin{side}"
        else:
            pos = "the tee"
        lie = "" if self.lie == "unknown" else f" Lie: {self.lie.replace('_', ' ')}."
        lie += " Trees in the way." if self.blocked == "trees" else ""
        return f"Current hole: {self.hole}. Last position: {pos}.{lie}"


@dataclass
class Resolved:
    """A ShotQuery after code has filled it in from the round state and checked it."""

    intent: Intent
    hole: str | None
    tool_args: dict[str, Any]  # yards_out / offset_yards / lat / lon for shot and aim
    club: str | None = None
    clarify: str | None = None  # set when the pipeline must ask instead of answer
    lie: Lie = "unknown"  # the ball's lie and what's in the way (said now, or kept from the same spot)
    blocked: Blocked = "none"


@dataclass
class Stage:
    name: str
    kind: Literal["llm", "code", "human"]
    seconds: float
    input_tokens: int = 0
    output_tokens: int = 0
    detail: dict[str, Any] = field(default_factory=dict)


@dataclass
class PipelineReply:
    text: str
    query: ShotQuery | None = None
    resolved: Resolved | None = None
    decision: Decision | None = None
    facts: str = ""
    tool_outputs: list[tuple[str, dict[str, Any], str, bool]] = field(default_factory=list)  # (tool, args, json, err)
    stages: list[Stage] = field(default_factory=list)
    ungrounded_first_try: list[float] = field(default_factory=list)
    fallback_used: bool = False
    error: str | None = None
    awaiting_approval: bool = False  # the strategist's plan is waiting for the golfer (approve_plan on)
    competition: bool = False  # answered under competition mode (distances only)
    rules: Any = None  # rules_chat.RulesReply when the Rules official answered (intent rules)
    lie: Any = None  # lie.LieBag: the bag for this shot when the lie or trees cut it down
    card: dict[str, Any] | None = None  # the shot at a glance: club, aim, play, keep in mind, why, avoid
