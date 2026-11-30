"""REST API. Run with: uv run caddie serve  (or uvicorn ai_caddie.api.main:app)"""

from __future__ import annotations

from typing import Literal

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from ai_caddie.llm.base import LLMError
from ai_caddie.llm.router import parse_model_override
from ai_caddie.rules.models import RulesAnswer
from ai_caddie.rules.service import RulesService

app = FastAPI(title="ai-caddie", version="0.1.0")
_service: RulesService | None = None


def service() -> RulesService:
    global _service
    if _service is None:
        _service = RulesService()
    return _service


class AskRequest(BaseModel):
    question: str = Field(min_length=3, max_length=2000)
    retrieval: Literal["dense", "bm25", "hybrid"] = "hybrid"
    model: str | None = Field(default=None, description="e.g. 'ollama:qwen2.5:14b'")


class Source(BaseModel):
    id: str
    type: str
    title: str
    breadcrumb: str
    score: float | None = None


class AskResponse(BaseModel):
    answer: RulesAnswer
    sources: list[Source]
    model: str
    invalid_citations: list[str]


@app.get("/health")
def health() -> dict:
    s = service()
    try:
        n = len(s.chunks)
    except FileNotFoundError:
        n = 0
    return {"status": "ok", "edition": s.settings.rules.edition, "chunks": n}


@app.post("/rules/ask", response_model=AskResponse)
def ask(req: AskRequest) -> AskResponse:
    s = service()
    try:
        override = parse_model_override(req.model) if req.model else None
        result = s.ask(req.question, mode=req.retrieval, model=override)
    except ValueError as e:
        raise HTTPException(400, str(e)) from e
    except FileNotFoundError as e:
        raise HTTPException(503, str(e)) from e
    except LLMError as e:
        raise HTTPException(502, str(e)) from e
    scores = {h.chunk.id: h.score for h in result.retrieval.hits}
    return AskResponse(
        answer=result.answer,
        sources=[Source(id=c.node_id, type=c.type, title=c.title, breadcrumb=c.breadcrumb,
                        score=scores.get(c.id)) for c in result.retrieval.context],
        model=result.calls[-1].model,
        invalid_citations=result.invalid_citations,
    )
