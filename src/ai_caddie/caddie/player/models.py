"""Player profile: tee set, clubs (carry, apex, dispersion) and where the carries were measured.

Units follow what launch monitors and rangefinders show in the US: yards for
distances, feet for apex height. Everything is entered by the player; nothing
here is a default "typical golfer" number.
"""
from __future__ import annotations

import re
from pathlib import Path

import yaml
from pydantic import BaseModel, Field, field_validator, model_validator

from ..conditions import AirDensity, air_density
from ..conditions.physics import standard_pressure_hpa

M_PER_FT = 0.3048


def club_key(name: str) -> str:
    """Lookup key: case and spacing insensitive ("7 Iron" == "7iron")."""
    return "".join(name.lower().split()).replace("-", "")


class Club(BaseModel):
    name: str  # as the player says it: "Driver", "7i", "56 deg"
    carry_yards: float = Field(gt=0)  # typical (median) carry, not the best one
    total_yards: float | None = Field(default=None, gt=0)  # carry + roll, on firm-ish fairway
    apex_ft: float | None = Field(default=None, gt=0)  # peak height; needed for wind
    land_angle_deg: float | None = Field(default=None, ge=15, le=75)  # descent angle; used for up/downhill
    carry_sd_yards: float | None = Field(default=None, ge=0)  # 1 standard deviation, long/short
    side_sd_yards: float | None = Field(default=None, ge=0)  # 1 standard deviation, left/right
    side_bias_yards: float = 0.0  # average miss, + right of target, - left
    # Launch conditions for the ball-flight model (from a launch monitor). Optional: missing ones
    # come from TrackMan LPGA Tour averages for the club; ball speed is always set to match carry.
    launch_deg: float | None = Field(default=None, gt=0, lt=60)
    spin_rpm: float | None = Field(default=None, gt=0, lt=15000)

    @property
    def key(self) -> str:
        return club_key(self.name)

    @property
    def apex_m(self) -> float | None:
        return None if self.apex_ft is None else self.apex_ft * M_PER_FT


class CarryReference(BaseModel):
    """Air the carries were measured in, so plays-like math can adjust from it.

    Give elevation and a typical temperature for wherever the numbers come
    from (home course, range, simulator setting). Pressure defaults to the
    standard atmosphere at that elevation.
    """

    description: str | None = None  # e.g. "Garmin R10 at Cedar Hills range"
    elevation_m: float
    temperature_c: float
    relative_humidity_pct: float = Field(default=50.0, ge=0, le=100)
    pressure_hpa: float | None = Field(default=None, gt=0)

    def density(self) -> AirDensity:
        p = self.pressure_hpa if self.pressure_hpa is not None else standard_pressure_hpa(self.elevation_m)
        return air_density(p, self.temperature_c, self.relative_humidity_pct, self.elevation_m)


class PlayerProfile(BaseModel):
    name: str
    tee_set: str | None = None  # matches a scorecard set in the course overrides, e.g. "white"
    home_course: str | None = None
    carries_measured: CarryReference | None = None
    clubs: list[Club] = Field(default_factory=list)

    @field_validator("tee_set")
    @classmethod
    def _lower(cls, v: str | None) -> str | None:
        return v.lower() if v else v

    @model_validator(mode="after")
    def _check_clubs(self) -> PlayerProfile:
        seen: set[str] = set()
        for c in self.clubs:
            if c.key in seen:
                raise ValueError(f"club {c.name!r} is listed twice")
            seen.add(c.key)
            if c.total_yards is not None and c.total_yards < c.carry_yards:
                raise ValueError(f"club {c.name!r}: total_yards is less than carry_yards")
        # Longest first, the order a caddie reads a bag.
        self.clubs.sort(key=lambda c: c.carry_yards, reverse=True)
        return self

    @classmethod
    def from_yaml(cls, path: str | Path) -> PlayerProfile:
        return cls.model_validate(yaml.safe_load(Path(path).read_text()) or {})

    def club(self, name: str) -> Club:
        key = club_key(name)
        for c in self.clubs:
            if c.key == key:
                return c
        # Spoken forms: "8 iron" / "eight iron" for 8i, "pitching wedge" for PW.
        from ..grounding import club_pattern

        for c in self.clubs:
            if re.fullmatch(club_pattern(c.name), name.strip(), flags=re.IGNORECASE):
                return c
        raise LookupError(
            f"no club {name!r} in {self.name}'s profile (has: {', '.join(c.name for c in self.clubs) or 'none'})"
        )

    def warnings(self) -> list[str]:
        """Gaps that will stop later steps, so the player can fill them in."""
        out = []
        if self.tee_set is None:
            out.append("no tee_set: holes will start from the hole-line start, not your tees")
        if not self.clubs:
            out.append("no clubs entered")
        if self.clubs and self.carries_measured is None:
            out.append("no carries_measured: plays-like distances can't tell how much altitude is already in your numbers")
        no_apex = [c.name for c in self.clubs if c.apex_ft is None]
        if no_apex:
            out.append(f"no apex_ft for {', '.join(no_apex)}: wind can't be scaled for these clubs")
        no_disp = [c.name for c in self.clubs if c.side_sd_yards is None or c.carry_sd_yards is None]
        if no_disp:
            out.append(f"no dispersion for {', '.join(no_disp)}: target and hazard advice will assume nothing about misses")
        for longer, shorter in zip(self.clubs, self.clubs[1:], strict=False):
            if longer.carry_yards == shorter.carry_yards:
                out.append(f"{longer.name} and {shorter.name} have the same carry ({longer.carry_yards:g} yd)")
        return out
