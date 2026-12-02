"""`caddie` command-line interface."""

from __future__ import annotations

import json
import os
import shutil

import typer
from rich.console import Console
from rich.markdown import Markdown
from rich.panel import Panel
from rich.table import Table

from ai_caddie.config import RAW_DIR, get_settings
from ai_caddie.llm.base import LLMError
from ai_caddie.llm.router import ModelRouter, parse_model_override

app = typer.Typer(help="AI caddie: Rules of Golf assistant (and, later, shot strategy).",
                  no_args_is_help=True)
rules_app = typer.Typer(help="Rules of Golf assistant (RAG).", no_args_is_help=True)
app.add_typer(rules_app, name="rules")
console = Console()


def _fail(msg: str) -> None:
    console.print(f"[red]Error:[/red] {msg}")
    raise typer.Exit(1)


@rules_app.command()
def ingest(index: bool = typer.Option(True, help="Also build the dense index afterwards.")):
    """Parse data/raw/ documents into chunks (and build the search index)."""
    from ai_caddie.rules.ingest.pipeline import MissingSourceError
    from ai_caddie.rules.ingest.pipeline import ingest as run_ingest

    settings = get_settings()
    try:
        chunks, report = run_ingest(settings)
    except MissingSourceError as e:
        _fail(str(e))
    t = Table(title=f"Ingested {len(chunks)} chunks → {settings.chunks_path.name}")
    t.add_column("Type")
    t.add_column("Chunks", justify="right")
    for k, v in sorted(report.counts.items()):
        t.add_row(k, str(v))
    console.print(t)
    if report.missing_rules:
        console.print(f"[yellow]Missing Rules:[/yellow] {report.missing_rules}")
    if report.rules_without_sections:
        console.print(f"[yellow]Rules with no sections detected:[/yellow] "
                      f"{report.rules_without_sections}")
    console.print(f"Cross-references: {report.cross_refs_total} "
                  f"({len(report.cross_refs_unresolved)} unresolved)")
    for w in report.warnings:
        console.print(f"[yellow]Warning:[/yellow] {w}")
    if index:
        build_index()


@rules_app.command("index")
def build_index():
    """Embed chunks with the local embedding model and store them in Chroma."""
    from ai_caddie.rules.index import build_dense
    from ai_caddie.rules.ingest.pipeline import load_chunks

    settings = get_settings()
    try:
        chunks = load_chunks(settings.chunks_path)
        embedder = ModelRouter(settings).embedder()
        with console.status(f"Embedding {len(chunks)} chunks with {embedder.model}…"):
            build_dense(settings, chunks, embedder)
    except (FileNotFoundError, LLMError) as e:
        _fail(str(e))
    console.print(f"[green]Dense index built[/green] ({len(chunks)} chunks).")


@rules_app.command()
def inspect(rule_id: str = typer.Argument(None, help="e.g. 17.1d or def:penalty-area")):
    """Show parsed corpus structure, or one section's text. Use this to check parsing."""
    from ai_caddie.rules import ids
    from ai_caddie.rules.ingest.pipeline import load_chunks

    try:
        chunks = load_chunks(get_settings().chunks_path)
    except FileNotFoundError as e:
        _fail(str(e))
    if rule_id:
        rid = ids.normalize(rule_id)
        found = [c for c in chunks if ids.is_descendant_or_self(c.node_id, rid)]
        if not found:
            _fail(f"No chunks for {rid}.")
        for c in found:
            console.print(Panel(c.text, title=f"{c.id} — {c.title}", subtitle=c.breadcrumb))
        return
    t = Table(title="Parsed corpus")
    for col in ("ID", "Type", "Title", "Chars", "Page"):
        t.add_column(col)
    for c in chunks:
        t.add_row(c.id, c.type, c.title[:60], str(len(c.text)), str(c.page or ""))
    console.print(t)


@rules_app.command()
def ask(
    question: str,
    retrieval: str = typer.Option("hybrid", help="hybrid | dense | bm25"),
    model: str = typer.Option(None, help="Override, e.g. ollama:qwen2.5:14b"),
    local: bool = typer.Option(False, "--local", help="Answer with the local model "
                               "(rules_answer_local in config/models.yaml)."),
    sources: bool = typer.Option(False, "--sources", help="Show retrieved sources."),
    as_json: bool = typer.Option(False, "--json", help="Print raw JSON."),
):
    """Ask a Rules of Golf question."""
    from ai_caddie.rules.service import RulesService

    svc = RulesService()
    try:
        override = parse_model_override(model) if model else (
            svc.router.spec("rules_answer_local") if local else None)
        with console.status("Looking up the Rules…"):
            result = svc.ask(question, mode=retrieval, model=override)  # type: ignore[arg-type]
    except (ValueError, FileNotFoundError, LLMError) as e:
        _fail(str(e))
    a = result.answer
    if as_json:
        console.print_json(json.dumps({"answer": a.model_dump(),
                                       "sources": [h.chunk.id for h in result.retrieval.hits]}))
        return
    body = [a.answer]
    for o in a.options:
        body.append(f"- **{o.name}** ({o.penalty}): {o.procedure} "
                    f"_[{', '.join(o.citations)}]_")
    if a.penalty:
        body.append(f"\n**Penalty:** {a.penalty}")
    if a.caveats:
        body.append("\n**Caveats:**\n" + "\n".join(f"- {c}" for c in a.caveats))
    if a.clarifying_question:
        body.append(f"\n**To be sure:** {a.clarifying_question}")
    cites = ", ".join(dict.fromkeys(c.id for c in a.citations))
    console.print(Panel(Markdown("\n".join(body)),
                        title=f"Rules answer ({a.confidence} confidence)",
                        subtitle=f"Cites: {cites or 'none'} · {result.calls[-1].model}"))
    if result.invalid_citations:
        console.print(f"[yellow]Dropped unsupported citations:[/yellow] "
                      f"{result.invalid_citations}")
    if sources:
        t = Table(title="Retrieved sources")
        for col in ("ID", "Title", "Score", "Via"):
            t.add_column(col)
        for h in result.retrieval.hits:
            t.add_row(h.chunk.id, h.chunk.title[:60], f"{h.score:.4f}", ",".join(h.via))
        console.print(t)


@rules_app.command("eval")
def run_eval(
    retrieval: str = typer.Option("hybrid", help="Comma list: dense,bm25,hybrid"),
    models: str = typer.Option("rules_answer", help="Comma list of task names from "
                               "models.yaml or provider:model overrides."),
    retrieval_only: bool = typer.Option(False, "--retrieval-only",
                                        help="Score retrieval only (no answer-model cost)."),
    judge: bool = typer.Option(True, help="Score key facts with the judge model."),
    limit: int = typer.Option(0, help="Only the first N questions (0 = all)."),
    tag: str = typer.Option(None, help="Only questions with this tag."),
):
    """Score the assistant against data/eval/rules_gold.jsonl."""
    from ai_caddie.evals.rules_eval import run

    try:
        path = run(retrieval_modes=retrieval.split(","), model_names=models.split(","),
                   retrieval_only=retrieval_only, use_judge=judge, limit=limit, tag=tag,
                   console=console)
    except (FileNotFoundError, LLMError) as e:
        _fail(str(e))
    console.print(f"[green]Report written:[/green] {path}")


@app.command()
def doctor():
    """Check API keys, Ollama models, source documents and indexes."""
    import ollama

    settings = get_settings()
    ok = True

    def row(good: bool, label: str, hint: str = "") -> None:
        nonlocal ok
        ok &= good
        mark = "[green]✓[/green]" if good else "[red]✗[/red]"
        console.print(f"{mark} {label}" + (f"  [dim]→ {hint}[/dim]" if hint and not good else ""))

    has_key = bool(os.environ.get("ANTHROPIC_API_KEY")) or bool(
        os.environ.get("ANTHROPIC_AUTH_TOKEN"))
    if not has_key and shutil.which("ant"):
        has_key = os.system("ant auth status >/dev/null 2>&1") == 0
    row(has_key, "Claude credentials", "add ANTHROPIC_API_KEY to .env or run `ant auth login`")
    try:
        names = {m.model for m in ollama.Client(
            host=os.environ.get("OLLAMA_HOST", "http://localhost:11434")).list().models}
        row(True, "Ollama running")
        wanted = {s.model for s in settings.models.values() if s.provider == "ollama"}
        for w in sorted(wanted):
            present = w in names or f"{w}:latest" in names
            row(present, f"Ollama model {w}", f"ollama pull {w}")
    except Exception:  # noqa: BLE001
        row(False, "Ollama running", "install from ollama.com and run `ollama serve`")
    for src in settings.rules.sources:
        row((RAW_DIR / src.file).exists(), f"Source document data/raw/{src.file}",
            "download it (see README → Setup checklist)")
    row(settings.chunks_path.exists(), "Chunks parsed", "uv run caddie rules ingest")
    meta = settings.chroma_dir / f"{settings.collection_name}.json"
    row(meta.exists(), "Dense index built", "uv run caddie rules index")
    raise typer.Exit(0 if ok else 1)


@app.command()
def serve(host: str = "127.0.0.1", port: int = 8000, reload: bool = False):
    """Run the REST API."""
    import uvicorn

    uvicorn.run("ai_caddie.api.main:app", host=host, port=port, reload=reload)


player_app = typer.Typer(help="Player profile: clubs, carries and dispersion.", no_args_is_help=True)
app.add_typer(player_app, name="player")


@player_app.command("import")
def player_import(
    session: str = typer.Argument(..., help="Launch-monitor / simulator export (CSV): TrackMan, Garmin R10, Rapsodo..."),
    out: str = typer.Option(..., "--out", "-o", help="Profile YAML to write, e.g. data/players/me.yaml"),
    elevation_m: float = typer.Option(..., help="Elevation the shots were hit at, or the simulator's normalized "
                                                "elevation (0 for sea level)."),
    temp_c: float = typer.Option(..., help="Air temperature then (or the simulator's setting), Celsius."),
    where: str = typer.Option(None, help='Where the numbers come from, e.g. "TrackMan, Cedar Hills range".'),
    into: str = typer.Option(None, help="Existing profile to update: keeps its tee set, home course and any "
                                        "clubs not in the session."),
    name: str = typer.Option(None, help="Player name (default: from --into, else 'me')."),
    distance_units: str = typer.Option(None, help="yd or m, if the file doesn't say."),
    height_units: str = typer.Option(None, help="ft, yd or m for apex height, if the file doesn't say."),
    left_positive: bool = typer.Option(False, help="Signed side numbers in the file use + for LEFT."),
    min_shots: int = typer.Option(3, help="Fewest good shots for a club to be imported."),
    min_dispersion_shots: int = typer.Option(8, help="Fewest shots for carry/side spread and bias."),
    overwrite: bool = typer.Option(False, help="Replace --out if it exists (its comments are lost)."),
):
    """Build profile clubs from a session export: median carry, total, apex, angles, spin and dispersion."""
    from pathlib import Path

    from ai_caddie.caddie.player import CarryReference, PlayerProfile
    from ai_caddie.caddie.player.importer import (
        SessionImportError,
        build_profile,
        import_session,
        profile_yaml,
    )

    if distance_units not in (None, "yd", "m"):
        _fail("--distance-units must be yd or m")
    if height_units not in (None, "ft", "yd", "m"):
        _fail("--height-units must be ft, yd or m")
    if Path(out).exists() and not overwrite:
        _fail(f"{out} exists; pass --overwrite to replace it (comments in it are lost), or write elsewhere")
    try:
        s = import_session(session, distance_units=distance_units, height_units=height_units,  # type: ignore[arg-type]
                           left_positive=left_positive, min_shots=min_shots, min_dispersion_shots=min_dispersion_shots)
    except (OSError, SessionImportError) as e:
        _fail(str(e))
    base = PlayerProfile.from_yaml(into) if into else None
    measured = CarryReference(description=where, elevation_m=elevation_m, temperature_c=temp_c)
    profile, notes = build_profile(s, measured, base=base, name=name)
    Path(out).parent.mkdir(parents=True, exist_ok=True)
    Path(out).write_text(profile_yaml(profile, s))

    console.print(f"[bold]{s.source}[/bold]: columns {', '.join(f'{k}={v!r}' for k, v in s.columns.items())}")
    console.print("units: " + ", ".join(f"{k} {v}" for k, v in s.units.items())
                  + (f"; {s.skipped_rows} rows skipped (putter, summary or no carry)" if s.skipped_rows else ""))
    t = Table("Club", "Shots", "Carry", "Total", "Apex ft", "Land", "Carry SD", "Side SD", "Bias")
    f = lambda v, spec=".0f": "-" if v is None else format(v, spec)  # noqa: E731
    for st in s.clubs:
        t.add_row(st.name, f"{st.shots}" + (f" (-{st.dropped})" if st.dropped else ""), f(st.carry), f(st.total),
                  f(st.apex_ft), f(st.land_angle), f(st.carry_sd, ".1f"), f(st.side_sd, ".1f"), f(st.side_bias, "+.1f"))
    console.print(t)
    for n in s.notes + notes + profile.warnings():
        console.print(f"  [yellow]![/yellow] {n}")
    console.print(f"Wrote {out}. Check it with: uv run python -m ai_caddie.caddie.player {out}")


if __name__ == "__main__":
    app()
