"""Compare caddie designs on the same scenarios.

    uv run python -m ai_caddie.caddie.compare                                  # qwen3:8b, all three designs
    uv run python -m ai_caddie.caddie.compare --model ollama:qwen2.5:14b --no-think
    uv run python -m ai_caddie.caddie.compare --model anthropic:claude-opus-5-5 --approaches single,pipeline-3
    uv run python -m ai_caddie.caddie.compare --model claude-code               # Claude on your subscription
    uv run python -m ai_caddie.caddie.compare --only approach-4-left,no-hole --repeat 3

    source .env && uv run python -m ai_caddie.caddie.compare --only approach-4-left,no-hole --label smoke
                                                                  # traced in LangSmith, titled "smoke · <design> · <scenario>"

    uv run python -m ai_caddie.caddie.compare --rescore evals/reports/compare-....json   # after a scorer change

Writes evals/reports/compare-<model>-<time>.md (summary table + every reply) and .json (full turns).
"""
from __future__ import annotations

import argparse
import os
import json
import re
import time
from pathlib import Path


def main(argv: list[str] | None = None) -> None:
    from ..agent.cli import load_context
    from ..llm import make_model
    from ..tracing import DEFAULT_PROJECT, enabled, flush
    from .harness import (
        approaches,
        load_spec,
        report_markdown,
        rescore,
        run_comparison,
        summarize,
    )

    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--scenarios", default="data/eval/caddie_compare.yaml")
    ap.add_argument("--model", default="ollama:qwen3:8b")
    ap.add_argument("--approaches", default="single,pipeline-2,pipeline-3")
    ap.add_argument("--only", help="comma-separated scenario ids")
    ap.add_argument("--repeat", type=int, default=1)
    ap.add_argument("--num-ctx", type=int, default=16384, help="Ollama context window")
    ap.add_argument("--no-think", action="store_true", help="turn off a local thinking model's reasoning")
    ap.add_argument("--effort", help="Claude effort (default: medium on the API, the account default on claude-code)")
    ap.add_argument("--out", default="evals/reports")
    ap.add_argument("--label", help="LangSmith trace title prefix and tag (tracing: LANGSMITH_TRACING=true + API key)")
    ap.add_argument("--project", default=DEFAULT_PROJECT,
                    help="LangSmith project for the traces")
    ap.add_argument("--rescore", metavar="JSON", help="re-score a saved run with the current scorer (no model calls)")
    args = ap.parse_args(argv)

    spec = load_spec(args.scenarios)
    if spec.get("weather"):  # the Claude Code single agent runs the tools as separate commands: same weather
        os.environ["CADDIE_FIXED_WEATHER"] = str(Path(args.scenarios).resolve())
    if args.rescore:
        path = Path(args.rescore)
        saved = json.loads(path.read_text())
        rows = rescore(load_context(spec.get("config", "data/caddie.yaml")), spec, saved["rows"])
        summary = summarize(rows)
        path.write_text(json.dumps({"meta": saved["meta"], "summary": summary, "rows": rows}, indent=1, default=str))
        Path(str(path).removesuffix(".json") + ".md").write_text(report_markdown(saved["meta"], summary, rows))
        print(report_markdown(saved["meta"], summary, []))
        return
    model = make_model(args.model, num_ctx=args.num_ctx, think=False if args.no_think else None, effort=args.effort)
    ctx = load_context(spec.get("config", "data/caddie.yaml"))
    runs = approaches(model, [a.strip() for a in args.approaches.split(",")])
    only = [s.strip() for s in args.only.split(",")] if args.only else None
    if enabled():
        print(f"LangSmith tracing on: project {args.project!r}")
    rows = run_comparison(ctx, spec, runs, repeat=args.repeat, only=only, model_name=model.name, label=args.label,
                          project=args.project)
    flush()
    summary = summarize(rows)
    n_sc = len({r["scenario"] for r in rows})
    meta = {"model": model.name, "when": time.strftime("%Y-%m-%d %H:%M"), "scenarios": n_sc,
            "turns": len(rows) // max(1, len(runs)), "num_ctx": args.num_ctx,
            "think": "off" if args.no_think else "model default", "approaches": [r.name for r in runs]}
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    stem = out / f"compare-{re.sub(r'[^A-Za-z0-9.-]+', '_', model.name)}-{time.strftime('%Y%m%d-%H%M')}"
    Path(f"{stem}.md").write_text(report_markdown(meta, summary, rows))
    Path(f"{stem}.json").write_text(json.dumps({"meta": meta, "summary": summary, "rows": rows}, indent=1,
                                                    default=str))
    print(f"\n{report_markdown(meta, summary, [])}\nWrote {stem}.md and .json")


if __name__ == "__main__":
    main()
