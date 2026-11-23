"""Hybrid retrieval: exact rule lookup + BM25 + dense, fused with Reciprocal Rank Fusion,
then expanded with definitions and attached interpretations."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

from ai_caddie.config import RetrievalSettings
from ai_caddie.llm.base import ChatMessage, LLMClient, LLMError
from ai_caddie.rules import glossary, ids
from ai_caddie.rules.index import BM25Index, DenseIndex
from ai_caddie.rules.models import Chunk, ScoredChunk

Mode = Literal["dense", "bm25", "hybrid"]

REWRITE_SYSTEM = (
    "You rewrite golfers' questions into Rules of Golf vocabulary for a search engine. "
    "Use defined terms such as penalty area, general area, abnormal course condition, "
    "immovable obstruction, movable obstruction, loose impediment, relief area, "
    "nearest point of complete relief, stroke-and-distance, provisional ball, "
    "unplayable ball, embedded ball, wrong ball, wrong place. Do not answer the question."
)


class Rewrite(BaseModel):
    queries: list[str] = Field(description="1-3 search queries using Rules terminology.")


class RetrievalResult(BaseModel):
    query: str
    queries: list[str]
    hits: list[ScoredChunk]           # ranked results
    context: list[Chunk]              # hits + expansions, what the answer model sees

    @property
    def hit_ids(self) -> list[str]:
        return [h.chunk.id for h in self.hits]

    @property
    def context_ids(self) -> set[str]:
        return {c.node_id for c in self.context}


class Retriever:
    def __init__(
        self,
        chunks: list[Chunk],
        dense: DenseIndex | None,
        settings: RetrievalSettings,
        rewriter: LLMClient | None = None,
    ) -> None:
        self.chunks = chunks
        self.by_id = {c.id: c for c in chunks}
        self.by_node: dict[str, list[Chunk]] = {}
        for c in chunks:
            self.by_node.setdefault(c.node_id, []).append(c)
        self.node_ids = set(self.by_node)
        self.bm25 = BM25Index(chunks)
        self.dense = dense
        self.settings = settings
        self.rewriter = rewriter

    # -- query understanding ---------------------------------------------------------
    def _rewrite(self, query: str) -> list[str]:
        if not (self.rewriter and self.settings.use_llm_rewrite):
            return []
        try:
            r = self.rewriter.chat([ChatMessage(role="user", content=query)],
                                   system=REWRITE_SYSTEM, response_model=Rewrite,
                                   max_tokens=300, task="query_rewrite")
        except LLMError:
            return []  # rewrite is an optimisation; never fail retrieval over it
        return [q for q in r.parsed.queries[:3] if q.strip()]

    def _exact(self, query: str) -> list[Chunk]:
        out: list[Chunk] = []
        for ref in ids.find_refs(query):
            target = ids.resolve(ref, self.node_ids)
            if not target:
                continue
            matches = [c for c in self.chunks if ids.is_descendant_or_self(c.node_id, target)
                       and c.type == "rule"]
            out.extend(matches[:4])
        return out

    # -- retrieval -------------------------------------------------------------------
    def retrieve(self, query: str, mode: Mode = "hybrid", k: int | None = None,
                 rewrite: bool = True) -> RetrievalResult:
        k = k or self.settings.top_k
        n = self.settings.candidates
        expanded = glossary.expand(query)
        queries = [query, expanded] if expanded != query else [query]
        if rewrite and mode != "bm25":
            queries += self._rewrite(query)

        rankings: dict[str, list[str]] = {}
        if mode in ("bm25", "hybrid"):
            rankings["bm25"] = [c.id for c, _ in self.bm25.search(" ".join(queries), n)]
        if mode in ("dense", "hybrid"):
            if self.dense is None:
                raise RuntimeError("Dense index not built. Run `caddie rules index`.")
            rankings["dense"] = [cid for cid, _ in self.dense.search(queries, n)
                                 if cid in self.by_id]

        scores: dict[str, float] = {}
        via: dict[str, list[str]] = {}
        for name, ranked in rankings.items():
            for rank, cid in enumerate(ranked):
                scores[cid] = scores.get(cid, 0.0) + 1.0 / (self.settings.rrf_k + rank + 1)
                via.setdefault(cid, []).append(name)

        # Rules named explicitly in the question go first.
        exact = self._exact(query)
        top = max(scores.values(), default=0.0)
        for i, c in enumerate(exact):
            scores[c.id] = top + 1.0 - i * 1e-3
            via.setdefault(c.id, []).insert(0, "exact")

        ranked_ids = sorted(scores, key=scores.get, reverse=True)[:k]  # type: ignore[arg-type]
        hits = [ScoredChunk(chunk=self.by_id[c], score=round(scores[c], 5), via=via[c])
                for c in ranked_ids]
        return RetrievalResult(query=query, queries=queries, hits=hits,
                               context=self._expand(hits))

    def _expand(self, hits: list[ScoredChunk]) -> list[Chunk]:
        """Add parent headings, defined terms and attached interpretations, within budget."""
        budget = self.settings.context_char_budget
        out: list[Chunk] = []
        seen: set[str] = set()

        def add(c: Chunk) -> bool:
            nonlocal budget
            if c.id in seen or len(c.text) > budget:
                return False
            seen.add(c.id)
            out.append(c)
            budget -= len(c.text)
            return True

        for h in hits:
            add(h.chunk)
        for h in hits:   # interpretations attached to a retrieved rule
            for nid, chunks in self.by_node.items():
                if nid.startswith("interp:") and ids.parent(nid) == h.chunk.node_id:
                    for c in chunks[:1]:
                        add(c)
        for h in hits:   # definitions of terms used
            for d in h.chunk.defined_terms[:4]:
                for c in self.by_node.get(d, [])[:1]:
                    add(c)
        return out
