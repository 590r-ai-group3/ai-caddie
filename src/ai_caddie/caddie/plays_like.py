"""Plays-like distance: the carry, in the player's own reference conditions, that a shot needs.

Three adjustments, applied in this order, each reported in yards so the
breakdown sums to the total:

1. Elevation. A ball landing on a target `dh` higher has to fly
   dh / tan(land angle) further (lower: shorter). At a 45 degree landing angle
   that's the familiar 1 yard per yard (3 ft) of rise; shallow-landing shots
   feel slopes more.
2. Wind, from the headwind component at the club's apex height (see
   conditions.shot_wind). Into the wind costs about twice what downwind gives.
3. Air. The ball flies (rho_ref / rho) ** k times as far as in the air the
   player's carries were measured in.

These are rules, not a ball-flight model. The coefficients are PlaysLikeConfig
fields, with their sources, so they can be tuned or replaced by a trajectory
model later without changing callers.
"""
from __future__ import annotations

import math

from pydantic import BaseModel, Field

from .player import Club, PlayerProfile

M_PER_YD = 0.9144
M_PER_FT = 0.3048


class PlaysLikeConfig(BaseModel):
    # Carry vs air density. k = 0.4 gives ~1.2% more carry per 1000 ft of
    # altitude (density falls ~3% per 1000 ft), the middle of the published
    # 1-1.5% range (TrackMan study via GOLF.com; MyGolfSpy altitude chart).
    air_exponent: float = 0.4
    # Wind, as % of distance per mph of effective headwind/tailwind. Matches
    # TrackMan's "a headwind hurts almost twice as much as a tailwind helps"
    # at 20 mph, and its 6-iron study (20 mph: about -39 / +23 yd).
    headwind_pct_per_mph: float = 1.0
    tailwind_pct_per_mph: float = 0.5
    # Used when the club has no land_angle_deg. 45 deg = 1 yd per yd of rise.
    default_land_angle_deg: float = 45.0


class PlaysLike(BaseModel):
    actual_yards: float  # horizontal, ball to target
    elevation_change_ft: float  # + target higher
    land_angle_deg: float
    headwind_mph: float  # + into the golfer
    air_ratio: float  # density here / density where the carries were measured
    elevation_yards: float
    wind_yards: float
    air_yards: float
    plays_like_yards: float  # = actual + elevation + wind + air


def plays_like(
    actual_yards: float,
    elevation_change_m: float,
    headwind_mph: float,
    air_density_kg_m3: float,
    reference_density_kg_m3: float,
    land_angle_deg: float | None = None,
    config: PlaysLikeConfig | None = None,
) -> PlaysLike:
    cfg = config or PlaysLikeConfig()
    angle = land_angle_deg if land_angle_deg is not None else cfg.default_land_angle_deg
    elev = elevation_change_m / M_PER_YD / math.tan(math.radians(angle))
    flat = actual_yards + elev
    rate = cfg.headwind_pct_per_mph if headwind_mph > 0 else cfg.tailwind_pct_per_mph
    wind = flat * rate * headwind_mph / 100
    ratio = air_density_kg_m3 / reference_density_kg_m3
    total = (flat + wind) * ratio**cfg.air_exponent  # thinner air (ratio < 1): less carry needed
    return PlaysLike(
        actual_yards=round(actual_yards, 1),
        elevation_change_ft=round(elevation_change_m / M_PER_FT, 1),
        land_angle_deg=angle,
        headwind_mph=round(headwind_mph, 1),
        air_ratio=round(ratio, 4),
        elevation_yards=round(elev, 1),
        wind_yards=round(wind, 1),
        air_yards=round(total - flat - wind, 1),
        plays_like_yards=round(total, 1),
    )


class ClubChoice(BaseModel):
    club: str
    carry_yards: float
    margin_yards: float  # club carry - plays-like; + means the club flies past the number
    shorter: str | None  # next club down, if any
    longer: str | None  # next club up, if any
    out_of_range: bool = Field(description="plays-like is longer than the longest club's carry")


def choose_club(profile: PlayerProfile, plays_like_yards: float) -> ClubChoice:
    """The club whose carry is nearest the plays-like number, with its neighbours.

    Strategy (take more club over a front hazard, less over a back one) is the
    caddie's call on top of this; this only matches numbers.
    """
    if not profile.clubs:
        raise ValueError(f"{profile.name}'s profile has no clubs")
    clubs = profile.clubs  # longest first
    i = min(range(len(clubs)), key=lambda j: abs(clubs[j].carry_yards - plays_like_yards))
    c: Club = clubs[i]
    return ClubChoice(
        club=c.name,
        carry_yards=c.carry_yards,
        margin_yards=round(c.carry_yards - plays_like_yards, 1),
        shorter=clubs[i + 1].name if i + 1 < len(clubs) else None,
        longer=clubs[i - 1].name if i > 0 else None,
        out_of_range=plays_like_yards > clubs[0].carry_yards,
    )
