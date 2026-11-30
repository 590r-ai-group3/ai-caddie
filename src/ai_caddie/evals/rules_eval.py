"""Accuracy eval for the Rules assistant.

Metrics per (retrieval mode × answer model):
  recall@k            expected IDs found among the top-k retrieved chunks
  context recall      expected IDs present anywhere in the context sent to the model
  citation precision  cited IDs that match an expected ID (strict: extra cites count against)
  citation recall     expected IDs that were cited (citing a parent counts 0.5)
  key-fact accuracy   judge-scored: share of key facts stated correctly
  contradictions      key facts the answer contradicts
  abstention          out-of-scope questions correctly declined
"""

from __future__ import annotations

import json
import statistics
from datetime import datetime
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, Field
from rich.console import Console
from rich.progress import track
from rich.table import Table

from ai_caddie.config import EVAL_DIR, REPORTS_DIR, Settings, get_settings
from ai_caddie.llm.base import ChatMessage, LLMClient, LLMError, LLMResponse
from ai_caddie.llm.router import parse_model_override
from ai_caddie.rules import ids
from ai_caddie.rules.answer import answer_question
from ai_caddie.rules.service import RulesService

GOLD_PATH = EVAL_DIR / "rules_gold.jsonl"


class GoldItem(BaseModel):
    id: str
    question: str
    expected_ids: list[str] = Field(default_factory=list)
    key_facts: list[str] = Field(default_factory=list)
    tags: list[str] = Field(default_factory=list)
    out_of_scope: bool = False


class FactVerdict(BaseModel):
    fact: str
    verdict: Literal["correct", "missing", "contradicted"]


class Judgement(BaseModel):
    facts: list[FactVerdict]
    notes: str = Field(description="One sentence on any serious error, or empty.")


JUDGE_SYSTEM = (
    "You grade answers from a Rules of Golf assistant. For each key fact, decide whether "
    "the answer states it correctly ('correct'), omits it ('missing'), or says something "
    "that contradicts it ('contradicted'). Paraphrases count as correct. Judge only "
    "against the key facts given; do not use outside knowledge to add new requirements."
)


def load_gold(path: Path = GOLD_PATH) -> list[GoldItem]:
    return [GoldItem.model_validate_json(x) for x in path.read_text().splitlines() if x.strip()]


# -- scoring helpers (pure, unit-tested) ------------------------------------------------
def match_score(cited: str, expected: str) -> float:
    """1.0 if cited is the expected ID or more specific; 0.5 if it is an ancestor."""
    c, e = ids.normalize(cited), ids.normalize(expected)
    if ids.is_descendant_or_self(c, e):
        return 1.0
    if ids.is_descendant_or_self(e, c) and ids.parent(c) is not None:
        return 0.5   # e.g. cited 17.1 for expected 17.1d; a bare Rule number earns nothing
    return 0.0


def retrieval_recall(expected: list[str], retrieved_nodes: list[str],
                     corpus_ids: set[str]) -> tuple[float, list[str]]:
    """Share of expected IDs covered by retrieved chunks (at corpus granularity)."""
    if not expected:
        return 1.0, []
    missing = []
    hits = 0
    for e in expected:
        target = ids.resolve(e, corpus_ids)
        if target and any(ids.is_descendant_or_self(r, target) for r in retrieved_nodes):
            hits += 1
        else:
            missing.append(e)
    return hits / len(expected), missing


def citation_scores(cited: list[str], expected: list[str]) -> tuple[float, float]:
    if not expected:
        return (1.0 if not cited else 0.0), 1.0
    recall = statistics.mean(max((match_score(c, e) for c in cited), default=0.0)
                             for e in expected)
    precision = (statistics.mean(max(match_score(c, e) for e in expected) for c in cited)
                 if cited else 0.0)
    return precision, recall


def cost_usd(calls: list[LLMResponse], settings: Settings) -> float:
    total = 0.0
    for c in calls:
        price = next((p for m, p in settings.pricing.items() if c.model.startswith(m)), None)
        if price:
            total += c.input_tokens / 1e6 * price["input"] + c.output_tokens / 1e6 * price["output"]
    return total


# -- runner -------------------------------------------------------------------------------
def _client(svc: RulesService, name: str) -> tuple[str, LLMClient]:
    if name in svc.settings.models:
        spec = svc.router.spec(name)
        return f"{spec.provider}:{spec.model}", svc.router.for_task(name)
    spec = parse_model_override(name)
    return name, svc.router.for_task("rules_answer", spec)


def judge(client: LLMClient, item: GoldItem, answer_json: str) -> tuple[Judgement,
                                                                         LLMResponse]:
    facts = "\n".join(f"- {f}" for f in item.key_facts)
    prompt = (f"<question>{item.question}</question>\n<key_facts>\n{facts}\n</key_facts>\n"
              f"<answer>{answer_json}</answer>")
    r = client.chat([ChatMessage(role="user", content=prompt)], system=JUDGE_SYSTEM,
                    response_model=Judgement, max_tokens=2000, task="eval_judge")
    return r.parsed, r


def run(retrieval_modes: list[str], model_names: list[str], retrieval_only: bool = False,
        use_judge: bool = True, limit: int = 0, tag: str | None = None,
        console: Console | None = None) -> Path:
    console = console or Console()
    settings = get_settings()
    svc = RulesService(settings)
    gold = load_gold()
    if tag:
        gold = [g for g in gold if tag in g.tags]
    if limit:
        gold = gold[:limit]
    corpus = svc.retriever.node_ids
    judge_client = svc.router.for_task("eval_judge") if use_judge and not retrieval_only \
        else None
    runs: list[dict] = []

    for mode in retrieval_modes:
        if mode != "bm25" and svc.dense is None:
            console.print(f"[yellow]Skipping {mode}: dense index not built.[/yellow]")
            continue
        retrievals = {}
        for g in track(gold, description=f"Retrieving ({mode})", console=console):
            retrievals[g.id] = svc.retriever.retrieve(g.question, mode=mode)  # type: ignore[arg-type]
        configs = [("retrieval-only", None)] if retrieval_only else \
            [_client(svc, m) for m in model_names]
        for label, client in configs:
            rows = []
            for g in track(gold, description=f"{mode} × {label}", console=console):
                r = retrievals[g.id]
                hit_nodes = [h.chunk.node_id for h in r.hits]
                rec, missing = retrieval_recall(g.expected_ids, hit_nodes, corpus)
                ctx_rec, _ = retrieval_recall(g.expected_ids, list(r.context_ids), corpus)
                row: dict = {"id": g.id, "tags": g.tags, "out_of_scope": g.out_of_scope,
                             "recall_at_k": rec, "context_recall": ctx_rec,
                             "missing_from_retrieval": missing, "retrieved": hit_nodes,
                             "unresolvable": [e for e in g.expected_ids
                                              if ids.resolve(e, corpus) is None]}
                if client is not None:
                    try:
                        res = answer_question(g.question, r, client, settings.rules.edition)
                    except LLMError as e:
                        row["error"] = str(e)
                        rows.append(row)
                        continue
                    a = res.answer
                    calls = list(res.calls)
                    prec, crec = citation_scores(res.cited_ids, g.expected_ids)
                    row.update(answerable=a.answerable, cited=res.cited_ids,
                               citation_precision=prec, citation_recall=crec,
                               invalid_citations=res.invalid_citations,
                               answer=a.model_dump())
                    if g.out_of_scope:
                        row["abstained_correctly"] = not a.answerable
                    elif judge_client is not None and g.key_facts:
                        try:
                            j, jr = judge(judge_client, g, a.model_dump_json())
                            calls.append(jr)
                            n = len(j.facts) or 1
                            row["key_fact_accuracy"] = sum(
                                f.verdict == "correct" for f in j.facts) / n
                            row["contradictions"] = sum(
                                f.verdict == "contradicted" for f in j.facts)
                            row["judge"] = j.model_dump()
                        except LLMError as e:
                            row["judge_error"] = str(e)
                    row["latency_ms"] = sum(c.latency_ms for c in res.calls)
                    row["cost_usd"] = cost_usd(calls, settings)
                rows.append(row)
            runs.append({"retrieval": mode, "model": label, "summary": summarize(rows),
                         "rows": rows})

    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    json_path = REPORTS_DIR / f"rules-{stamp}.json"
    json_path.write_text(json.dumps({"edition": settings.rules.edition, "n": len(gold),
                                     "runs": runs}, indent=2))
    md_path = json_path.with_suffix(".md")
    md_path.write_text(render_markdown(runs, len(gold), settings.rules.edition))
    print_summary(runs, console)
    return md_path


def _mean(rows: list[dict], key: str, pred=lambda r: True) -> float | None:
    vals = [r[key] for r in rows if key in r and pred(r)]
    return round(statistics.mean(vals), 3) if vals else None


def summarize(rows: list[dict]) -> dict:
    in_scope = lambda r: not r["out_of_scope"]  # noqa: E731
    oos = [r for r in rows if r["out_of_scope"] and "abstained_correctly" in r]
    false_abstain = [r for r in rows if not r["out_of_scope"] and r.get("answerable") is False]
    return {
        "recall_at_k": _mean(rows, "recall_at_k", in_scope),
        "context_recall": _mean(rows, "context_recall", in_scope),
        "citation_precision": _mean(rows, "citation_precision", in_scope),
        "citation_recall": _mean(rows, "citation_recall", in_scope),
        "key_fact_accuracy": _mean(rows, "key_fact_accuracy", in_scope),
        "contradictions": sum(r.get("contradictions", 0) for r in rows),
        "abstention_accuracy": (round(sum(r["abstained_correctly"] for r in oos) / len(oos), 3)
                                if oos else None),
        "false_abstentions": len(false_abstain),
        "errors": sum(1 for r in rows if "error" in r),
        "mean_latency_ms": _mean(rows, "latency_ms"),
        "total_cost_usd": round(sum(r.get("cost_usd", 0.0) for r in rows), 4),
    }


TARGETS = {"recall_at_k": 0.90, "citation_recall": 0.85, "key_fact_accuracy": 0.85}
COLUMNS = ["recall_at_k", "context_recall", "citation_precision", "citation_recall",
           "key_fact_accuracy", "contradictions", "abstention_accuracy", "false_abstentions",
           "mean_latency_ms", "total_cost_usd"]


SHORT = {"recall_at_k": "R@k", "context_recall": "ctx R", "citation_precision": "cite P",
         "citation_recall": "cite R", "key_fact_accuracy": "facts", "contradictions": "contra",
         "abstention_accuracy": "abstain", "false_abstentions": "false abst",
         "mean_latency_ms": "ms", "total_cost_usd": "$"}


def _fmt(v) -> str:
    return "–" if v is None else f"{v:.3f}" if isinstance(v, float) else str(v)


def print_summary(runs: list[dict], console: Console) -> None:
    t = Table(title="Rules eval")
    t.add_column("retrieval")
    t.add_column("model")
    for c in COLUMNS:
        t.add_column(SHORT[c], justify="right")
    for run_ in runs:
        s = run_["summary"]
        cells = []
        for c in COLUMNS:
            v = f"{s[c]:.0f}" if c == "mean_latency_ms" and s[c] else _fmt(s[c])
            if c in TARGETS and s[c] is not None:
                v = f"[green]{v}[/green]" if s[c] >= TARGETS[c] else f"[red]{v}[/red]"
            cells.append(v)
        t.add_row(run_["retrieval"], run_["model"], *cells)
    console.print(t)


def render_markdown(runs: list[dict], n: int, edition: str) -> str:
    lines = [f"# Rules eval — {datetime.now():%Y-%m-%d %H:%M}", "",
             f"{n} questions · {edition} Rules · targets: "
             + ", ".join(f"{k} ≥ {v}" for k, v in TARGETS.items()), "",
             "| retrieval | model | " + " | ".join(COLUMNS) + " |",
             "|---|---|" + "---|" * len(COLUMNS)]
    for r in runs:
        lines.append(f"| {r['retrieval']} | {r['model']} | "
                     + " | ".join(_fmt(r["summary"][c]) for c in COLUMNS) + " |")
    for r in runs:
        lines += ["", f"## Misses: {r['retrieval']} × {r['model']}", ""]
        misses = [x for x in r["rows"] if not x["out_of_scope"] and (
            x["recall_at_k"] < 1 or x.get("citation_recall", 1) < 1
            or x.get("key_fact_accuracy", 1) < 1 or "error" in x)]
        if not misses:
            lines.append("None.")
        for x in misses:
            bits = [f"recall {x['recall_at_k']:.2f}"]
            if x["missing_from_retrieval"]:
                bits.append(f"not retrieved: {', '.join(x['missing_from_retrieval'])}")
            if x["unresolvable"]:
                bits.append(f"not in corpus: {', '.join(x['unresolvable'])}")
            if "citation_recall" in x:
                bits.append(f"cited {', '.join(x['cited']) or 'nothing'}")
            if "key_fact_accuracy" in x:
                bits.append(f"facts {x['key_fact_accuracy']:.2f}")
                if x["judge"]["notes"]:
                    bits.append(x["judge"]["notes"])
            if "error" in x:
                bits.append(f"error: {x['error']}")
            lines.append(f"- **{x['id']}**: " + "; ".join(bits))
    return "\n".join(lines) + "\n"
