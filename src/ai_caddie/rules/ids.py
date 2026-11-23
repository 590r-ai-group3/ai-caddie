"""Rule identifiers and their hierarchy.

Formats:
  rules            "17", "17.1", "17.1d", "17.1d(2)"
  interpretations  "interp:17.1d/2"   (parent: "17.1d")
  definitions      "def:penalty-area"
"""

from __future__ import annotations

import re
from collections.abc import Iterable

RULE_ID_RE = re.compile(r"^(\d{1,2})(?:\.(\d{1,2})(?:([a-z])(?:\((\d{1,2})\))?)?)?$")
# A rule reference inside free text, e.g. "Rule 16.1a(2)" or "see 17.1d".
RULE_REF_RE = re.compile(
    r"\b(?:Rules?\s+)(\d{1,2}(?:\.\d{1,2}(?:[a-z](?:\(\d{1,2}\))?)?)?)", re.IGNORECASE
)
BARE_REF_RE = re.compile(r"\b(\d{1,2}\.\d{1,2}(?:[a-z](?:\(\d{1,2}\))?)?)(?!\d)")
INTERP_REF_RE = re.compile(r"\b(\d{1,2}\.\d{1,2}[a-z]?(?:\(\d{1,2}\))?)/(\d{1,2})\b")


def slug(term: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", term.lower()).strip("-")


def def_id(term: str) -> str:
    return f"def:{slug(term)}"


def interp_id(rule: str, n: int | str) -> str:
    return f"interp:{rule}/{n}"


def is_rule_id(value: str) -> bool:
    return bool(RULE_ID_RE.match(value))


def normalize(value: str) -> str:
    """Normalise user/LLM-written IDs: 'Rule 17.1D' -> '17.1d', '17.1d/2' -> 'interp:17.1d/2'."""
    v = value.strip()
    v = re.sub(r"^(rule|r\.)\s*", "", v, flags=re.IGNORECASE)
    if v.lower().startswith(("def:", "interp:", "mlr:", "tour:")):
        head, _, tail = v.partition(":")
        return f"{head.lower()}:{tail}"
    if INTERP_REF_RE.fullmatch(v):
        return f"interp:{v}"
    m = re.fullmatch(r"(\d{1,2})(?:\.(\d{1,2})([a-zA-Z])?(?:\((\d{1,2})\))?)?", v)
    if m:
        out = m.group(1)
        if m.group(2):
            out += f".{m.group(2)}"
        if m.group(3):
            out += m.group(3).lower()
        if m.group(4):
            out += f"({m.group(4)})"
        return out
    return v


def parent(value: str) -> str | None:
    if value.startswith("interp:"):
        return value[len("interp:") :].split("/")[0]
    m = RULE_ID_RE.match(value)
    if not m:
        return None
    rule, sec, sub, subsub = m.groups()
    if subsub:
        return f"{rule}.{sec}{sub}"
    if sub:
        return f"{rule}.{sec}"
    if sec:
        return rule
    return None


def ancestors(value: str) -> list[str]:
    out: list[str] = []
    p = parent(value)
    while p:
        out.append(p)
        p = parent(p)
    return out


def is_descendant_or_self(child: str, ancestor: str) -> bool:
    return child == ancestor or ancestor in ancestors(child)


def rule_number(value: str) -> int | None:
    base = value[len("interp:") :] if value.startswith("interp:") else value
    m = RULE_ID_RE.match(base.split("/")[0])
    return int(m.group(1)) if m else None


def resolve(value: str, corpus_ids: Iterable[str]) -> str | None:
    """Map an ID onto the corpus granularity.

    If the corpus has the ID itself or any descendant, return the ID. Otherwise trim it
    to its deepest ancestor that exists (e.g. '16.1a(2)' -> '16.1a' when sub-items were
    not split into their own chunks).
    """
    ids = set(corpus_ids)
    v = normalize(value)
    if v in ids or any(is_descendant_or_self(i, v) for i in ids):
        return v
    for a in ancestors(v):
        if a in ids:
            return a
    return None


def find_refs(text: str) -> list[str]:
    """Rule and interpretation references mentioned in free text, in order."""
    refs: list[str] = []
    for m in INTERP_REF_RE.finditer(text):
        refs.append(interp_id(m.group(1), m.group(2)))
    for m in RULE_REF_RE.finditer(text):
        refs.append(normalize(m.group(1)))
    for m in BARE_REF_RE.finditer(text):
        # skip the rule half of an interpretation ref like 17.1d/2
        if text[m.end() : m.end() + 1] == "/":
            continue
        refs.append(normalize(m.group(1)))
    seen: set[str] = set()
    return [r for r in refs if not (r in seen or seen.add(r))]
