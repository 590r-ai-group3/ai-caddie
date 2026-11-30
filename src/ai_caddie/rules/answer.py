"""Cited answers from retrieved sources, with citation validation."""

from __future__ import annotations

from html import escape
from importlib import resources

from pydantic import BaseModel

from ai_caddie.llm.base import ChatMessage, LLMClient, LLMResponse
from ai_caddie.rules import ids
from ai_caddie.rules.models import Chunk, RulesAnswer
from ai_caddie.rules.retrieve import RetrievalResult


class AnswerResult(BaseModel):
    answer: RulesAnswer
    retrieval: RetrievalResult
    invalid_citations: list[str]
    retried: bool
    calls: list[LLMResponse]

    @property
    def cited_ids(self) -> list[str]:
        out: list[str] = []
        for c in self.answer.citations:
            if c.id not in out:
                out.append(c.id)
        for o in self.answer.options:
            for cid in o.citations:
                if cid not in out:
                    out.append(cid)
        return out


def system_prompt(edition: str) -> str:
    text = resources.files("ai_caddie.rules.prompts").joinpath("rules_answer.md").read_text()
    return text.replace("{edition}", edition)


def format_sources(chunks: list[Chunk]) -> str:
    parts = []
    for c in chunks:
        parts.append(
            f'<source id="{escape(c.node_id)}" type="{c.type}" '
            f'title="{escape(c.title)}" path="{escape(c.breadcrumb)}">\n{c.text}\n</source>'
        )
    return "<sources>\n" + "\n".join(parts) + "\n</sources>"


def _valid(cited: str, allowed: set[str]) -> bool:
    """A citation is valid if it names a source, or a parent of one (citing 17.1 when the
    source was 17.1d is fine)."""
    cid = ids.normalize(cited)
    return cid in allowed or any(ids.is_descendant_or_self(a, cid) for a in allowed)


def _normalize_citations(ans: RulesAnswer) -> None:
    for c in ans.citations:
        c.id = ids.normalize(c.id)
    for o in ans.options:
        o.citations = [ids.normalize(x) for x in o.citations]


def invalid_citations(ans: RulesAnswer, allowed: set[str]) -> list[str]:
    bad = [c.id for c in ans.citations if not _valid(c.id, allowed)]
    bad += [x for o in ans.options for x in o.citations if not _valid(x, allowed)]
    return sorted(set(bad))


def _drop_invalid(ans: RulesAnswer, allowed: set[str]) -> RulesAnswer:
    ans.citations = [c for c in ans.citations if _valid(c.id, allowed)]
    for o in ans.options:
        o.citations = [x for x in o.citations if _valid(x, allowed)]
    ans.confidence = {"high": "medium", "medium": "low", "low": "low"}[ans.confidence]
    return ans


def format_history(history: list[tuple[str, str]]) -> str:
    """Earlier questions and answers, so a follow-up ("it's a red one") makes sense."""
    turns = "\n".join(f'<turn>\n<player>{escape(q)}</player>\n<official>{escape(a)}</official>\n</turn>'
                      for q, a in history)
    return f"<conversation>\n{turns}\n</conversation>"


def answer_question(question: str, retrieval: RetrievalResult, llm: LLMClient,
                    edition: str, situation: str | None = None,
                    history: list[tuple[str, str]] | None = None) -> AnswerResult:
    """`situation`: what the caller knows about the player's position (hole, lie from the
    course map). `history`: earlier (question, answer) pairs from the same conversation."""
    allowed = retrieval.context_ids
    parts = [format_sources(retrieval.context)]
    if history:
        parts.append(format_history(history))
    if situation:
        parts.append(f"<situation>\n{situation}\n</situation>")
    parts.append(f"<question>\n{question}\n</question>")
    user = "\n\n".join(parts)
    messages = [ChatMessage(role="user", content=user)]
    system = system_prompt(edition)
    calls = [llm.chat(messages, system=system, response_model=RulesAnswer,
                      max_tokens=4096, task="rules_answer")]
    ans: RulesAnswer = calls[0].parsed
    _normalize_citations(ans)
    bad = invalid_citations(ans, allowed)
    uncited = ans.answerable and not ans.citations
    retried = False
    if bad or uncited:
        # One retry, telling the model exactly what was wrong with its citations.
        retried = True
        problem = (f"These cited IDs are not in <sources>: {', '.join(bad)}." if bad
                   else "Your answer has no citations.")
        messages += [
            ChatMessage(role="assistant", content=ans.model_dump_json()),
            ChatMessage(role="user", content=(
                f"{problem} Re-answer, citing the source `id` for every claim and only IDs "
                "that appear in <sources>. Remove any claim the sources don't support.")),
        ]
        calls.append(llm.chat(messages, system=system, response_model=RulesAnswer,
                              max_tokens=4096, task="rules_answer_retry"))
        ans = calls[-1].parsed
        _normalize_citations(ans)
        bad = invalid_citations(ans, allowed)
        if bad:
            ans = _drop_invalid(ans, allowed)
    return AnswerResult(answer=ans, retrieval=retrieval, invalid_citations=bad,
                        retried=retried, calls=calls)
