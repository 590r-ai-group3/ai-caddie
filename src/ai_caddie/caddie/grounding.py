"""Number grounding and club spotting in caddie replies.

The core rule is that every number the caddie says came from code. `ungrounded`
finds numbers in a reply that don't appear (within rounding) in any tool output,
fact sheet or the golfer's own words. Club names ("7-iron", "PW") and hole/par
references are stripped first so their digits don't count as yardages.
"""
from __future__ import annotations

import json
import re
from collections.abc import Iterable
from typing import Any

_WORD_NUM = {"1": "one", "2": "two", "3": "three", "4": "four", "5": "five", "6": "six", "7": "seven",
             "8": "eight", "9": "nine"}
_WEDGES = {
    "pw": r"pw|pitching[\s-]*wedge|pitching",
    "gw": r"gw|aw|gap[\s-]*wedge|approach[\s-]*wedge",
    "sw": r"sw|sand[\s-]*wedge",
    "lw": r"lw|lob[\s-]*wedge",
}
_KIND = {"i": r"(?:i|iron)", "w": r"(?:w|wood)", "h": r"(?:h|hy|hybrid|rescue)"}


def club_pattern(name: str) -> str:
    """Regex matching the ways a golfer writes this club ("7i": 7i, 7-iron, 7 iron, seven iron)."""
    key = "".join(name.lower().split()).replace("-", "")
    if key in _WEDGES:
        return rf"\b(?:{_WEDGES[key]})\b"
    if key in {"driver", "1w", "dr"}:
        return r"\b(?:driver|1[\s-]*wood)\b"
    if key in {"putter", "pt"}:
        return r"\bputter\b"
    if m := re.fullmatch(r"(\d{1,2})([iwh])", key):
        n, kind = m.groups()
        num = rf"(?:{n}|{_WORD_NUM[n]})" if n in _WORD_NUM else n
        return rf"\b{num}[\s-]*{_KIND[kind]}\b"
    if m := re.fullmatch(r"(\d{2})(?:deg|°)?", key):
        return rf"\b{m.group(1)}[\s-]*(?:deg(?:ree)?s?|°)(?:\s*wedge)?"
    return rf"\b{re.escape(name)}\b"


def club_mentions(text: str, clubs: Iterable[str]) -> list[str]:
    """Clubs from the bag named in `text`, in the order they first appear."""
    hits = []
    for c in clubs:
        m = re.search(club_pattern(c), text, flags=re.IGNORECASE)
        if m:
            hits.append((m.start(), c))
    return [c for _, c in sorted(hits)]


# Anything that looks like a club, even one not in this bag, plus hole/par/ordinal references.
_NOT_YARDAGES = [
    r"\b\d{1,2}[\s-]*(?:i|iron|irons|w|wood|woods|h|hy|hybrid)\b",
    r"\b\d{2}[\s-]*(?:deg(?:ree)?s?|°)",
    r"\b(?:hole|holes|no\.|number|#)\s*\d{1,2}\b",
    r"\bpar[\s-]*\d\b",
    r"\b\d{1,2}(?:st|nd|rd|th)\b",
    r"\b\d{1,2}\s*sd\b",
    r"\b\d{1,2}:\d{2}\b",  # clock times
    r"(?m)^\s*\d{1,2}[.)](?=\s)",  # numbered list items
    r"\b(?:19|20)\d{2}-\d{2}-\d{2}\b",  # dates
]
_NUMBER = re.compile(r"(?<![\w.])-?\d+(?:,\d{3})*(?:\.\d+)?(?![\w])")


def numbers_in(text: str, clubs: Iterable[str] = ()) -> list[float]:
    """Numeric claims in a reply, with club names and hole/par references removed."""
    clean = text
    for c in clubs:
        clean = re.sub(club_pattern(c), " ", clean, flags=re.IGNORECASE)
    for p in _NOT_YARDAGES:
        clean = re.sub(p, " ", clean, flags=re.IGNORECASE)
    return [abs(float(m.group().replace(",", ""))) for m in _NUMBER.finditer(clean)]


def _walk(x: Any) -> Iterable[float]:
    if isinstance(x, bool):
        return
    if isinstance(x, (int, float)):
        yield float(x)
    elif isinstance(x, dict):
        for v in x.values():
            yield from _walk(v)
    elif isinstance(x, (list, tuple)):
        for v in x:
            yield from _walk(v)
    elif isinstance(x, str):
        s = x.strip()
        if s[:1] in "{[":
            try:
                yield from _walk(json.loads(s))
                return
            except json.JSONDecodeError:
                pass
        yield from numbers_in(s)


def allowed_numbers(sources: Iterable[Any]) -> list[float]:
    """Every number in tool outputs / fact sheets / user text (strings, JSON text, dicts), plus
    percent forms of 0-1 fractions (a 0.307 chance can be said as 31%)."""
    out: set[float] = set()
    for src in sources:
        for v in _walk(src):
            v = abs(v)
            out.add(v)
            if v <= 1.0:
                out.add(v * 100)
    return sorted(out)


def _close(v: float, a: float) -> bool:
    tol = 0.51 if v < 10 else max(1.0, 0.01 * v)
    return abs(v - a) <= tol


def ungrounded(text: str, allowed: Iterable[float], clubs: Iterable[str] = ()) -> list[float]:
    """Numbers in `text` that match nothing in `allowed` (within rounding)."""
    pool = list(allowed)
    return [v for v in numbers_in(text, clubs) if not any(_close(v, a) for a in pool)]
