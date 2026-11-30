"""Nodes -> retrieval chunks with metadata (breadcrumb, defined terms, cross-refs)."""

from __future__ import annotations

import re

from ai_caddie.rules import ids
from ai_caddie.rules.ingest.structure import Node
from ai_caddie.rules.models import Chunk


def _term_key(term: str) -> str:
    t = re.sub(r"[^a-z ]", "", term.lower()).strip()
    return re.sub(r"s$", "", t)


def _breadcrumb(node: Node, by_id: dict[str, Node]) -> str:
    chain = [node.id, *ids.ancestors(node.id)] if node.type != "definition" else [node.id]
    parts = []
    for nid in reversed(chain):
        n = by_id.get(nid)
        if nid.startswith("def:"):
            parts.append(f"Definition: {n.title if n else nid}")
        elif nid.startswith("interp:"):
            parts.append(f"Interpretation {nid.removeprefix('interp:')}")
        elif ids.parent(nid) is None:
            parts.append(f"Rule {nid}" + (f" ({n.title})" if n and n.title else ""))
        else:
            parts.append(nid)
    return " > ".join(parts)


def _split(text: str, max_chars: int) -> list[str]:
    if len(text) <= max_chars:
        return [text]
    paras: list[str] = []
    for para in text.split("\n\n"):
        # an oversized paragraph is split at sentence boundaries
        paras.extend(re.split(r"(?<=[.;:])\s+", para) if len(para) > max_chars else [para])
    parts, cur = [], ""
    for para in paras:
        if cur and len(cur) + len(para) > max_chars:
            parts.append(cur)
            cur = para
        else:
            cur = f"{cur}\n\n{para}" if cur else para
    if cur:
        parts.append(cur)
    return parts


def build_chunks(nodes: list[Node], edition: str, max_chars: int = 2400) -> list[Chunk]:
    by_id = {n.id: n for n in nodes}
    defs = {_term_key(n.title): n.id for n in nodes if n.type == "definition"}
    multiword = {k: v for k, v in defs.items() if " " in k}
    chunks: list[Chunk] = []
    for node in nodes:
        text = node.text.strip()
        if not text:
            continue
        terms: list[str] = []
        for t in node.italic_terms:
            d = defs.get(_term_key(t))
            if d and d not in terms and d != node.id:
                terms.append(d)
        low = text.lower()
        for key, d in multiword.items():   # catches terms when italics weren't preserved
            if d not in terms and d != node.id and re.search(rf"\b{re.escape(key)}s?\b", low):
                terms.append(d)
        refs = [r for r in ids.find_refs(text) if r != node.id]
        crumb = _breadcrumb(node, by_id)
        pieces = _split(text, max_chars)
        for i, piece in enumerate(pieces):
            chunks.append(
                Chunk(
                    id=node.id if i == 0 else f"{node.id}#{i + 1}",
                    node_id=node.id,
                    type=node.type,
                    rule_number=ids.rule_number(node.id),
                    title=node.title or (by_id[node.id].title if node.id in by_id else ""),
                    parent_id=node.parent_id,
                    breadcrumb=crumb,
                    text=piece,
                    defined_terms=terms,
                    cross_refs=refs,
                    page=node.page,
                    edition=edition,
                    source=node.source,
                )
            )
    return chunks
