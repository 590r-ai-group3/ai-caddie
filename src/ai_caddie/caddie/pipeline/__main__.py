"""Talk to the sequential caddie.

    uv run python -m ai_caddie.caddie.pipeline                          # qwen3:8b on Ollama, 3 agents
    uv run python -m ai_caddie.caddie.pipeline --model anthropic:claude-opus-5-5 --merged --explain

Course and player come from data/caddie.yaml (--config for another course).
Commands: /trace (last run's stages), /reset, /quit.

--approve: the strategist's plan is shown first; answer "yes", "safer", a club ("6 iron") or "no".
--competition: Rule 4.3 mode, distances, forecast and bag only.
Before each shot decision the strategist (or advisor) may check another club or a safer target with tools
(Ollama or the API; claude-code skips that step).
--rules-model: who answers Rules questions (auto, config, a model spec, or none); see caddie/rules_chat.py.
"""
from __future__ import annotations

import argparse


def main(argv: list[str] | None = None) -> None:
    from ..agent.cli import load_context
    from ..llm import make_model
    from .runner import CaddiePipeline, dumps

    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--config", default="data/caddie.yaml")
    ap.add_argument("--model", default="ollama:qwen3:8b", help="model for every agent (ollama:NAME or anthropic:NAME)")
    ap.add_argument("--intake-model", help="override the intake agent's model")
    ap.add_argument("--merged", action="store_true", help="two agents: one advisor decides and writes")
    ap.add_argument("--num-ctx", type=int, default=16384)
    ap.add_argument("--no-think", action="store_true", help="turn off a local thinking model's reasoning")
    ap.add_argument("--explain", action="store_true", help="print the trace after every reply")
    ap.add_argument("--approve", action="store_true", help="approve the strategist's plan before the caddie answers")
    ap.add_argument("--competition", action="store_true", help="Rule 4.3: distances, forecast and bag only")
    ap.add_argument("--rules-model", default="auto", help="Rules official: auto, config, a model spec, or none")
    args = ap.parse_args(argv)

    kw = {"num_ctx": args.num_ctx, "think": False if args.no_think else None}
    model = make_model(args.model, **kw)
    intake = make_model(args.intake_model, **kw) if args.intake_model else model
    ctx = load_context(args.config)
    caddie = CaddiePipeline(ctx, intake, model, split=not args.merged, approve_plan=args.approve,
                            competition=args.competition)
    if args.rules_model != "none":
        from ..rules_chat import make_rules_chat

        caddie.rules = make_rules_chat(args.rules_model, think=kw["think"])
    print(f"Caddie ({caddie.name}, {model.name}) ready: {ctx.course.name}. /quit to stop.")
    last = None
    while True:
        try:
            text = input("\nyou> ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            break
        if not text:
            continue
        if text in {"/quit", "/q", "/exit"}:
            break
        if text == "/reset":
            caddie.reset()
            continue
        if text == "/trace":
            print(dumps(last) if last else "(nothing yet)")
            continue
        last = caddie.ask(text)
        print(f"\ncaddie> {last.text}")
        if args.explain:
            print(dumps(last))


if __name__ == "__main__":
    main()
