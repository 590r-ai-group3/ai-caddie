"""Show a player profile and what's missing from it.

    uv run python -m ai_caddie.caddie.player data/players/me.yaml
"""
from __future__ import annotations

import argparse

from .models import PlayerProfile


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("profile")
    p = PlayerProfile.from_yaml(ap.parse_args(argv).profile)

    print(f"{p.name}: tee set {p.tee_set or '-'}, home course {p.home_course or '-'}")
    if p.carries_measured:
        m, d = p.carries_measured, p.carries_measured.density()
        print(f"  carries measured at {m.elevation_m:g} m, {m.temperature_c:g} C"
              f"{' (' + m.description + ')' if m.description else ''}: air {d.ratio_to_sea_level_std:.3f} of sea-level std")
    if p.clubs:
        print(f"{'Club':<10} {'Carry':>6} {'Total':>6} {'Apex ft':>7} {'Land':>5} {'Carry SD':>8} {'Side SD':>7} {'Bias':>5}")

        def f(v: float | None, spec: str) -> str:
            return "-" if v is None else format(v, spec)

        for c in p.clubs:
            print(f"{c.name:<10} {c.carry_yards:>6.0f} {f(c.total_yards, '.0f'):>6} {f(c.apex_ft, '.0f'):>7} {f(c.land_angle_deg, '.0f'):>5} "
                  f"{f(c.carry_sd_yards, '.0f'):>8} {f(c.side_sd_yards, '.0f'):>7} {c.side_bias_yards:>+5.0f}")
    for w in p.warnings():
        print(f"  ! {w}")


if __name__ == "__main__":
    main()
