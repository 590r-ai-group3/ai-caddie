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

plays_like() is the rules version. plays_like_flight() gets the same three
adjustments from the ball-flight model (flight.py) instead: the club is
"hit" at the speed that carries its profile distance in the reference air, then
flown in today's air, wind and landing height. PlaysLikeConfig.model picks one;
the rules remain the fallback when a club has no launch data.
"""
from __future__ import annotations

import math
from typing import Literal

from pydantic import BaseModel, Field

from .flight import Launch, default_launch_angle_spin, simulate, speed_for_carry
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
    # "flight": ball-flight model where the club has launch data (profile or LPGA default); else rules.
    model: Literal["flight", "rules"] = "flight"


class PlaysLike(BaseModel):
    model: Literal["flight", "rules"] = "rules"
    actual_yards: float  # horizontal, ball to target
    elevation_change_ft: float  # + target higher
    land_angle_deg: float
    headwind_mph: float  # + into the golfer
    air_ratio: float  # density here / density where the carries were measured
    elevation_yards: float
    wind_yards: float
    air_yards: float
    plays_like_yards: float  # = actual + elevation + wind + air
    drift_yards: float | None = None  # flight model: crosswind drift at the target, + right
    apex_ft: float | None = None  # flight model: peak height in today's conditions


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


def club_launch(club: Club, reference_density_kg_m3: float) -> tuple[Launch, str] | None:
    """Launch for the flight model: profile launch/spin (or LPGA averages), speed matched to carry."""
    la, spin, src = club.launch_deg, club.spin_rpm, "profile"
    if la is None or spin is None:
        d = default_launch_angle_spin(club.name)
        if d is None:
            return None
        la = la if la is not None else d[0]
        spin = spin if spin is not None else d[1]
        src = f"TrackMan LPGA average for {d[2]}"
    return Launch(speed_for_carry(club.carry_yards, la, spin, reference_density_kg_m3), la, spin), src


def plays_like_flight(
    actual_yards: float,
    elevation_change_m: float,
    head_10m_ms: float,
    cross_10m_ms: float,
    air_density_kg_m3: float,
    reference_density_kg_m3: float,
    launch: Launch,
    headwind_mph: float,
    alpha: float,
) -> PlaysLike:
    """Plays-like from the flight model. Raises ValueError if the ball can't reach the target height.

    The club's carry is simulated in the reference air (c0), today's air (c_air), plus wind
    (c_wind) and plus the landing height (c_elev). Elevation is a distance offset; air and wind
    scale the distance. headwind_mph (at apex, from the conditions) is only reported.
    """
    c0 = simulate(launch, reference_density_kg_m3).carry_yards
    c_air = simulate(launch, air_density_kg_m3).carry_yards
    c_wind = simulate(launch, air_density_kg_m3, head_10m_ms, cross_10m_ms, alpha=alpha).carry_yards
    f = simulate(launch, air_density_kg_m3, head_10m_ms, cross_10m_ms, elevation_change_m, alpha)
    flat_needed = actual_yards - (f.carry_yards - c_wind)  # uphill: lands short, so it needs more
    total = flat_needed * c0 / c_wind
    wind = flat_needed * (c0 / c_wind - c0 / c_air)
    return PlaysLike(
        model="flight",
        actual_yards=round(actual_yards, 1),
        elevation_change_ft=round(elevation_change_m / M_PER_FT, 1),
        land_angle_deg=round(f.land_angle_deg, 1),
        headwind_mph=round(headwind_mph, 1),
        air_ratio=round(air_density_kg_m3 / reference_density_kg_m3, 4),
        elevation_yards=round(flat_needed - actual_yards, 1),
        wind_yards=round(wind, 1),
        air_yards=round(total - flat_needed - wind, 1),
        plays_like_yards=round(total, 1),
        drift_yards=round(f.lateral_m / M_PER_YD * actual_yards / f.carry_yards, 1),
        apex_ft=round(f.apex_m / M_PER_FT),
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
