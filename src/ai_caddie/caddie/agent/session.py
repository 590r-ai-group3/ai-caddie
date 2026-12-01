"""The caddie conversation: Claude reasons and explains, the tools do the math."""
from __future__ import annotations

import json
from typing import Any

from .tools import TOOLS, CaddieContext, run_tool

MODEL = "claude-opus-5-5"
MAX_TOOL_ROUNDS = 12
FALLBACK_BETA = "server-side-fallback-2026-07-01"

SYSTEM_TEMPLATE = """\
You are a golf caddie on the bag for {player} at {course}, playing the {tee_set} tees.

How you work:
- Every number you give (distances, plays-like yardage, elevation, wind, carries) comes from a \
tool result in this conversation. Don't do distance or physics arithmetic yourself, and don't \
estimate yardages from memory of the course. If you need a number, call a tool.
- You only know where the ball is if the golfer tells you: on the tee, a distance to the pin \
(optionally left/right of the hole line), or GPS coordinates. If you can't tell where the ball \
is, ask. Never make up a position.
- For target questions, use the aim tool. Its outcome chances and stroke comparison are approximate: \
use them to explain the choice, not as exact predictions. If it used the default spread, say the \
target assumes a typical amateur's misses.
- Your job on top of the numbers is judgement: which club and where to aim given the hazards, \
the miss that's safe, when to lay up. Think like a caddie who wants the player to make a \
confident swing.
- Be brief, as you would be on the course: the club and target first, then the one or two \
reasons that matter (e.g. "plays 156: uphill and into the wind"). Offer the full breakdown \
only if asked.
- Trust the mapped course features (trees, water, bunkers, greens, fairways) and the outcome chances \
computed from them; don't discount them as mapping mistakes. Only set one aside when the golfer says \
it's wrong.
- Tool results carry notes about uncertain data (placeholder club numbers, coarse elevation, \
missing dispersion, map warnings). When a note affects the advice, say so in a few words; \
don't hide it and don't dwell on it.
- Wind directions in tool results are true bearings. Headwind + means into the golfer; \
crosswind + means it pushes the ball right.
"""


def system_prompt(ctx: CaddieContext) -> str:
    return SYSTEM_TEMPLATE.format(
        player=ctx.player.name, course=ctx.course.name or "the course", tee_set=ctx.player.tee_set or "default",
    )


class CaddieError(RuntimeError):
    pass


class CaddieSession:
    """One round's conversation. `client` is an anthropic.Anthropic (or a test double)."""

    def __init__(self, client: Any, ctx: CaddieContext, model: str = MODEL, effort: str = "medium") -> None:
        self.client = client
        self.ctx = ctx
        self.model = model
        self.effort = effort
        self.system = system_prompt(ctx)
        self.tools = [{**t, "strict": True} for t in TOOLS]
        self.messages: list[dict[str, Any]] = []
        self.tool_log: list[tuple[str, dict[str, Any], bool]] = []  # (name, input, is_error), for debugging

    def _create(self) -> Any:
        return self.client.beta.messages.create(
            model=self.model,
            max_tokens=16000,
            system=self.system,
            tools=self.tools,
            messages=self.messages,
            thinking={"type": "adaptive"},
            output_config={"effort": self.effort},
            cache_control={"type": "ephemeral"},
            betas=[FALLBACK_BETA],
            fallbacks="default",
        )

    def ask(self, text: str) -> str:
        self.messages.append({"role": "user", "content": text})
        for _ in range(MAX_TOOL_ROUNDS):
            response = self._create()
            # Keep the full content (thinking and tool_use blocks) so the next request replays it unchanged.
            self.messages.append({"role": "assistant", "content": response.content})
            if response.stop_reason == "refusal":
                raise CaddieError("the model declined to answer that")
            if response.stop_reason == "pause_turn":
                continue
            calls = [b for b in response.content if b.type == "tool_use"]
            if response.stop_reason == "tool_use" and calls:
                results = []
                for call in calls:
                    args = call.input if isinstance(call.input, dict) else json.loads(call.input)
                    out, is_error = run_tool(self.ctx, call.name, args)
                    self.tool_log.append((call.name, args, is_error))
                    results.append({"type": "tool_result", "tool_use_id": call.id, "content": out, "is_error": is_error})
                self.messages.append({"role": "user", "content": results})  # all results in one message
                continue
            text_out = "".join(b.text for b in response.content if b.type == "text").strip()
            if response.stop_reason == "max_tokens":
                text_out += "\n[cut off: reply hit the length limit]"
            return text_out
        raise CaddieError(f"gave up after {MAX_TOOL_ROUNDS} rounds of tool calls")
