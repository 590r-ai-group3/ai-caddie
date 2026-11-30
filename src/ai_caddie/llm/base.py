"""Provider-neutral LLM interface shared by the Claude and Ollama clients."""

from __future__ import annotations

import json
import time
from datetime import UTC, datetime
from typing import Any, Literal, Protocol, TypeVar

from pydantic import BaseModel

from ai_caddie.config import LOG_DIR

T = TypeVar("T", bound=BaseModel)


class ChatMessage(BaseModel):
    role: Literal["user", "assistant"]
    content: str


class LLMResponse(BaseModel):
    text: str
    parsed: Any = None
    provider: str
    model: str
    input_tokens: int = 0
    output_tokens: int = 0
    latency_ms: float = 0.0


class LLMError(RuntimeError):
    """Raised when a model call fails or returns unusable output."""


class LLMUnavailable(LLMError):
    """Raised when the provider can't be reached (used to trigger fallback)."""


class LLMClient(Protocol):
    provider: str
    model: str

    def chat(
        self,
        messages: list[ChatMessage],
        *,
        system: str | None = None,
        response_model: type[T] | None = None,
        max_tokens: int = 4096,
        task: str = "",
    ) -> LLMResponse: ...


class Embedder(Protocol):
    model: str

    def embed(self, texts: list[str]) -> list[list[float]]: ...


class Timer:
    def __enter__(self) -> Timer:
        self.start = time.perf_counter()
        return self

    def __exit__(self, *exc: object) -> None:
        self.ms = (time.perf_counter() - self.start) * 1000


def log_call(task: str, resp: LLMResponse) -> None:
    """Append one line per model call so eval runs can compare providers."""
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    record = {
        "ts": datetime.now(UTC).isoformat(),
        "task": task,
        "provider": resp.provider,
        "model": resp.model,
        "latency_ms": round(resp.latency_ms, 1),
        "input_tokens": resp.input_tokens,
        "output_tokens": resp.output_tokens,
    }
    with (LOG_DIR / "llm_calls.jsonl").open("a") as f:
        f.write(json.dumps(record) + "\n")
