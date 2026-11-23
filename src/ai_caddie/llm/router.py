"""Pick the right client for each task from config/models.yaml."""

from __future__ import annotations

from ai_caddie.config import ModelSpec, Settings, get_settings
from ai_caddie.llm.anthropic_client import AnthropicClient
from ai_caddie.llm.base import ChatMessage, Embedder, LLMClient, LLMResponse, LLMUnavailable, T
from ai_caddie.llm.ollama_client import OllamaClient, OllamaEmbedder


def build_client(spec: ModelSpec) -> LLMClient:
    if spec.provider == "anthropic":
        return AnthropicClient(spec.model, spec.effort)
    return OllamaClient(spec.model)


def parse_model_override(value: str) -> ModelSpec:
    """'ollama:qwen2.5:14b' or 'anthropic:claude-sonnet-5-5' -> ModelSpec."""
    provider, _, model = value.partition(":")
    if provider not in ("anthropic", "ollama") or not model:
        raise ValueError("Model override must look like 'ollama:<model>' or 'anthropic:<model>'.")
    return ModelSpec(provider=provider, model=model)  # type: ignore[arg-type]


class FallbackClient:
    """Use the primary client, switching to the fallback if it is unreachable."""

    def __init__(self, primary: LLMClient, fallback: LLMClient) -> None:
        self.primary, self.fallback = primary, fallback
        self.provider, self.model = primary.provider, primary.model

    def chat(self, messages: list[ChatMessage], **kwargs) -> LLMResponse:  # type: ignore[no-untyped-def]
        try:
            return self.primary.chat(messages, **kwargs)
        except LLMUnavailable:
            return self.fallback.chat(messages, **kwargs)


class ModelRouter:
    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()

    def spec(self, task: str) -> ModelSpec:
        try:
            return self.settings.models[task]
        except KeyError as e:
            raise KeyError(f"No model configured for task '{task}' in config/models.yaml") from e

    def for_task(self, task: str, override: ModelSpec | None = None) -> LLMClient:
        spec = override or self.spec(task)
        client = build_client(spec)
        fb = self.settings.models.get("fallback")
        if spec.provider == "ollama" and fb is not None:
            return FallbackClient(client, build_client(fb))
        return client

    def embedder(self) -> Embedder:
        spec = self.spec("embeddings")
        if spec.provider != "ollama":
            raise ValueError("Only Ollama embeddings are supported (Claude has no embedding API).")
        return OllamaEmbedder(spec.model)


__all__ = ["ModelRouter", "FallbackClient", "parse_model_override", "T"]
