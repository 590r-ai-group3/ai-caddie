from __future__ import annotations

import hashlib
import math
from pathlib import Path

import pytest

from ai_caddie.config import RetrievalSettings
from ai_caddie.llm.base import LLMResponse
from ai_caddie.rules.ingest.chunk import build_chunks
from ai_caddie.rules.ingest.parse_pdf import parse_source
from ai_caddie.rules.ingest.structure import build_nodes
from ai_caddie.rules.models import Chunk

FIXTURES = Path(__file__).parent / "fixtures"


class HashEmbedder:
    """Deterministic bag-of-words embedder so dense retrieval runs without Ollama."""

    model = "hash-test"

    def embed(self, texts: list[str]) -> list[list[float]]:
        out = []
        for t in texts:
            v = [0.0] * 256
            for w in t.lower().split():
                v[int(hashlib.md5(w.encode()).hexdigest(), 16) % 256] += 1
            n = math.sqrt(sum(x * x for x in v)) or 1
            out.append([x / n for x in v])
        return out


class FakeLLM:
    """Returns queued parsed objects in order; records the prompts it saw."""

    provider = "fake"
    model = "fake-model"

    def __init__(self, *parsed):
        self.queue = list(parsed)
        self.seen: list = []

    def chat(self, messages, *, system=None, response_model=None, max_tokens=4096, task=""):
        self.seen.append(messages)
        p = self.queue.pop(0)
        return LLMResponse(text="", parsed=p, provider="fake", model=self.model,
                           input_tokens=100, output_tokens=50)


@pytest.fixture
def nodes():
    return (build_nodes(parse_source(FIXTURES / "rules_sample.md"), "rules", "rules_sample.md")
            + build_nodes(parse_source(FIXTURES / "guide_sample.md"), "guide", "guide_sample.md"))


@pytest.fixture
def chunks(nodes) -> list[Chunk]:
    return build_chunks(nodes, "test")


@pytest.fixture
def retrieval_settings() -> RetrievalSettings:
    return RetrievalSettings(top_k=4, candidates=10, use_llm_rewrite=False)


@pytest.fixture(autouse=True)
def _no_langsmith(monkeypatch):
    """Tests never send traces, even after `source .env`."""
    monkeypatch.setenv("LANGSMITH_TRACING", "false")
