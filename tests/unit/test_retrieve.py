from ai_caddie.rules import glossary
from ai_caddie.rules.index import DenseIndex
from ai_caddie.rules.retrieve import Retriever
from tests.conftest import HashEmbedder


def test_glossary_expands_slang():
    q = glossary.expand("my ball is on the cart path near red stakes")
    assert "immovable obstruction" in q
    assert "red penalty area" in q
    assert glossary.expand("hello") == "hello"


def test_exact_rule_reference_ranks_first(chunks, retrieval_settings):
    r = Retriever(chunks, None, retrieval_settings).retrieve("What does Rule 16.1b say?",
                                                             mode="bm25")
    assert r.hits[0].chunk.id == "16.1b"
    assert "exact" in r.hits[0].via


def test_bm25_finds_penalty_area_relief(chunks, retrieval_settings):
    r = Retriever(chunks, None, retrieval_settings).retrieve(
        "ball in the red stakes, can I drop sideways two club lengths?", mode="bm25")
    assert "17.1d(3)" in [h.chunk.id for h in r.hits]


def test_hybrid_with_dense(tmp_path, chunks, retrieval_settings):
    dense = DenseIndex(tmp_path, "test-rules", HashEmbedder())
    dense.build(chunks)
    r = Retriever(chunks, dense, retrieval_settings).retrieve(
        "My ball is in a penalty area next to a cart path", mode="hybrid")
    ids_ = [h.chunk.id for h in r.hits]
    assert "16.1a(2)" in ids_
    assert any("dense" in h.via for h in r.hits)


def test_context_expansion_adds_definitions_and_interpretations(chunks, retrieval_settings):
    r = Retriever(chunks, None, retrieval_settings).retrieve(
        "back-on-the-line relief penalty area", mode="bm25")
    ctx = r.context_ids
    assert "interp:17.1d/2" in ctx            # attached to retrieved 17.1d(...)? via parent
    assert "def:penalty-area" in ctx


def test_rewrite_failure_is_ignored(chunks, retrieval_settings):
    from ai_caddie.llm.base import LLMError

    class Broken:
        provider = model = "x"

        def chat(self, *a, **k):
            raise LLMError("down")

    retrieval_settings.use_llm_rewrite = True
    r = Retriever(chunks, None, retrieval_settings, rewriter=Broken()).retrieve(
        "cart path", mode="bm25")
    assert r.hits
