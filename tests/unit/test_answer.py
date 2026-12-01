from ai_caddie.rules.answer import answer_question, format_sources
from ai_caddie.rules.models import Citation, ReliefOption, RulesAnswer
from ai_caddie.rules.retrieve import Retriever
from tests.conftest import FakeLLM


def _answer(cites, conf="high"):
    return RulesAnswer(
        answerable=True, answer="No free relief; use Rule 17.",
        options=[ReliefOption(name="Back-on-the-line", procedure="Drop on the line",
                              penalty="One penalty stroke", citations=["17.1d(2)"])],
        citations=[Citation(id=c, supports="x") for c in cites], confidence=conf, caveats=[])


def _retrieval(chunks, settings):
    settings.top_k = 8
    return Retriever(chunks, None, settings).retrieve(
        "no relief in penalty area from abnormal course condition; back-on-the-line relief",
        mode="bm25")


def test_sources_are_tagged_with_ids(chunks, retrieval_settings):
    xml = format_sources(_retrieval(chunks, retrieval_settings).context)
    assert '<source id="16.1a(2)"' in xml


def test_valid_citations_pass_without_retry(chunks, retrieval_settings):
    llm = FakeLLM(_answer(["Rule 16.1A(2)", "17.1"]))
    res = answer_question("q", _retrieval(chunks, retrieval_settings), llm, "test")
    assert not res.retried and res.invalid_citations == []
    assert res.answer.citations[0].id == "16.1a(2)"   # normalised
    assert "17.1d(2)" in res.cited_ids


def test_invalid_citation_triggers_retry_then_drop(chunks, retrieval_settings):
    llm = FakeLLM(_answer(["16.1a(2)", "25.4"]), _answer(["16.1a(2)", "25.4"]))
    res = answer_question("q", _retrieval(chunks, retrieval_settings), llm, "test")
    assert res.retried
    assert res.invalid_citations == ["25.4"]
    assert [c.id for c in res.answer.citations] == ["16.1a(2)"]
    assert res.answer.confidence == "medium"
    assert "25.4" in llm.seen[1][-1].content   # retry prompt names the bad ID


def test_retry_can_fix(chunks, retrieval_settings):
    llm = FakeLLM(_answer(["99.9"]), _answer(["16.1a(2)"]))
    res = answer_question("q", _retrieval(chunks, retrieval_settings), llm, "test")
    assert res.retried and res.invalid_citations == []
    assert res.answer.confidence == "high"


def test_uncited_answer_is_retried(chunks, retrieval_settings):
    llm = FakeLLM(_answer([]), _answer(["16.1a(2)"]))
    res = answer_question("q", _retrieval(chunks, retrieval_settings), llm, "test")
    assert res.retried and "no citations" in llm.seen[1][-1].content
    assert [c.id for c in res.answer.citations] == ["16.1a(2)"]
