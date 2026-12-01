"""Pure functions for air density and wind. SI units throughout."""
from __future__ import annotations

import math

from .models import MPH_PER_MS, AirDensity, ShotWind

R_DRY = 287.05  # J/(kg K)
R_VAPOUR = 461.5  # J/(kg K)
G = 9.80665  # m/s^2
RHO_SEA_LEVEL_STD = 1.225  # kg/m^3, ISA at 15 C, 1013.25 hPa, dry
WIND_ALPHA_OPEN = 1 / 7  # power-law exponent, neutral air over open terrain


def standard_pressure_hpa(elevation_m: float) -> float:
    """ICAO standard-atmosphere pressure at a height (troposphere)."""
    return 1013.25 * (1 - 2.25577e-5 * elevation_m) ** 5.25588


def saturation_vapour_pressure_hpa(temp_c: float) -> float:
    """Arden Buck (1996), over water."""
    return 6.1121 * math.exp((18.678 - temp_c / 234.5) * (temp_c / (257.14 + temp_c)))


def vapour_pressure_hpa(temp_c: float, rh_pct: float) -> float:
    return max(0.0, min(rh_pct, 100.0)) / 100.0 * saturation_vapour_pressure_hpa(temp_c)


def pressure_at_elevation(
    pressure_hpa: float, from_elevation_m: float, to_elevation_m: float, temp_c: float, rh_pct: float
) -> float:
    """Move station pressure between heights (hypsometric equation, virtual temperature).

    Temperature is NOT lapse-adjusted: over tens of metres the change is
    tenths of a degree, and valley inversions make a standard lapse rate no
    better a guess than none.
    """
    t_k = temp_c + 273.15
    e = vapour_pressure_hpa(temp_c, rh_pct)
    t_virtual = t_k / (1 - (e / pressure_hpa) * (1 - R_DRY / R_VAPOUR))
    return pressure_hpa * math.exp(-G * (to_elevation_m - from_elevation_m) / (R_DRY * t_virtual))


def air_density(pressure_hpa: float, temp_c: float, rh_pct: float, elevation_m: float = 0.0) -> AirDensity:
    """Moist-air density: dry-air and water-vapour partial pressures (ideal gas)."""
    t_k = temp_c + 273.15
    e = vapour_pressure_hpa(temp_c, rh_pct)
    rho = (pressure_hpa - e) * 100 / (R_DRY * t_k) + e * 100 / (R_VAPOUR * t_k)
    return AirDensity(
        density_kg_m3=round(rho, 4),
        ratio_to_sea_level_std=round(rho / RHO_SEA_LEVEL_STD, 4),
        elevation_m=round(elevation_m, 1),
        pressure_hpa=round(pressure_hpa, 2),
        temperature_c=temp_c,
        relative_humidity_pct=rh_pct,
        vapour_pressure_hpa=round(e, 2),
    )


def effective_wind(speed_10m: float, apex_m: float, alpha: float = WIND_ALPHA_OPEN) -> float:
    """Mean of the power-law profile u(z) = u10 (z/10)^alpha over heights 0..apex.

    Integral gives u10 (apex/10)^alpha / (1 + alpha). Equal weight per metre of
    height is a simplification: a real ball spends longer near its apex.
    """
    if apex_m <= 0:
        raise ValueError("apex_m must be positive")
    return speed_10m * (apex_m / 10.0) ** alpha / (1 + alpha)


def shot_wind(
    speed_10m: float,
    wind_from_deg: float,
    shot_bearing_deg: float,
    apex_m: float,
    gust_10m: float | None = None,
    alpha: float = WIND_ALPHA_OPEN,
) -> ShotWind:
    eff = effective_wind(speed_10m, apex_m, alpha)
    rel = math.radians(wind_from_deg - shot_bearing_deg)
    head = eff * math.cos(rel)
    cross = -eff * math.sin(rel)  # wind from the left (rel = -90) pushes the ball right
    return ShotWind(
        shot_bearing_deg=round(shot_bearing_deg % 360, 1),
        wind_from_deg=round(wind_from_deg % 360, 1),
        apex_m=apex_m,
        alpha=round(alpha, 4),
        speed_10m_ms=speed_10m,
        effective_ms=round(eff, 2),
        headwind_ms=round(head, 2),
        crosswind_ms=round(cross, 2),
        gust_effective_ms=round(effective_wind(gust_10m, apex_m, alpha), 2) if gust_10m is not None else None,
        headwind_mph=round(head * MPH_PER_MS, 1),
        crosswind_mph=round(cross * MPH_PER_MS, 1),
    )
