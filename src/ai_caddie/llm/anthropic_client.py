"""Claude via the official Anthropic SDK."""

from __future__ import annotations

from typing import Any

import anthropic

from ai_caddie.llm.base import (
    ChatMessage,
    LLMError,
    LLMResponse,
    LLMUnavailable,
    T,
    Timer,
    log_call,
)

# Server-side refusal fallback: if a safety classifier declines, the API re-runs the
# request on a suitable fallback model inside the same call.
FALLBACK_BETA = "server-side-fallback-2026-07-01"
FALLBACK_MODELS = {"claude-sonnet-5-5", "claude-opus-5-5", "claude-opus-5", "claude-fable-5-2"}


class AnthropicClient:
    provider = "anthropic"

    def __init__(self, model: str, effort: str | None = None) -> None:
        self.model = model
        self.effort = effort
        self._client = anthropic.Anthropic()

    def _kwargs(self, system: str | None, max_tokens: int) -> dict[str, Any]:
        kwargs: dict[str, Any] = {"model": self.model, "max_tokens": max_tokens}
        if system:
            kwargs["system"] = system
        if self.effort:
            kwargs["output_config"] = {"effort": self.effort}
        if self.model in FALLBACK_MODELS:
            kwargs["betas"] = [FALLBACK_BETA]
            kwargs["fallbacks"] = "default"
        return kwargs

    def chat(
        self,
        messages: list[ChatMessage],
        *,
        system: str | None = None,
        response_model: type[T] | None = None,
        max_tokens: int = 4096,
        task: str = "",
    ) -> LLMResponse:
        kwargs = self._kwargs(system, max_tokens)
        kwargs["messages"] = [m.model_dump() for m in messages]
        try:
            with Timer() as t:
                if response_model is not None:
                    msg = self._client.beta.messages.parse(output_format=response_model, **kwargs)
                else:
                    msg = self._client.beta.messages.create(**kwargs)
        except anthropic.AuthenticationError as e:
            raise LLMError(
                "Claude authentication failed: set ANTHROPIC_API_KEY in .env "
                "or run `ant auth login`."
            ) from e
        except (anthropic.APIConnectionError, anthropic.RateLimitError) as e:
            raise LLMUnavailable(f"Claude unavailable: {e}") from e
        except anthropic.APIStatusError as e:
            raise LLMError(f"Claude API error {e.status_code}: {e.message}") from e

        if msg.stop_reason == "refusal":
            raise LLMError("Claude declined this request.")
        if msg.stop_reason == "max_tokens":
            raise LLMError(f"Claude hit max_tokens={max_tokens}; raise the limit.")

        text = "".join(b.text for b in msg.content if b.type == "text")
        parsed = getattr(msg, "parsed_output", None) if response_model else None
        if response_model is not None and parsed is None:
            raise LLMError("Claude returned no structured output.")
        resp = LLMResponse(
            text=text,
            parsed=parsed,
            provider=self.provider,
            model=msg.model,
            input_tokens=msg.usage.input_tokens,
            output_tokens=msg.usage.output_tokens,
            latency_ms=t.ms,
        )
        log_call(task, resp)
        return resp
