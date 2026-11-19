"""Local models via Ollama."""

from __future__ import annotations

import os

import httpx
import ollama
from pydantic import ValidationError

from ai_caddie.llm.base import (
    ChatMessage,
    LLMError,
    LLMResponse,
    LLMUnavailable,
    T,
    Timer,
    log_call,
)


def _client() -> ollama.Client:
    return ollama.Client(host=os.environ.get("OLLAMA_HOST", "http://localhost:11434"))


def _wrap_error(e: Exception, model: str) -> LLMError:
    if isinstance(e, ollama.ResponseError) and e.status_code == 404:
        return LLMError(f"Ollama model '{model}' not found. Run: ollama pull {model}")
    if isinstance(e, (httpx.ConnectError, ConnectionError)):
        return LLMUnavailable("Ollama is not running. Start it with `ollama serve`.")
    return LLMError(f"Ollama error: {e}")


class OllamaClient:
    provider = "ollama"

    def __init__(self, model: str) -> None:
        self.model = model
        self._client = _client()

    def chat(
        self,
        messages: list[ChatMessage],
        *,
        system: str | None = None,
        response_model: type[T] | None = None,
        max_tokens: int = 4096,
        task: str = "",
    ) -> LLMResponse:
        msgs = [{"role": "system", "content": system}] if system else []
        msgs += [m.model_dump() for m in messages]
        fmt = response_model.model_json_schema() if response_model else None
        total_in = total_out = 0
        elapsed = 0.0
        # One retry with the validation error fed back, since local models
        # occasionally emit JSON that doesn't match the schema.
        for attempt in range(2):
            try:
                with Timer() as t:
                    r = self._client.chat(
                        model=self.model,
                        messages=msgs,
                        format=fmt,
                        options={"temperature": 0, "num_predict": max_tokens},
                        think=False if "qwen3" in self.model else None,
                    )
            except Exception as e:  # noqa: BLE001 - normalised below
                raise _wrap_error(e, self.model) from e
            elapsed += t.ms
            total_in += r.prompt_eval_count or 0
            total_out += r.eval_count or 0
            text = r.message.content or ""
            parsed = None
            if response_model is not None:
                try:
                    parsed = response_model.model_validate_json(text)
                except ValidationError as e:
                    if attempt == 0:
                        msgs += [
                            {"role": "assistant", "content": text},
                            {
                                "role": "user",
                                "content": f"That JSON did not match the schema: {e}. "
                                "Return corrected JSON only.",
                            },
                        ]
                        continue
                    raise LLMError(f"{self.model} returned invalid JSON: {e}") from e
            resp = LLMResponse(
                text=text,
                parsed=parsed,
                provider=self.provider,
                model=self.model,
                input_tokens=total_in,
                output_tokens=total_out,
                latency_ms=elapsed,
            )
            log_call(task, resp)
            return resp
        raise LLMError("unreachable")


class OllamaEmbedder:
    def __init__(self, model: str) -> None:
        self.model = model
        self._client = _client()

    def embed(self, texts: list[str]) -> list[list[float]]:
        out: list[list[float]] = []
        for i in range(0, len(texts), 32):
            try:
                r = self._client.embed(model=self.model, input=texts[i : i + 32])
            except Exception as e:  # noqa: BLE001
                raise _wrap_error(e, self.model) from e
            out.extend(list(v) for v in r.embeddings)
        return out
