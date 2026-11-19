"""ingest: data/raw/* -> data/processed/chunks-<edition>.jsonl"""

from __future__ import annotations

from pathlib import Path

from ai_caddie.config import RAW_DIR, Settings
from ai_caddie.rules.ingest.chunk import build_chunks
from ai_caddie.rules.ingest.parse_pdf import parse_source
from ai_caddie.rules.ingest.structure import Node, build_nodes
from ai_caddie.rules.ingest.validate import IngestReport, validate
from ai_caddie.rules.models import Chunk


class MissingSourceError(FileNotFoundError):
    pass


def load_nodes(settings: Settings, raw_dir: Path = RAW_DIR) -> list[Node]:
    nodes: dict[str, Node] = {}
    found = 0
    for src in settings.rules.sources:
        path = raw_dir / src.file
        if not path.exists():
            continue
        found += 1
        for node in build_nodes(parse_source(path), src.kind, src.file):
            nodes.setdefault(node.id, node)   # first source wins on duplicate IDs
    if not found:
        names = ", ".join(s.file for s in settings.rules.sources)
        raise MissingSourceError(
            f"No source documents found in {raw_dir}. Expected: {names}. "
            "Download them from usga.org / randa.org (see README) or edit "
            "config/settings.yaml."
        )
    return list(nodes.values())


def ingest(settings: Settings, raw_dir: Path = RAW_DIR,
           out_path: Path | None = None) -> tuple[list[Chunk], IngestReport]:
    nodes = load_nodes(settings, raw_dir)
    chunks = build_chunks(nodes, settings.rules.edition, settings.rules.chunk_max_chars)
    out = out_path or settings.chunks_path
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("w") as f:
        for c in chunks:
            f.write(c.model_dump_json() + "\n")
    return chunks, validate(chunks)


def load_chunks(path: Path) -> list[Chunk]:
    if not path.exists():
        raise FileNotFoundError(f"{path} not found. Run `caddie rules ingest` first.")
    return [Chunk.model_validate_json(line) for line in path.read_text().splitlines() if line]
