"""Sanity checks on the parsed corpus, printed by `caddie rules ingest`."""

from __future__ import annotations

from collections import Counter

from pydantic import BaseModel

from ai_caddie.rules import ids
from ai_caddie.rules.models import Chunk


class IngestReport(BaseModel):
    counts: dict[str, int]
    missing_rules: list[int]
    rules_without_sections: list[int]
    cross_refs_total: int
    cross_refs_unresolved: list[str]
    warnings: list[str]

    @property
    def ok(self) -> bool:
        return not self.missing_rules and self.counts.get("rule", 0) > 0


def validate(chunks: list[Chunk]) -> IngestReport:
    counts = Counter(c.type for c in chunks)
    node_ids = {c.node_id for c in chunks}
    rules_present = {c.rule_number for c in chunks if c.type == "rule" and c.rule_number}
    missing = [n for n in range(1, 26) if n not in rules_present]
    no_sections = [
        n for n in sorted(rules_present)
        if not any(c.rule_number == n and "." in c.node_id for c in chunks if c.type == "rule")
    ]
    refs = {r for c in chunks for r in c.cross_refs}
    unresolved = sorted(r for r in refs if ids.resolve(r, node_ids) is None)
    warnings = []
    if counts.get("definition", 0) < 40:
        warnings.append(f"Only {counts.get('definition', 0)} definitions found (expected ~70).")
    if counts.get("interpretation", 0) == 0:
        warnings.append("No Official Interpretations found; add the Official Guide to "
                        "data/raw/ and config/settings.yaml.")
    if refs and len(unresolved) / len(refs) > 0.05:
        warnings.append(f"{len(unresolved)} of {len(refs)} cross-references don't resolve; "
                        "some sections may not have been detected.")
    return IngestReport(
        counts=dict(counts),
        missing_rules=missing,
        rules_without_sections=no_sections,
        cross_refs_total=len(refs),
        cross_refs_unresolved=unresolved,
        warnings=warnings,
    )
