"""One chat interface over Ollama (local) and the Anthropic API, so every caddie design can run on either.

Each backend keeps messages in its own wire format. Callers only ever add
plain user turns ({"role": "user", "content": text}); the assistant turns and
tool results come back from the model object already in the right shape
(`ChatResult.assistant_message`, `ChatModel.tool_results`).

Every call records tokens and wall time, so designs can be compared on cost,
speed and context use (`ChatResult.input_tokens` is the prompt size the model
actually saw: the number that hits a local model's context limit).
"""
from __future__ import annotations

import json
import time
import uuid
from dataclasses import dataclass, field
from typing import Any, Protocol

import httpx

from .tracing import traced_chat


@dataclass
class ToolCall:
    id: str
    name: str
    args: dict[str, Any]


@dataclass
class ChatResult:
    text: str
    tool_calls: list[ToolCall]
    assistant_message: dict[str, Any]  # append to the history as-is
    input_tokens: int
    output_tokens: int
    seconds: float
    stop: str = "end"  # "end", "tool_use", "max_tokens", "refusal", "pause"


class LLMError(RuntimeError):
    pass


class ChatModel(Protocol):
    name: str  # e.g. "ollama:qwen3:8b"

    def chat(self, system: str, messages: list[dict[str, Any]], tools: list[dict[str, Any]] | None = None,
             schema: dict[str, Any] | None = None) -> ChatResult:
        """One model call. `tools`: Anthropic-style tool defs (name, description, input_schema).
        `schema`: JSON schema the reply must follow (then `text` is the JSON)."""
        ...

    def tool_results(self, results: list[tuple[ToolCall, str, bool]]) -> list[dict[str, Any]]:
        """Messages carrying (call, output, is_error) results back to the model."""
        ...


def parse_json(result: ChatResult) -> dict[str, Any]:
    """The JSON object in a structured reply (tolerates code fences some local models add)."""
    text = result.text.strip()
    if text.startswith("```"):
        text = text.strip("`").removeprefix("json").strip()
    try:
        data = json.loads(text)
    except json.JSONDecodeError as err:
        raise LLMError(f"model returned invalid JSON: {result.text[:200]!r}") from err
    if not isinstance(data, dict):
        raise LLMError(f"model returned JSON that isn't an object: {result.text[:200]!r}")
    return data


# ---- Ollama ------------------------------------------------------------------------

@dataclass
class OllamaModel:
    """A local model served by Ollama (/api/chat).

    num_ctx: Ollama's default context window is small and it silently drops the
    start of longer prompts, so it's set explicitly. think: None = the model's
    default; False turns off a thinking model's reasoning (faster, often worse).
    """

    model: str = "qwen3:8b"
    host: str = "http://localhost:11434"
    num_ctx: int = 16384
    think: bool | None = None
    temperature: float = 0.0
    max_output: int = 4096  # num_predict, thinking included: stops a reasoning loop that never ends
    timeout_s: float = 300.0
    _client: httpx.Client | None = field(default=None, repr=False)

    @property
    def name(self) -> str:
        return f"ollama:{self.model}"

    def _http(self) -> httpx.Client:
        if self._client is None:
            self._client = httpx.Client(base_url=self.host, timeout=self.timeout_s)
        return self._client

    @traced_chat
    def chat(self, system, messages, tools=None, schema=None) -> ChatResult:
        body: dict[str, Any] = {
            "model": self.model,
            "messages": [{"role": "system", "content": system}, *messages],
            "stream": False,
            "options": {"num_ctx": self.num_ctx, "temperature": self.temperature, "num_predict": self.max_output},
        }
        if self.think is not None:
            body["think"] = self.think
        if tools:
            body["tools"] = [{"type": "function", "function": {
                "name": t["name"], "description": t["description"], "parameters": t["input_schema"]}} for t in tools]
        if schema:
            body["format"] = schema
        t0 = time.perf_counter()
        try:
            r = self._http().post("/api/chat", json=body)
        except httpx.HTTPError as err:
            raise LLMError(f"couldn't reach Ollama at {self.host} ({err}); is `ollama serve` running?") from err
        if r.status_code != 200:
            raise LLMError(f"Ollama error {r.status_code}: {r.text[:300]}")
        data = r.json()
        msg = data.get("message") or {}
        calls = []
        for c in msg.get("tool_calls") or []:
            fn = c.get("function") or {}
            args = fn.get("arguments") or {}
            if isinstance(args, str):
                try:
                    args = json.loads(args)
                except json.JSONDecodeError:
                    args = {}
            calls.append(ToolCall(id=c.get("id") or uuid.uuid4().hex[:8], name=fn.get("name", ""), args=args))
        assistant = {"role": "assistant", "content": msg.get("content", "")}
        if msg.get("tool_calls"):
            assistant["tool_calls"] = msg["tool_calls"]
        done = data.get("done_reason") or "stop"
        return ChatResult(
            text=(msg.get("content") or "").strip(),
            tool_calls=calls,
            assistant_message=assistant,
            input_tokens=int(data.get("prompt_eval_count") or 0),
            output_tokens=int(data.get("eval_count") or 0),
            seconds=time.perf_counter() - t0,
            stop="tool_use" if calls else ("max_tokens" if done == "length" else "end"),
        )

    def tool_results(self, results):
        return [{"role": "tool", "tool_name": call.name, "content": out} for call, out, _ in results]


# ---- Anthropic -----------------------------------------------------------------------

FALLBACK_BETA = "server-side-fallback-2026-07-01"


@dataclass
class AnthropicModel:
    """Claude through the Messages API (credentials from ANTHROPIC_API_KEY or `ant auth login`)."""

    model: str = "claude-opus-5-5"
    effort: str = "medium"
    max_tokens: int = 16000
    client: Any = None

    @property
    def name(self) -> str:
        return f"anthropic:{self.model}"

    @traced_chat
    def chat(self, system, messages, tools=None, schema=None) -> ChatResult:
        if self.client is None:
            import anthropic

            self.client = anthropic.Anthropic()
        output_config: dict[str, Any] = {"effort": self.effort}
        if schema:
            output_config["format"] = {"type": "json_schema", "schema": schema}
        kwargs: dict[str, Any] = {}
        if tools:
            kwargs["tools"] = [{**t, "strict": True} for t in tools]
        t0 = time.perf_counter()
        response = self.client.beta.messages.create(
            model=self.model,
            max_tokens=self.max_tokens,
            system=system,
            messages=messages,
            thinking={"type": "adaptive"},
            output_config=output_config,
            cache_control={"type": "ephemeral"},
            betas=[FALLBACK_BETA],
            fallbacks="default",
            **kwargs,
        )
        calls = [ToolCall(b.id, b.name, b.input if isinstance(b.input, dict) else json.loads(b.input))
                 for b in response.content if b.type == "tool_use"]
        u = response.usage
        stop = {"tool_use": "tool_use", "max_tokens": "max_tokens", "refusal": "refusal",
                "pause_turn": "pause"}.get(response.stop_reason, "end")
        return ChatResult(
            text="".join(b.text for b in response.content if b.type == "text").strip(),
            tool_calls=calls,
            # Full content (thinking and tool_use blocks) so the next request replays it unchanged.
            assistant_message={"role": "assistant", "content": response.content},
            input_tokens=(u.input_tokens + (u.cache_read_input_tokens or 0) + (u.cache_creation_input_tokens or 0)),
            output_tokens=u.output_tokens,
            seconds=time.perf_counter() - t0,
            stop=stop,
        )

    def tool_results(self, results):
        # All results in one user message, so the model keeps making parallel calls.
        return [{"role": "user", "content": [
            {"type": "tool_result", "tool_use_id": call.id, "content": out, "is_error": err}
            for call, out, err in results]}]


# ---- Claude Code (your Claude subscription, no API key) -----------------------------------

def claude_binary() -> str:
    from .ui.server import find_claude  # CLAUDE_BIN, PATH, or the VS Code extension's copy

    found = find_claude()
    if not found:
        raise LLMError("Claude Code CLI not found: install it or set CLAUDE_BIN")
    return found


def claude_env() -> dict[str, str]:
    """The environment for Claude Code runs: no API key, so it uses the signed-in subscription."""
    import os

    from .tracing import child_env

    env = {k: v for k, v in os.environ.items() if k not in {"ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN"}}
    return env | child_env()  # tool commands it runs trace under the current span (or not at all)


@dataclass
class ClaudeCodeModel:
    """Claude through `claude -p` (Claude Code print mode), billed to your Claude subscription.

    Each call is a fresh, stripped-down session: our system prompt replaces Claude Code's, no
    built-in tools, no settings, skills, MCP servers or project files, run from a temp folder.
    Structured output uses Claude Code's --json-schema. Tool use isn't offered here: the single
    agent on Claude Code is agent/claude_code.py, which uses the real /caddie command instead.
    model: None = the account's default (Opus 5.5 on Pro at the time of writing).
    """

    model: str | None = None
    effort: str | None = None
    timeout_s: float = 300.0
    supports_tools = False  # no tool loops (see above); callers that need tools check this

    @property
    def name(self) -> str:
        return f"claude-code:{self.model or 'default'}"

    @traced_chat
    def chat(self, system, messages, tools=None, schema=None) -> ChatResult:
        import subprocess
        import tempfile

        if tools:
            raise LLMError("ClaudeCodeModel doesn't run tool loops; use agent.claude_code.ClaudeCodeAgent")
        prompt = messages[-1]["content"]
        if len(messages) > 1:  # e.g. the pipeline's rewrite step: replay the exchange as text
            earlier = "\n\n".join(f"{m['role'].upper()}: {m['content']}" for m in messages[:-1])
            prompt = f"Earlier in this exchange:\n\n{earlier}\n\nNow: {prompt}"
        cmd = [claude_binary(), "-p", prompt, "--output-format", "json", "--system-prompt", system,
               "--tools", "", "--no-session-persistence", "--disable-slash-commands",
               "--setting-sources", "", "--strict-mcp-config"]
        if self.model:
            cmd += ["--model", self.model]
        if self.effort:
            cmd += ["--effort", self.effort]
        if schema:
            cmd += ["--json-schema", json.dumps(schema)]
        t0 = time.perf_counter()
        try:
            proc = subprocess.run(cmd, cwd=tempfile.gettempdir(), env=claude_env(), capture_output=True, text=True,
                                  timeout=self.timeout_s, stdin=subprocess.DEVNULL, check=False)
        except subprocess.TimeoutExpired as err:
            raise LLMError(f"Claude Code timed out after {self.timeout_s:.0f}s") from err
        try:
            data = json.loads(proc.stdout)
        except json.JSONDecodeError:
            raise LLMError(f"Claude Code failed: {(proc.stderr or proc.stdout).strip()[:300]}") from None
        if data.get("is_error"):
            raise LLMError(f"Claude Code error: {data.get('result') or data.get('subtype')}")
        text = json.dumps(data["structured_output"]) if schema and data.get("structured_output") is not None \
            else (data.get("result") or "")
        u = data.get("usage") or {}
        return ChatResult(
            text=text.strip(),
            tool_calls=[],
            assistant_message={"role": "assistant", "content": text},
            input_tokens=int((u.get("input_tokens") or 0) + (u.get("cache_read_input_tokens") or 0)
                             + (u.get("cache_creation_input_tokens") or 0)),
            output_tokens=int(u.get("output_tokens") or 0),
            seconds=time.perf_counter() - t0,
        )

    def tool_results(self, results):
        raise LLMError("ClaudeCodeModel doesn't run tool loops")


def make_model(spec: str, **kw: Any) -> ChatModel:
    """"ollama:qwen3:8b", "anthropic:claude-opus-5-5" or "claude-code[:MODEL]" (a bare name means Ollama)."""
    provider, _, name = spec.partition(":")
    if provider == "claude-code":
        return ClaudeCodeModel(model=name or None, effort=kw.get("effort"))
    if provider == "anthropic":
        return AnthropicModel(model=name or "claude-opus-5-5", effort=kw.get("effort") or "medium")
    if provider == "ollama":
        return OllamaModel(model=name or "qwen3:8b", **{k: v for k, v in kw.items() if k in {"num_ctx", "think", "host"}})
    return OllamaModel(model=spec, **{k: v for k, v in kw.items() if k in {"num_ctx", "think", "host"}})
