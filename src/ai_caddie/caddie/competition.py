"""Competition mode: what the caddie may still tell a player during a competition round.

Rule 4.3a of the Rules of Golf (2023), "Allowed and Prohibited Uses of Equipment":
  allowed      distance and direction (what a rangefinder or GPS gives), weather forecasts (wind included),
               and information gathered before the round (the player's own club carries);
  not allowed  measuring elevation changes, and interpreting distance or direction, such as a device
               recommending a club or a line of play from where the ball is.

So in competition mode the caddie gives distances, the forecast and the bag, and nothing worked out from
them: no plays-like yardage, no elevation, no club pick, no aim point, no odds.
"""
from __future__ import annotations

from typing import Any

# Pipeline intents that would get a recommendation: in competition mode code answers them with distances only.
DISTANCE_ONLY = {"shot_advice", "tee_plan", "club_check", "hole_info"}

NOTICE = ("Competition mode is on, so I can't pick a club, a target or a plays-like number for you (Rule 4.3). "
          "Here are the distances:")

# The UI server and the pipeline both call these on raw tool output.
_SHOT_KEEP = ("hole", "par", "position", "where", "green", "hazards")
_OVERVIEW_DROP = ("elevation_tee_to_green_ft", "elevation_source")


def shot_distances(d: dict[str, Any]) -> dict[str, Any]:
    """The shot tool's output cut down to distance and direction (no plays-like, club, wind or notes)."""
    return {k: d[k] for k in _SHOT_KEEP if k in d} | {"competition": True}


def overview_distances(d: dict[str, Any]) -> dict[str, Any]:
    """The hole overview without the tee-to-green elevation change."""
    return {k: v for k, v in d.items() if k not in _OVERVIEW_DROP} | {"competition": True}
