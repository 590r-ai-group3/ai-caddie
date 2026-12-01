"""Wires settings, indexes and models together for the CLI, API and evals."""

from __future__ import annotations

from functools import cached_property

from ai_caddie.config import ModelSpec, Settings, get_settings
from ai_caddie.llm.base import LLMClient
from ai_caddie.llm.router import ModelRouter
from ai_caddie.rules.answer import AnswerResult, answer_question
from ai_caddie.rules.index import DenseIndex
from ai_caddie.rules.ingest.pipeline import load_chunks
from ai_caddie.rules.models import Chunk
from ai_caddie.rules.retrieve import Mode, RetrievalResult, Retriever


class RulesService:
    def __init__(self, settings: Settings | None = None, router: ModelRouter | None = None,
                 use_rewrite: bool | None = None) -> None:
        self.settings = settings or get_settings()
        self.router = router or ModelRouter(self.settings)
        if use_rewrite is not None:
            self.settings.rules.retrieval.use_llm_rewrite = use_rewrite

    @cached_property
    def chunks(self) -> list[Chunk]:
        return load_chunks(self.settings.chunks_path)

    @cached_property
    def dense(self) -> DenseIndex | None:
        idx = DenseIndex(self.settings.chroma_dir, self.settings.collection_name,
                         self.router.embedder())
        return idx if idx.count() else None

    @cached_property
    def retriever(self) -> Retriever:
        rewriter = (self.router.for_task("query_rewrite")
                    if self.settings.rules.retrieval.use_llm_rewrite else None)
        return Retriever(self.chunks, self.dense, self.settings.rules.retrieval, rewriter)

    def retrieve(self, question: str, mode: Mode = "hybrid") -> RetrievalResult:
        if mode != "bm25" and self.dense is None:
            mode = "bm25"   # works before the dense index is built
        return self.retriever.retrieve(question, mode=mode)

    def answer_client(self, override: ModelSpec | None = None) -> LLMClient:
        return self.router.for_task("rules_answer", override)

    def ask(self, question: str, mode: Mode = "hybrid", model: ModelSpec | None = None,
            llm: LLMClient | None = None, situation: str | None = None,
            search_hint: str | None = None,
            history: list[tuple[str, str]] | None = None) -> AnswerResult:
        """`search_hint`: Rules terms for the player's lie (e.g. "ball in a bunker"), added
        to the search, not to the question. With `history`, the previous question is searched
        too, so a short follow-up ("yes, red stakes") still finds the right Rules."""
        search = " ".join(x for x in (history[-1][0] if history else None, question,
                                      search_hint) if x)
        retrieval = self.retrieve(search, mode)
        retrieval.query = question
        return answer_question(question, retrieval, llm or self.answer_client(model),
                               self.settings.rules.edition, situation=situation,
                               history=history)
