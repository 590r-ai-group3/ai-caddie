"""Course data models.

Geometry-bearing internals are dataclasses holding shapely objects in a local
metric CRS (UTM). Anything that leaves the module (API, agents, reports) is a
Pydantic model with plain numbers in yards.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum
from pathlib import Path
from typing import Literal

import yaml
from pydantic import BaseModel, field_validator
from shapely.geometry import LineString, Point
from shapely.geometry.base import BaseGeometry


class FeatureKind(StrEnum):
    COURSE = "course"
    HOLE = "hole"
    TEE = "tee"
    GREEN = "green"
    FAIRWAY = "fairway"
    ROUGH = "rough"
    BUNKER = "bunker"
    WATER = "water"
    OUT_OF_BOUNDS = "out_of_bounds"
    TREES = "trees"
    CART_PATH = "cart_path"
    PIN = "pin"


HAZARD_KINDS = {FeatureKind.BUNKER, FeatureKind.WATER, FeatureKind.OUT_OF_BOUNDS, FeatureKind.TREES}


@dataclass(frozen=True)
class Feature:
    osm_id: str
    kind: FeatureKind
    tags: dict[str, str]
    geom: BaseGeometry  # local metres when inside a Course; lon/lat when raw

    @property
    def name(self) -> str | None:
        return self.tags.get("name")

    @property
    def penalty_area_color(self) -> Literal["red", "yellow"] | None:
        # Mapper-supplied and possibly stale; the course's actual markings win.
        golf = self.tags.get("golf")
        if golf == "lateral_water_hazard":
            return "red"
        if golf == "water_hazard":
            return "yellow"
        return None


class TeeSetMatch(BaseModel):
    """How a scorecard tee set was tied to a mapped tee."""

    name: str  # e.g. "white"
    card_yards: int | None
    source: Literal["matched", "override", "unmatched"]
    tee_osm_id: str | None  # the matched tee (None for override / unmatched)
    playing_yards: float | None  # from the chosen tee, or the closest tee when unmatched
    diff_pct: float | None  # |playing - card| / card
    matched_by: Literal["tag", "distance"] | None = None  # how a "matched" tee was chosen
    placed_in_complex: bool = False  # set placed inside a polygon spanning several boxes


class HoleQuality(BaseModel):
    line_source: Literal["osm", "override"]
    line_reversed: bool
    has_green: bool
    n_tees: int
    n_fairways: int
    n_bunkers: int
    n_water: int
    n_trees: int
    pin_source: Literal["osm", "override", "green_centroid", "line_end"]
    par: int | None
    line_length_yards: float
    tee_playing_yards: list[float]  # attached tees, longest first
    scorecard_yards: dict[str, int]  # tee set -> card yards
    tee_sets: list[TeeSetMatch]
    warnings: list[str]

    @property
    def usable(self) -> bool:
        return self.has_green


@dataclass
class Hole:
    ref: str
    par: int | None
    handicap: int | None
    line: LineString  # tee -> green, local metres
    green: Feature | None
    tees: list[Feature]  # sorted by playing distance, longest first
    fairways: list[Feature]
    hazards: list[Feature]
    pin: Point
    quality: HoleQuality
    tee_set_points: dict[str, Point] = field(default_factory=dict)  # matched/override tees only

    @property
    def green_center(self) -> Point:
        if self.green is not None:
            return self.green.geom.centroid
        return Point(self.line.coords[-1])


@dataclass
class Course:
    name: str | None
    projector: LocalProjector  # noqa: F821  (imported lazily to avoid a cycle)
    holes: dict[str, Hole]
    unassigned: list[Feature] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    def hole(self, ref: str | int) -> Hole:
        key = str(ref)
        if key not in self.holes:
            raise KeyError(f"hole {key} not found; known holes: {', '.join(self.holes) or 'none'}")
        return self.holes[key]

    def to_local(self, lat: float, lon: float) -> Point:
        return Point(self.projector.to_local(lat, lon))


# ---- manual overrides ------------------------------------------------------

class HoleOverride(BaseModel):
    par: int | None = None
    line: list[tuple[float, float]] | None = None  # [[lat, lon], ...] tee -> green
    pin: tuple[float, float] | None = None  # [lat, lon]
    scorecard_yards: dict[str, int] = {}  # tee set -> card yards, e.g. {white: 362}
    tees: dict[str, tuple[float, float]] = {}  # tee set -> [lat, lon], when matching fails

    @field_validator("scorecard_yards", "tees", mode="before")
    @classmethod
    def _lower_set_names(cls, v: object) -> object:
        return {str(k).lower(): x for k, x in v.items()} if isinstance(v, dict) else v


class ExtraFeature(BaseModel):
    """A feature OSM lacks (trees, water, a bunker), traced by the player on the UI's satellite map."""

    id: str  # stable id, e.g. "t3f9a"
    kind: Literal["trees", "water", "bunker"]
    polygon: list[tuple[float, float]]  # [[lat, lon], ...], at least 3 corners
    name: str | None = None
    note: str | None = None  # who drew it / when

    @field_validator("polygon")
    @classmethod
    def _three_corners(cls, v: list[tuple[float, float]]) -> list[tuple[float, float]]:
        if len(v) < 3:
            raise ValueError("a feature needs at least 3 corners")
        return v


def load_features(path: str | Path) -> list[ExtraFeature]:
    """Read a features file ({features: [...]}); a missing file means none."""
    p = Path(path)
    if not p.exists():
        return []
    data = yaml.safe_load(p.read_text()) or {}
    return [ExtraFeature.model_validate(f) for f in data.get("features") or []]


def save_features(path: str | Path, features: list[ExtraFeature]) -> None:
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    body = yaml.safe_dump({"features": [f.model_dump(exclude_none=True) for f in features]}, sort_keys=False)
    p.write_text(
        "# Features traced by the player on the caddie UI's map (trees, water, bunkers).\n"
        "# Written by the UI; safe to edit by hand. Coordinates are [lat, lon].\n" + body
    )


class CourseOverrides(BaseModel):
    scorecard_source: str | None = None  # where the yardages came from
    features: list[ExtraFeature] = []  # traced features OSM lacks (see load_features)
    # Tee set -> OSM tee=* value when they differ, e.g. {masters: championship}.
    # Without an entry, a set matches tees tagged with its own name (tee=white).
    tee_tags: dict[str, str] = {}
    holes: dict[str, HoleOverride] = {}

    @field_validator("tee_tags", mode="before")
    @classmethod
    def _lower_tee_tags(cls, v: object) -> object:
        return {str(k).lower(): str(x).lower() for k, x in v.items()} if isinstance(v, dict) else v

    @classmethod
    def from_yaml(cls, path: str | Path) -> CourseOverrides:
        data = yaml.safe_load(Path(path).read_text()) or {}
        data["holes"] = {str(k): v for k, v in (data.get("holes") or {}).items()}
        return cls.model_validate(data)
