"""Fit the ball-flight model's drag and lift coefficients to TrackMan's 2023 tour averages.

    uv run --with scipy python -m ai_caddie.caddie.flight_calibrate

For each of the 22 clubs in flight.TRACKMAN_2023 (PGA and LPGA), the model is
launched with TrackMan's ball speed, launch angle and spin, and compared with
TrackMan's carry, max height and landing angle. Least squares over the five
FlightCoefficients; prints the fitted values (to paste into FlightCoefficients'
defaults) and the per-club errors. scipy is only needed here, not at runtime.
"""
from __future__ import annotations

import argparse

from .flight import (
    M_PER_YD,
    TRACKMAN_2023,
    TRACKMAN_DENSITY,
    FlightCoefficients,
    Launch,
    simulate,
)

FIELDS = ("cd0", "cd_spin", "cl_spin", "cl_exp", "spin_decay_s", "cd_slow", "v_crit")
# Residual scales: about what the published (rounded) numbers and a simple model can promise.
CARRY_YD, HEIGHT_YD, ANGLE_DEG = 3.0, 1.5, 1.5


def rows():
    for tour, table in TRACKMAN_2023.items():
        for club, speed, launch, spin, height, land, carry in table:
            yield tour, club, Launch(speed, launch, spin), carry, height, land


def errors(coef: FlightCoefficients):
    out = []
    for tour, club, launch, carry, height, land in rows():
        f = simulate(launch, TRACKMAN_DENSITY, coef=coef)
        out.append((tour, club, f.carry_yards - carry, f.apex_m / M_PER_YD - height, f.land_angle_deg - land))
    return out


def residuals(x) -> list[float]:
    try:
        coef = FlightCoefficients(**dict(zip(FIELDS, x, strict=True)))
        errs = errors(coef)
    except ValueError:
        return [1e3] * 66
    return [r for _, _, dc, dh, da in errs for r in (dc / CARRY_YD, dh / HEIGHT_YD, da / ANGLE_DEG)]


def report(coef: FlightCoefficients) -> None:
    errs = errors(coef)
    print(f"{'tour':<5} {'club':<7} {'carry':>6} {'height':>7} {'land':>6}   (model - TrackMan; yd, yd, deg)")
    for tour, club, dc, dh, da in errs:
        print(f"{tour:<5} {club:<7} {dc:>+6.1f} {dh:>+7.1f} {da:>+6.1f}")
    n = len(errs)
    for i, name in ((2, "carry yd"), (3, "height yd"), (4, "land deg")):
        mean_abs = sum(abs(e[i]) for e in errs) / n
        worst = max(errs, key=lambda e: abs(e[i]))
        print(f"mean |error| {name}: {mean_abs:.1f}  (worst {worst[i]:+.1f}, {worst[0]} {worst[1]})")


def main(argv: list[str] | None = None) -> None:
    from scipy.optimize import least_squares

    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.parse_args(argv)
    start = FlightCoefficients()
    x0 = [getattr(start, f) for f in FIELDS]
    fit = least_squares(residuals, x0, bounds=([0.05, 0.0, 0.05, 0.1, 10.0, 0.0, 10.0], [0.6, 2.0, 2.0, 1.5, 120.0, 1.0, 45.0]),
                        diff_step=1e-3)
    coef = FlightCoefficients(**dict(zip(FIELDS, fit.x, strict=True)))
    print("fitted:", ", ".join(f"{f}={getattr(coef, f):.4f}" for f in FIELDS))
    report(coef)


if __name__ == "__main__":
    main()
