"""The Rules of Golf assistant inside the caddie: lie from the map, model adapter, chat, UI route."""

import pytest
from shapely.geometry import Point

from ai_caddie.caddie.llm import ChatResult
from ai_caddie.caddie.rules_chat import ChatModelClient, RulesChat, lie_at, situation
from ai_caddie.caddie.ui.server import App
from ai_caddie.config import RulesSettings, Settings
from ai_caddie.llm.base import ChatMessage, LLMError
from ai_caddie.rules.ingest.parse_pdf import Line, merge_rule_opener
from ai_caddie.rules.models import Citation, ReliefOption, RulesAnswer
from ai_caddie.rules.service import RulesService

from .test_agent import ctx  # noqa: F401  (fixture)


def _answer(cite="12.2b"):
    return RulesAnswer(answerable=True, answer="You may not touch the sand with your club.",
                       options=[ReliefOption(name="Unplayable", procedure="Drop in the bunker",
                                             penalty="One penalty stroke", citations=[cite])],
                       citations=[Citation(id=cite, supports="sand")], caveats=[], confidence="high")


class FakeModel:
    """A caddie ChatModel that replies with queued JSON and records what it was sent."""

    name = "fake:model"

    def __init__(self, *replies):
        self.replies = list(replies)
        self.seen = []

    def chat(self, system, messages, tools=None, schema=None):
        self.seen.append({"system": system, "messages": messages, "schema": schema})
        r = self.replies.pop(0)
        text = r.model_dump_json() if hasattr(r, "model_dump_json") else r
        return ChatResult(text=text, tool_calls=[], assistant_message={}, input_tokens=10, output_tokens=5, seconds=0.1)


def _latlon(c, pt):
    lat, lon = c.course.projector.to_latlon(pt.x, pt.y)
    return {"lat": lat, "lon": lon}


def _inside(c, hole, kind):
    f = next(f for f in c.course.holes[hole].hazards if f.kind.value == kind)
    return f.geom.representative_point()


# ---- lie from the map ----


def test_lie_from_the_map(ctx):  # noqa: F811
    h1, h2 = ctx.course.holes["1"], ctx.course.holes["2"]
    assert lie_at(ctx.course, h1, _inside(ctx, "1", "water")).area == "penalty area"
    assert lie_at(ctx.course, h1, _inside(ctx, "1", "bunker")).area == "bunker"
    assert lie_at(ctx.course, h1, h1.green.geom.representative_point()).area == "putting green"
    assert lie_at(ctx.course, h1, h2.green.geom.representative_point()).area == "wrong green"
    far = Point(h1.green_center.x + 5000, h1.green_center.y)
    assert lie_at(ctx.course, h1, far).area == "general area"


def test_situation_names_the_hole_lie_and_competition(ctx):  # noqa: F811
    text, lie = situation(ctx, "1", _latlon(ctx, _inside(ctx, "1", "bunker")), competition=True)
    assert text.startswith("Hole 1, par 4") and "in a bunker" in text and "competition round" in text
    assert lie.search == "ball in bunker"
    text, lie = situation(ctx, "1", None)
    assert "isn't marked" in text and lie is None
    assert situation(ctx, None, None) == (None, None) and situation(ctx, "99", None) == (None, None)


# ---- the caddie's models as a rules LLM client ----


def test_chat_model_client_parses_and_reports_errors():
    model = FakeModel(_answer(), "not json")
    client = ChatModelClient(model)
    r = client.chat([ChatMessage(role="user", content="q")], system="sys", response_model=RulesAnswer)
    assert r.parsed.citations[0].id == "12.2b" and r.model == "fake:model"
    assert model.seen[0]["schema"]["additionalProperties"] is False  # strict schema for the API
    with pytest.raises(LLMError):
        client.chat([ChatMessage(role="user", content="q")], response_model=RulesAnswer)


# ---- the chat: situation in the prompt, follow-ups keep the thread ----


def _service(chunks, retrieval_settings):
    svc = RulesService(Settings(rules=RulesSettings(edition="test", retrieval=retrieval_settings), models={}))
    svc.__dict__.update(chunks=chunks, dense=None)  # skip the files and the dense index
    return svc


def test_rules_chat_sends_the_situation_and_history(ctx, chunks, retrieval_settings):  # noqa: F811
    model = FakeModel(_answer("17.1d"), _answer("17.1d"))
    chat = RulesChat(model, service=_service(chunks, retrieval_settings))
    assert chat.status()["ready"] and chat.status()["edition"] == "test"
    water = _latlon(ctx, _inside(ctx, "1", "water"))
    r = chat.ask("what are my options?", ctx, hole="1", ball=water)
    prompt = model.seen[0]["messages"][0]["content"]
    assert "<situation>" in prompt and "penalty area" in prompt and "<conversation>" not in prompt
    assert r.lie["area"] == "penalty area"
    cited = [s for s in r.sources if s["cited"]]
    assert cited and all(s["id"].startswith("17.1d") for s in cited) and cited[0]["text"]
    assert any(s["id"].startswith("17.1") for s in r.sources)  # the lie steered the search

    chat.ask("they're red stakes", ctx, hole="1", ball=water)
    follow = model.seen[1]["messages"][0]["content"]
    assert "<conversation>" in follow and "what are my options?" in follow
    chat.reset()
    assert chat.history == []


def test_rules_chat_not_ready_without_chunks(tmp_path, monkeypatch):
    import ai_caddie.config as config

    settings = Settings(rules=RulesSettings(edition="none"), models={})
    monkeypatch.setattr(config, "PROCESSED_DIR", tmp_path)  # no chunks file there
    st = RulesChat(FakeModel(), service=RulesService(settings)).status()
    assert not st["ready"] and "caddie rules ingest" in st["error"]


# ---- UI route ----


class EchoRules:
    name = "rules-echo"

    def __init__(self, ready=True):
        self.ready, self.seen = ready, []

    def status(self):
        return {"name": self.name, "ready": self.ready, "edition": "2023", "chunks": 1,
                **({} if self.ready else {"error": "run `uv run caddie rules ingest`"})}

    def reset(self):
        self.seen.clear()

    def ask(self, text, context, hole=None, ball=None, competition=False):
        self.seen.append((text, hole, ball, competition))
        return type("R", (), {"to_json": lambda s: {"answer": {"answer": "ok"}, "sources": []}})()


def test_rules_route(ctx):  # noqa: F811
    rules = EchoRules()
    app = App(ctx, None, rules=rules)
    assert app.handle("GET", "/api/course", {})[1]["rules"]["name"] == "rules-echo"
    ball = {"lat": 40.417, "lon": -111.752}
    status, r = app.handle("POST", "/api/rules", {"message": "can I ground my club?", "hole": "1", "ball": ball})
    assert status == 200 and r["answer"]["answer"] == "ok" and rules.seen[-1] == ("can I ground my club?", "1", ball, False)
    app.set_modes(competition=True)  # the Rules are public information, not advice: still on
    assert app.handle("POST", "/api/rules", {"message": "can I ground my club?"})[0] == 200 and rules.seen[-1][3]
    assert app.handle("POST", "/api/rules", {"message": "?"})[0] == 400
    assert app.handle("POST", "/api/rules", {"reset": True}) == (200, {"ok": True}) and rules.seen == []
    assert App(ctx, None).handle("POST", "/api/rules", {"message": "a question"})[0] == 503
    assert App(ctx, None).handle("GET", "/api/course", {})[1]["rules"] is None
    status, r = App(ctx, None, rules=EchoRules(ready=False)).handle("POST", "/api/rules", {"message": "a question"})
    assert status == 503 and "ingest" in r["error"]


# ---- PDF: the Rule book's sidebar openers ----


def test_rule_opener_sidebar_becomes_a_heading():
    rows = [(0.1, Line(text="RULE", page=9, bold=True, size=14)),
            (0.2, Line(text="17.1 Options for Ball in Penalty Area", page=9, bold=True, size=12)),
            (0.8, Line(text="Penalty Areas", page=9, size=20)),
            (0.9, Line(text="17", page=9, bold=True, size=36))]
    out = merge_rule_opener(rows)
    assert [ln.text for _, ln in out] == ["Rule 17 – Penalty Areas", "17.1 Options for Ball in Penalty Area"]
    assert out[0][1].bold
    plain = [(0.1, Line(text="Rule 17 – Penalty Areas", page=9, bold=True, size=12))]
    assert merge_rule_opener(plain) == plain


# ---- the sequential caddie hands Rules questions to the Rules official ----


def test_pipeline_routes_rules_questions(ctx, chunks, retrieval_settings):  # noqa: F811
    from ai_caddie.caddie.pipeline import CaddiePipeline

    from .test_pipeline import Scripted, q

    rules_model = FakeModel(_answer("17.1d"), _answer("17.1d"))
    rules = RulesChat(rules_model, service=_service(chunks, retrieval_settings))
    m = Scripted(intake=[q(intent="rules", hole="1"), q(intent="other")])
    p = CaddiePipeline(ctx, m, rules=rules, competition=True)  # still answered in competition mode
    water = _latlon(ctx, _inside(ctx, "1", "water"))
    r = p.ask("what are my options?", ball=water, hole="1")
    assert r.error is None and r.rules is not None and r.rules.lie["area"] == "penalty area"
    assert [s.name for s in r.stages] == ["intake", "resolve", "rules official"]
    assert r.stages[-1].detail["cited"] and r.tool_outputs == [] and r.decision is None
    assert "You may not touch the sand" in r.text and "Rules: 17.1d" in r.text
    assert "<situation>" in rules_model.seen[0]["messages"][0]["content"]
    assert p.state.lat is None  # a Rules question doesn't move the ball

    # a short follow-up the intake reads as "other" stays with the Rules official
    r = p.ask("they're red stakes")
    assert r.rules is not None and "Rules question" in m.seen[-1][1]
    assert "<conversation>" in rules_model.seen[1]["messages"][0]["content"]


def test_pipeline_rules_off_or_not_ingested(ctx, tmp_path, monkeypatch):  # noqa: F811
    import ai_caddie.config as config
    from ai_caddie.caddie.pipeline import CaddiePipeline

    from .test_pipeline import Scripted, q

    m = Scripted(intake=[q(intent="rules"), q(intent="rules")])
    assert "--rules-model none" in CaddiePipeline(ctx, m).ask("can I move this rake?").text
    monkeypatch.setattr(config, "PROCESSED_DIR", tmp_path)
    not_ready = RulesChat(FakeModel(), service=RulesService(Settings(rules=RulesSettings(edition="x"), models={})))
    assert "caddie rules ingest" in CaddiePipeline(ctx, m, rules=not_ready).ask("can I move this rake?").text


def test_caddie_chat_returns_the_rules_reply(ctx, chunks, retrieval_settings):  # noqa: F811
    from ai_caddie.caddie.ui.server import PipelineChat

    from .test_pipeline import Scripted, q

    chat = PipelineChat(ctx, Scripted(intake=[q(intent="rules", hole="1")]))
    rules = RulesChat(FakeModel(_answer("17.1d")), service=_service(chunks, retrieval_settings))
    app = App(ctx, chat, rules=rules)
    assert chat.pipeline.rules is rules
    water = _latlon(ctx, _inside(ctx, "1", "water"))
    status, r = app.handle("POST", "/api/chat", {"message": "what are my options?", "hole": "1", "ball": water})
    assert status == 200, r
    assert r["rules"]["answer"]["citations"][0]["id"] == "17.1d" and r["rules"]["lie"]["area"] == "penalty area"
