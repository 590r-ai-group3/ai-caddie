"""Ball flight: a golf shot's trajectory from launch speed, angle and backspin.

The ball is integrated through the air (RK4) with gravity, aerodynamic drag,
lift from backspin (Magnus), spin that decays during flight, a wind that grows
with height (power-law profile, the same one used for the rules-based wind),
and the local air density. Straight shots only: no sidespin, so a crosswind
moves the ball only through drag on the relative wind.

Coordinates in the shot frame: x down the target line, y up, z right (metres).

The drag and lift coefficients are not taken from the literature: they are
fitted to TrackMan's 2023 PGA and LPGA Tour averages (TRACKMAN_2023 below,
22 clubs: ball speed, launch and spin in; carry, max height and landing angle
out) by `python -m ai_caddie.caddie.flight_calibrate`. The fitted values live
in FlightCoefficients' defaults with the fit's error.
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from functools import lru_cache

from pydantic import BaseModel, ConfigDict

from .conditions.physics import RHO_SEA_LEVEL_STD, WIND_ALPHA_OPEN

M_PER_YD = 0.9144
MS_PER_MPH = 0.44704
G = 9.80665
BALL_MASS_KG = 0.04593  # Rules of Golf maximum (1.620 oz)
BALL_RADIUS_M = 0.021335  # Rules of Golf minimum diameter 1.680 in
BALL_AREA_M2 = math.pi * BALL_RADIUS_M**2


# TrackMan 2023 tour averages, published 2024-05-02 as images at
# https://www.trackman.com/blog/golf/introducing-updated-tour-averages
# (club, ball speed mph, launch deg, spin rpm, max height yd, land angle deg, carry yd)
TRACKMAN_2023: dict[str, list[tuple[str, float, float, float, float, float, float]]] = {
    "pga": [
        ("driver", 171, 10.4, 2545, 35, 39, 282),
        ("3w", 162, 9.3, 3663, 32, 44, 249),
        ("5w", 156, 9.7, 4322, 33, 48, 236),
        ("hybrid", 149, 10.2, 4587, 31, 49, 231),
        ("3i", 145, 10.3, 4404, 30, 48, 218),
        ("4i", 140, 10.8, 4782, 31, 49, 209),
        ("5i", 135, 11.9, 5280, 33, 50, 199),
        ("6i", 130, 14.0, 6204, 32, 50, 188),
        ("7i", 123, 16.1, 7124, 34, 51, 176),
        ("8i", 118, 17.8, 8078, 33, 51, 164),
        ("9i", 112, 20.0, 8793, 32, 52, 152),
        ("pw", 104, 23.7, 9316, 32, 52, 142),
    ],
    "lpga": [
        ("driver", 143, 12.6, 2506, 26, 36, 223),
        ("3w", 135, 11.6, 2595, 25, 38, 200),
        ("5w", 130, 12.3, 4320, 25, 43, 189),
        ("hybrid", 125, 13.9, 4504, 25, 45, 178),
        ("4i", 118, 13.9, 4608, 25, 43, 175),
        ("5i", 114, 14.6, 4966, 25, 45, 166),
        ("6i", 111, 16.7, 5904, 25, 46, 155),
        ("7i", 106, 18.5, 6630, 26, 47, 143),
        ("8i", 102, 20.8, 7413, 27, 47, 133),
        ("9i", 95, 23.5, 7605, 27, 48, 123),
        ("pw", 88, 25.2, 8465, 27, 48, 111),
    ],
}
# The air TrackMan's averages are taken to be in (not stated in the source): sea-level standard.
TRACKMAN_DENSITY = RHO_SEA_LEVEL_STD
CRIT_WIDTH_MS = 3.0  # how sharply the low-speed drag rise sets in


class FlightCoefficients(BaseModel):
    """Aerodynamic model, with S = r * omega / |v_rel| (spin factor) and v = |v_rel| in m/s:

        Cd = cd0 + cd_spin * S + cd_slow / (1 + exp((v - v_crit) / CRIT_WIDTH_MS))
        Cl = cl_spin * S ** cl_exp

    The cd_slow term is the dimpled ball's drag rise at low speed (the drag crisis).

    Defaults: least-squares fit to TRACKMAN_2023 (flight_calibrate, 2026-11-19). Mean absolute
    error over the 22 clubs: carry 3.8 yd, max height 1.5 yd, landing angle 2.0 deg; worst
    carry -13 yd (PGA driver), worst landing angle +5.6 deg (PGA driver). The fit wants
    almost no spin decay (it sits at the 120 s bound); real balls lose some spin, so treat
    that as this simple model's compromise rather than a measurement.
    """
    model_config = ConfigDict(frozen=True)  # hashable, for caching
    cd0: float = 0.2143
    cd_spin: float = 0.1814
    cl_spin: float = 0.4602
    cl_exp: float = 0.4233
    spin_decay_s: float = 120.0  # spin e-folding time
    cd_slow: float = 0.2236
    v_crit: float = 28.85


@dataclass(frozen=True)
class Launch:
    ball_speed_mph: float
    launch_deg: float
    spin_rpm: float


@dataclass(frozen=True)
class Flight:
    carry_m: float  # horizontal distance along the target line where the ball comes down to the landing height
    lateral_m: float  # + right of the target line
    apex_m: float  # above the launch height
    land_angle_deg: float
    time_s: float

    @property
    def carry_yards(self) -> float:
        return self.carry_m / M_PER_YD


def simulate(
    launch: Launch,
    density: float = RHO_SEA_LEVEL_STD,
    head_10m_ms: float = 0.0,
    cross_10m_ms: float = 0.0,
    landing_height_m: float = 0.0,
    alpha: float = WIND_ALPHA_OPEN,
    coef: FlightCoefficients | None = None,
    dt: float = 0.02,
) -> Flight:
    """One shot. head_10m_ms: + into the golfer; cross_10m_ms: + blowing toward the golfer's right.

    Wind at height h is the 10 m wind times (h / 10) ** alpha (h floored at 1 m). The ball is
    followed until it comes down through landing_height_m (above the launch point).
    """
    k = coef or FlightCoefficients()
    v = launch.ball_speed_mph * MS_PER_MPH
    a = math.radians(launch.launch_deg)
    omega0 = launch.spin_rpm * 2 * math.pi / 60
    q = 0.5 * density * BALL_AREA_M2 / BALL_MASS_KG

    def accel(t: float, s: tuple[float, ...]) -> tuple[float, ...]:
        _x, y, _z, vx, vy, vz = s
        f = (max(y, 1.0) / 10.0) ** alpha
        rx, ry, rz = vx + head_10m_ms * f, vy, vz - cross_10m_ms * f  # velocity relative to the air
        sp = math.sqrt(rx * rx + ry * ry + rz * rz) or 1e-9
        spin = BALL_RADIUS_M * omega0 * math.exp(-t / k.spin_decay_s) / sp
        cd = k.cd0 + k.cd_spin * spin + k.cd_slow / (1 + math.exp(min((sp - k.v_crit) / CRIT_WIDTH_MS, 50.0)))
        cl = k.cl_spin * spin**k.cl_exp
        # Backspin axis points right (+z): lift = Cl * (z_hat x v_rel) * |v_rel| = Cl * (-ry, rx, 0) * |v|
        ax = q * sp * (-cd * rx - cl * ry)
        ay = q * sp * (-cd * ry + cl * rx) - G
        az = q * sp * (-cd * rz)
        return vx, vy, vz, ax, ay, az

    s = (0.0, 0.0, 0.0, v * math.cos(a), v * math.sin(a), 0.0)
    t, apex = 0.0, 0.0
    while True:
        k1 = accel(t, s)
        k2 = accel(t + dt / 2, tuple(si + dt / 2 * ki for si, ki in zip(s, k1, strict=True)))
        k3 = accel(t + dt / 2, tuple(si + dt / 2 * ki for si, ki in zip(s, k2, strict=True)))
        k4 = accel(t + dt, tuple(si + dt * ki for si, ki in zip(s, k3, strict=True)))
        n = tuple(si + dt / 6 * (a1 + 2 * a2 + 2 * a3 + a4) for si, a1, a2, a3, a4 in zip(s, k1, k2, k3, k4, strict=True))
        t += dt
        apex = max(apex, n[1])
        if n[4] < 0 and n[1] <= landing_height_m:
            w = (s[1] - landing_height_m) / (s[1] - n[1]) if s[1] != n[1] else 1.0  # interpolate the crossing
            x, z = s[0] + w * (n[0] - s[0]), s[2] + w * (n[2] - s[2])
            vx, vy, vz = (s[3 + i] + w * (n[3 + i] - s[3 + i]) for i in range(3))
            return Flight(x, z, apex, math.degrees(math.atan2(-vy, math.hypot(vx, vz))), t - dt + w * dt)
        if t > 20 or (n[4] < 0 and apex < landing_height_m):  # never reaches the target height
            raise ValueError(f"the ball doesn't get up to {landing_height_m:.0f} m above the launch point")
        s = n


# ---- launch conditions for a player's club ----------------------------------------------

# Launch angle and spin by club when the profile has none: TrackMan 2023 LPGA Tour averages, the
# closest published match to a mid-handicap man's speeds (see data/players/me.yaml).
_LPGA = {row[0]: row for row in TRACKMAN_2023["lpga"]}
_ALIASES = {"d": "driver", "1w": "driver", "3wood": "3w", "5wood": "5w", "h": "hybrid", "3h": "hybrid",
            "4h": "hybrid", "3i": "4i", "p": "pw", "gw": "pw", "aw": "pw", "sw": "pw", "lw": "pw"}


def default_launch_angle_spin(club_name: str) -> tuple[float, float, str] | None:
    """(launch deg, spin rpm, which LPGA row) for a club name, or None if there's no match."""
    key = club_name.lower().replace(" ", "").replace("-", "")
    key = _ALIASES.get(key, key)
    row = _LPGA.get(key)
    return (row[2], row[3], row[0]) if row else None


@lru_cache(maxsize=512)
def speed_for_carry(carry_yards: float, launch_deg: float, spin_rpm: float, density: float,
                    coef: FlightCoefficients | None = None) -> float:
    """Ball speed (mph) that carries `carry_yards` in still air of `density` (bisection)."""
    lo, hi = 20.0, 220.0
    for _ in range(40):
        mid = (lo + hi) / 2
        if simulate(Launch(mid, launch_deg, spin_rpm), density, coef=coef).carry_yards < carry_yards:
            lo = mid
        else:
            hi = mid
        if hi - lo < 0.02:
            break
    return round((lo + hi) / 2, 2)
