from fastapi.testclient import TestClient

from ai_caddie.api import main
from ai_caddie.rules.answer import answer_question
from ai_caddie.rules.models import Citation, RulesAnswer
from ai_caddie.rules.retrieve import Retriever
from tests.conftest import FakeLLM


class FakeService:
    def __init__(self, chunks, settings):
        self.retriever = Retriever(chunks, None, settings)
        self.chunks = chunks

    def ask(self, question, mode="hybrid", model=None):
        r = self.retriever.retrieve(question, mode="bm25")
        ans = RulesAnswer(answerable=True, answer="ok", confidence="high", options=[], caveats=[],
                          citations=[Citation(id="16.1b", supports="x")])
        return answer_question(question, r, FakeLLM(ans, ans), "test")


def test_ask_endpoint(monkeypatch, chunks, retrieval_settings):
    monkeypatch.setattr(main, "_service", FakeService(chunks, retrieval_settings))
    client = TestClient(main.app)
    r = client.post("/rules/ask", json={"question": "ball on cart path"})
    assert r.status_code == 200
    body = r.json()
    assert body["answer"]["answer"] == "ok"
    assert body["sources"]


def test_bad_model_override(monkeypatch, chunks, retrieval_settings):
    svc = FakeService(chunks, retrieval_settings)

    def ask(question, mode="hybrid", model=None):
        raise ValueError("bad model")

    svc.ask = ask
    monkeypatch.setattr(main, "_service", svc)
    r = TestClient(main.app).post("/rules/ask", json={"question": "abc", "model": "x"})
    assert r.status_code == 400
