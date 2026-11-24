"""The single-agent caddie on any ChatModel: one model, all five tools, the whole conversation in context.

Same prompt and tools as CaddieSession (which talks to the Anthropic SDK
directly); this version runs on Ollama too, and records every model call and
tool call so it can be compared with the sequential pipeline.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from ..llm import ChatModel
from .session import system_prompt
from .tools import TOOLS, CaddieContext, run_tool

MAX_TOOL_ROUNDS = 8


@dataclass
class ToolRecord:
    name: str
    args: dict[str, Any]
    output: str
    is_error: bool


@dataclass
class CallRecord:
    stage: str
    input_tokens: int
    output_tokens: int
    seconds: float


@dataclass
class AgentReply:
    text: str
    tools: list[ToolRecord] = field(default_factory=list)
    calls: list[CallRecord] = field(default_factory=list)
    error: str | None = None


class ToolAgent:
    """One conversation. `ask` returns the reply plus what it cost (model calls, tool calls)."""

    def __init__(self, model: ChatModel, ctx: CaddieContext, max_rounds: int = MAX_TOOL_ROUNDS) -> None:
        self.model = model
        self.ctx = ctx
        self.max_rounds = max_rounds
        self.system = system_prompt(ctx)
        self.messages: list[dict[str, Any]] = []

    def reset(self) -> None:
        self.messages = []

    def ask(self, text: str) -> AgentReply:
        reply = AgentReply(text="")
        self.messages.append({"role": "user", "content": text})
        for _ in range(self.max_rounds):
            r = self.model.chat(self.system, self.messages, tools=TOOLS)
            reply.calls.append(CallRecord("agent", r.input_tokens, r.output_tokens, r.seconds))
            self.messages.append(r.assistant_message)
            if r.stop == "refusal":
                reply.error = "the model declined to answer"
                return reply
            if r.stop == "pause":
                continue
            if r.tool_calls:
                results = []
                for call in r.tool_calls:
                    out, is_error = run_tool(self.ctx, call.name, call.args)
                    reply.tools.append(ToolRecord(call.name, call.args, out, is_error))
                    results.append((call, out, is_error))
                self.messages.extend(self.model.tool_results(results))
                continue
            reply.text = r.text
            if r.stop == "max_tokens":
                reply.text += "\n[cut off: reply hit the length limit]"
            return reply
        reply.error = f"gave up after {self.max_rounds} rounds of tool calls"
        return reply
