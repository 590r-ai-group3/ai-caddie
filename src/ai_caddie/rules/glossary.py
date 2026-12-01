"""Golfer slang -> Rules of Golf terms, applied before search (cheap and deterministic)."""

from __future__ import annotations

import re

GLOSSARY: dict[str, str] = {
    r"cart ?paths?|paths?|roads?|sprinkler heads?|drains?|benches?": "immovable obstruction",
    r"red stakes?|red lines?|red hazard|lateral (?:water )?hazard":
        "red penalty area lateral relief",
    r"yellow stakes?|yellow lines?|water hazard|hazard|creek|pond|lake|water":
        "penalty area",
    r"\bob\b|o\.b\.|white stakes?|out of bounds": "out of bounds stroke-and-distance",
    r"\bgur\b|ground under repair|\bgir\b": "ground under repair abnormal course condition",
    r"casual water|puddles?|standing water": "temporary water abnormal course condition",
    r"drops?|dropping": "taking relief dropping relief area",
    r"free drop|free relief": "free relief nearest point of complete relief",
    r"unplayable|unplayable lie": "unplayable ball",
    r"plugged|plugged lie|fried egg": "embedded ball",
    r"provisional|reload|hit another": "provisional ball",
    r"lost ball|can'?t find|couldn'?t find": "lost ball search three minutes",
    r"sand trap|trap|bunker": "bunker",
    r"green|putting surface": "putting green",
    r"pin|flag|flagstick": "flagstick",
    r"rake": "movable obstruction",
    r"leaves|twigs?|stones?|pine ?cones?|branches": "loose impediment",
    r"rabbit holes?|gopher holes?|burrows?|mole": "animal hole abnormal course condition",
    r"tee box|tee markers?|teeing ground": "teeing area",
    r"club ?lengths?": "club-length",
    r"rangefinders?|gps|distance measuring": "distance-measuring device equipment",
    r"mulligan": "stroke-and-distance",
    r"double hit": "accidentally hitting ball more than once",
    r"gimme|concede": "concession match play",
}
_COMPILED = [(re.compile(rf"\b(?:{k})\b", re.IGNORECASE), v) for k, v in GLOSSARY.items()]


def expand(query: str) -> str:
    """Append Rules vocabulary for any slang found in the query."""
    extra = []
    for pattern, terms in _COMPILED:
        if pattern.search(query) and terms not in extra:
            extra.append(terms)
    return f"{query} ({'; '.join(extra)})" if extra else query
