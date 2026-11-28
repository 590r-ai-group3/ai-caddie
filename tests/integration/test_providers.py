"""Live provider checks. Run with: uv run pytest -m integration"""

import os

import pytest
from pydantic import BaseModel

from ai_caddie.llm.base import ChatMessage, LLMError
from ai_caddie.llm.router import ModelRouter

pytestmark = pytest.mark.integration


class Yes(BaseModel):
    answer: bool


def test_ollama_embeddings():
    try:
        v = ModelRouter().embedder().embed(["penalty area", "cart path"])
    except LLMError as e:
        pytest.skip(str(e))
    assert len(v) == 2 and len(v[0]) > 100


def test_ollama_structured_chat():
    try:
        r = ModelRouter().for_task("rules_answer_local").chat(
            [ChatMessage(role="user", content="Is golf played with a ball? JSON only.")],
            response_model=Yes, max_tokens=50)
    except LLMError as e:
        pytest.skip(str(e))
    assert r.parsed.answer is True


@pytest.mark.skipif(not os.environ.get("ANTHROPIC_API_KEY"), reason="no ANTHROPIC_API_KEY")
def test_claude_structured_chat():
    r = ModelRouter().for_task("rules_answer").chat(
        [ChatMessage(role="user", content="Is golf played with a ball?")],
        response_model=Yes, max_tokens=500)
    assert r.parsed.answer is True
