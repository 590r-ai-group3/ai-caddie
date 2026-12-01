"""The ball's lie and anything in its way, turned into what the bag can do from there.

The golfer says it ("it's deep in the rough", "there's a tree in my way"); this
module turns it into a bag for this one shot: the clubs that will get the ball
out, at shorter carries. Every later step (club pick, aim search, fact sheet)
runs on that bag, so the plan and its numbers already allow for the lie and no
agent has to guess how much a lie costs.

The numbers are rules of thumb (LieConfig), not fitted to data: good for
ruling out the wrong club and planning a sensible distance, not for quoting a
precise carry.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Literal

from pydantic import BaseModel

from .player import Club, PlayerProfile, club_key

Lie = Literal["unknown", "fairway", "light_rough", "deep_rough", "fairway_bunker"]
Blocked = Literal["none", "trees", "clear"]  # clear: the golfer says there's a gap (cancels trees said before)

ClubKind = Literal["driver", "wood", "hybrid", "iron", "wedge", "other"]
_WEDGE_KEYS = {"pw", "gw", "aw", "sw", "lw", "uw", "pitchingwedge", "gapwedge", "approachwedge", "sandwedge",
               "lobwedge", "wedge"}


class LieConfig(BaseModel):
    # Carry from the lie as a fraction of the stock carry. Rough-of-thumb: light rough flies a
    # little shorter (and can jump); deep rough grabs the hosel and kills speed; a fairway bunker
    # means picking it clean, so most players take a bit off.
    light_rough_carry: float = 0.95
    deep_rough_carry: float = 0.80
    fairway_bunker_carry: float = 0.90
    # Longest iron that gets out of deep rough; woods and hybrids are out too. Driver never
    # comes off the deck from rough or sand, and woods don't from a bunker.
    deep_rough_longest_iron: int = 7
    # Trees in the way: a low punch with an iron, wedges (too high) and woods ruled out. It
    # flies low and runs, so it's planned as one distance (where it stops), about two thirds of
    # the stock carry.
    punch_distance: float = 0.65
    punch_apex_ft: float = 25.0
    punch_longest_iron: int = 4
    punch_shortest_iron: int = 8


def club_kind(name: str) -> tuple[ClubKind, int | None]:
    """Driver, wood, hybrid, iron (with its number), wedge or other, from how the club is named."""
    key = club_key(name)
    if key in {"driver", "dr", "1w", "1wood"}:
        return "driver", None
    if key in _WEDGE_KEYS or re.fullmatch(r"\d{2}(deg|°)?", key) or "wedge" in key:
        return "wedge", None
    if m := re.fullmatch(r"(\d{1,2})(w|wood)", key):
        return "wood", int(m.group(1))
    if m := re.fullmatch(r"(\d{1,2})(h|hy|hybrid|rescue)", key):
        return "hybrid", int(m.group(1))
    if m := re.fullmatch(r"(\d{1,2})(i|iron)", key):
        return "iron", int(m.group(1))
    return "other", None


def _allowed(club: Club, lie: Lie, blocked: Blocked, cfg: LieConfig) -> bool:
    kind, n = club_kind(club.name)
    if lie in {"light_rough", "deep_rough", "fairway_bunker"} and kind == "driver":
        return False
    if lie == "fairway_bunker" and kind == "wood":
        return False
    if lie == "deep_rough" and (kind in {"driver", "wood", "hybrid"}
                                or (kind == "iron" and n is not None and n < cfg.deep_rough_longest_iron)):
        return False
    if blocked == "trees":
        if kind != "iron" or n is None:
            return False
        lo = max(cfg.punch_longest_iron, cfg.deep_rough_longest_iron if lie == "deep_rough" else 0)
        return lo <= n <= cfg.punch_shortest_iron
    return True


@dataclass
class LieBag:
    """The bag for this one shot, and how it was cut down (said on the fact sheet)."""

    lie: Lie
    blocked: Blocked
    player: PlayerProfile  # the clubs that get out, at their carries from this lie
    ruled_out: list[str] = field(default_factory=list)
    carry_pct: int = 100  # carry from this lie, % of stock (the punch's, when blocked)

    @property
    def clubs(self) -> list[str]:
        return [c.name for c in self.player.clubs]

    def fact_lines(self) -> list[str]:
        lines = []
        what = {"light_rough": "light rough", "deep_rough": "deep rough", "fairway_bunker": "a fairway bunker"}
        if self.lie in what:
            lines.append(f"Lie: {what[self.lie]}." + (f" Won't get out cleanly: {', '.join(self.ruled_out)}."
                                                     if self.ruled_out and self.blocked == "none" else ""))
        if self.blocked == "trees":
            lines.append("Trees in the way: planned as a low punch with an iron, under the branches; a punch's "
                         "carry here means where it stops. If there's a clear gap to go over or around, the "
                         "golfer should say so.")
        if self.player.clubs:
            longest = self.player.clubs[0]
            lines.append(f"Clubs that work from here: {', '.join(self.clubs)}. Longest: {longest.name} "
                         f"(carry {longest.carry_yards:.0f} from this lie, about {self.carry_pct}% of normal; "
                         "every carry on this sheet allows for it).")
        return lines


def lie_bag(player: PlayerProfile, lie: Lie, blocked: Blocked, cfg: LieConfig | None = None) -> LieBag | None:
    """The bag for a shot from `lie` with `blocked` in the way, or None for a clean lie (nothing changes)."""
    cfg = cfg or LieConfig()
    if lie in {"unknown", "fairway"} and blocked != "trees":
        return None
    factor = {"light_rough": cfg.light_rough_carry, "deep_rough": cfg.deep_rough_carry,
              "fairway_bunker": cfg.fairway_bunker_carry}.get(lie, 1.0)
    keep, out = [], []
    for c in player.clubs:
        if not _allowed(c, lie, blocked, cfg):
            out.append(c.name)
            continue
        if blocked == "trees":
            carry = c.carry_yards * cfg.punch_distance * factor
            keep.append(c.model_copy(update={
                "carry_yards": carry, "total_yards": carry,
                "apex_ft": min(c.apex_ft, cfg.punch_apex_ft) if c.apex_ft else cfg.punch_apex_ft}))
        else:
            keep.append(c.model_copy(update={
                "carry_yards": c.carry_yards * factor,
                "total_yards": c.total_yards * factor if c.total_yards else None}))
    if not keep:  # nothing in the bag fits the rule: the shortest club, to get back in play
        c = player.clubs[-1]
        keep, out = [c.model_copy(update={"carry_yards": c.carry_yards * factor})], out[:-1]
    pct = round(100 * (cfg.punch_distance * factor if blocked == "trees" else factor))
    return LieBag(lie, blocked, player.model_copy(update={"clubs": keep}), out, pct)


# ---- what the golfer said, read in code (backs up the intake agent) ---------------------------

_DEEP = re.compile(r"\b(deep|thick|heavy|long|nasty|gnarly|juicy|thick)\s+(rough|grass|stuff|cabbage)\b|"
                   r"\bdeep in (the )?(rough|grass|stuff)\b|\bburied\b|\bsitting down\b|\bcabbage\b|\bfescue\b|"
                   r"\bhay\b|\bjail\b", re.IGNORECASE)
_ROUGH = re.compile(r"\b(rough|first cut|second cut)\b", re.IGNORECASE)
_BUNKER = re.compile(r"\b(in|from) (a|the) (fairway )?(bunker|trap)\b|\bin the sand\b|\bfairway bunker\b",
                     re.IGNORECASE)
_TREES = re.compile(r"\btrees?\b[^.?!]{0,20}\b(in (my|the) way|blocking|between (me|us|the ball))\b|"
                    r"\b(behind|under|stuck behind) (a |the |some )?(trees?|branches|pine)\b|"
                    r"\b(in|into) the trees\b|\bblocked\b|\bstymied\b|\bbranches\b|\bpunch\b", re.IGNORECASE)
_GAP = re.compile(r"\b(a|there'?s a|have a|got a|through the) gap\b|\bclear (shot|line|look)\b|"
                  r"\bcan (go|get it|hit it) (over|around|through)\b|\bnot blocked\b", re.IGNORECASE)
_SEVERITY = {"unknown": 0, "fairway": 1, "light_rough": 2, "fairway_bunker": 3, "deep_rough": 4}


def read_lie(text: str) -> tuple[Lie, Blocked]:
    """The lie and obstruction the golfer's words describe, by keyword ("unknown"/"none" when they don't)."""
    if _DEEP.search(text):
        lie: Lie = "deep_rough"
    elif _BUNKER.search(text):
        lie = "fairway_bunker"
    elif _ROUGH.search(text):
        lie = "light_rough"
    elif re.search(r"\b(in|on) the fairway\b|\bperfect lie\b|\bgood lie\b", text, re.IGNORECASE):
        lie = "fairway"
    else:
        lie = "unknown"
    if _GAP.search(text):
        return lie, "clear"
    return lie, ("trees" if _TREES.search(text) else "none")


def worse(a: Lie, b: Lie) -> Lie:
    """The more severe of two readings of the lie (the agent's and the keywords')."""
    return a if _SEVERITY[a] >= _SEVERITY[b] else b
