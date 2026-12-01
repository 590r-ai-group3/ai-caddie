"""Dense (Chroma + Ollama embeddings) and lexical (BM25) indexes over the chunks."""

from __future__ import annotations

import json
import re
from pathlib import Path

import chromadb
from rank_bm25 import BM25Okapi

from ai_caddie.config import Settings
from ai_caddie.llm.base import Embedder
from ai_caddie.rules.models import Chunk

STOPWORDS = set(
    "a an and are as at be by can do does for from has have how i if in is it its my "
    "of on or the that this to was what when where which who will with you your".split()
)


def tokenize(text: str) -> list[str]:
    return [t for t in re.findall(r"[a-z0-9]+(?:-[a-z0-9]+)*", text.lower())
            if t not in STOPWORDS]


class BM25Index:
    def __init__(self, chunks: list[Chunk]) -> None:
        self.chunks = chunks
        self._bm25 = BM25Okapi([tokenize(c.embed_text) for c in chunks])

    def search(self, query: str, k: int) -> list[tuple[Chunk, float]]:
        scores = self._bm25.get_scores(tokenize(query))
        order = sorted(range(len(scores)), key=lambda i: scores[i], reverse=True)[:k]
        return [(self.chunks[i], float(scores[i])) for i in order if scores[i] > 0]


class DenseIndex:
    def __init__(self, path: Path, name: str, embedder: Embedder) -> None:
        self.embedder = embedder
        self._client = chromadb.PersistentClient(path=str(path))
        self.name = name
        self._collection = self._client.get_or_create_collection(
            name, metadata={"hnsw:space": "cosine"}
        )

    @property
    def manifest(self) -> dict:
        return dict(self._collection.metadata or {})

    def count(self) -> int:
        return self._collection.count()

    def build(self, chunks: list[Chunk]) -> None:
        self._client.delete_collection(self.name)
        self._collection = self._client.create_collection(
            self.name,
            metadata={"hnsw:space": "cosine", "embedding_model": self.embedder.model},
        )
        for i in range(0, len(chunks), 64):
            batch = chunks[i : i + 64]
            self._collection.add(
                ids=[c.id for c in batch],
                embeddings=self.embedder.embed([c.embed_text for c in batch]),
                metadatas=[{"type": c.type, "node_id": c.node_id} for c in batch],
            )

    def search(self, queries: list[str], k: int) -> list[tuple[str, float]]:
        """Best cosine similarity per chunk id across all query variants."""
        res = self._collection.query(query_embeddings=self.embedder.embed(queries), n_results=k)
        best: dict[str, float] = {}
        for ids_, dists in zip(res["ids"], res["distances"] or [], strict=False):
            for cid, d in zip(ids_, dists, strict=False):
                best[cid] = max(best.get(cid, -1.0), 1 - d)
        return sorted(best.items(), key=lambda x: x[1], reverse=True)[:k]


def build_dense(settings: Settings, chunks: list[Chunk], embedder: Embedder) -> DenseIndex:
    idx = DenseIndex(settings.chroma_dir, settings.collection_name, embedder)
    idx.build(chunks)
    meta = {"edition": settings.rules.edition, "embedding_model": embedder.model,
            "chunks": len(chunks)}
    (settings.chroma_dir / f"{settings.collection_name}.json").write_text(json.dumps(meta))
    return idx
