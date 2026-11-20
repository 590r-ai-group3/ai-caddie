"""Assemble OSM features into Holes, using each golf=hole line as the spine.

Assignment principles:
- Greens snap to the END of a hole line, tees to its START. The line is
  re-oriented first, since mappers occasionally draw it green -> tee.
- A tee right at a line start belongs to that hole. Other tees go to the hole
  they fit best: near its line start, or sitting beside its line (forward
  tees). Sitting on a line beats being near another hole's tee end.
- Each tee gets a playing distance (tee -> line, then along the line to the
  green centre). Scorecard tee sets are matched to the tee whose playing
  distance is closest to the card yardage, preferring a tee whose OSM tee=*
  tag names that set when it is within tolerance.
- Facilities with several courses (e.g. a main course plus a par-3 course)
  are split on the hole lines' golf:course:name tag; one is built at a time.
- Hazards are deliberately OVER-assigned: anything within a buffer of the hole
  line or green belongs to that hole, even if it also belongs to a neighbour.
  hazards_in_play() filters by real shot geometry, so an extra hazard costs
  nothing, while a missing one produces bad advice.
"""
from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from typing import Literal

import shapely
from shapely import ops
from shapely.geometry import LineString, Point, Polygon

from .models import (
    HAZARD_KINDS,
    Course,
    CourseOverrides,
    Feature,
    FeatureKind,
    Hole,
    HoleQuality,
    TeeSetMatch,
)
from .projection import LocalProjector

M_PER_YD = 0.9144


@dataclass(frozen=True)
class BuildConfig:
    green_snap_m: float = 50.0
    tee_complex_m: float = 25.0  # this close to a hole-line start: that hole's tee, outright
    tee_snap_m: float = 90.0  # otherwise: candidate by distance to a hole-line start...
    fwd_tee_lateral_m: float = 35.0  # ...or by distance from a hole line (forward tees)
    fwd_tee_max_frac: float = 0.6  # ...when it projects into this leading fraction of it
    hazard_buffer_m: float = 70.0
    pin_snap_m: float = 5.0
    card_match_pct: float = 5.0  # tee vs scorecard: accept within this percentage...
    card_match_yd: float = 10.0  # ...or this many yards, whichever is larger
    tee_complex_span_yd: float = 20.0  # a tee polygon spanning more is a multi-box complex


def _sort_key(ref: str) -> tuple[int, str]:
    return (int(ref), "") if ref.isdigit() else (10_000, ref)


def _int_tag(tags: dict[str, str], key: str) -> int | None:
    try:
        return int(tags[key])
    except (KeyError, ValueError):
        return None


def _projector_for(raw: list[Feature]) -> LocalProjector:
    courses = [f for f in raw if f.kind is FeatureKind.COURSE]
    if courses:
        c = max(courses, key=lambda f: f.geom.area).geom.centroid
    else:
        c = ops.unary_union([f.geom.centroid for f in raw]).centroid
    return LocalProjector(lat=c.y, lon=c.x)


def _orient(line: LineString, greens: list[Feature], tees: list[Feature]) -> tuple[LineString, bool]:
    start, end = Point(line.coords[0]), Point(line.coords[-1])
    ref_feats = greens or tees
    if not ref_feats:
        return line, False
    d_start = min(f.geom.distance(start) for f in ref_feats)
    d_end = min(f.geom.distance(end) for f in ref_feats)
    # Greens should be nearest the end; tees (fallback) nearest the start.
    wrong_way = d_start + 1.0 < d_end if greens else d_end + 1.0 < d_start
    return (LineString(line.coords[::-1]), True) if wrong_way else (line, False)


def _playing_m(line: LineString, green_center: Point, tee: Point) -> float:
    """Tee -> its projection on the hole line, then along the line to the green centre."""
    s = line.project(tee)
    s_g = line.project(green_center)
    return (
        tee.distance(line.interpolate(s))
        + max(s_g - s, 0.0)
        + green_center.distance(line.interpolate(s_g))  # line ending short of the green
    )


def build_course(
    raw: list[Feature],
    overrides: CourseOverrides | None = None,
    config: BuildConfig | None = None,
    name: str | None = None,
    sub_course: str | None = None,
) -> Course:
    """Build a Course. `sub_course` picks one golf:course:name when the data holds
    several courses (default: the one with the most hole lines)."""
    cfg = config or BuildConfig()
    ovr = overrides or CourseOverrides()
    if not raw and not ovr.holes:
        raise ValueError("no OSM features and no overrides: nothing to build")

    warnings: list[str] = []
    proj = _projector_for(raw) if raw else _projector_from_overrides(ovr)
    feats = [Feature(f.osm_id, f.kind, f.tags, proj.geom_to_local(f.geom)) for f in raw]
    feats = _select_sub_course(feats, sub_course, warnings)
    by_kind: dict[FeatureKind, list[Feature]] = defaultdict(list)
    for f in feats:
        by_kind[f.kind].append(f)
    if name is None:
        named = [f.name for f in by_kind[FeatureKind.COURSE] if f.name]
        name = named[0] if named else None

    # Traced features (trees, OB areas, ...) join the OSM ones, so holes pick them up like any other.
    for ef in ovr.features:
        poly = Polygon([proj.to_local(lat, lon) for lat, lon in ef.polygon])
        if not poly.is_valid:
            poly = poly.buffer(0)
        f = Feature(f"drawn-{ef.id}", FeatureKind(ef.kind), {"name": ef.name or "", "source": "traced"}, poly)
        feats.append(f)
        by_kind[f.kind].append(f)

    greens, tees = by_kind[FeatureKind.GREEN], by_kind[FeatureKind.TEE]

    # 1. Hole lines (OSM, then overrides win).
    lines: dict[str, tuple[LineString, str, dict[str, str]]] = {}
    for f in by_kind[FeatureKind.HOLE]:
        ref = f.tags.get("ref")
        if not ref or not isinstance(f.geom, LineString):
            warnings.append(f"hole line {f.osm_id} has no ref tag or is not a line; skipped")
            continue
        if ref in lines and lines[ref][0].length >= f.geom.length:
            warnings.append(f"duplicate line for hole {ref} ({f.osm_id}); kept the longer one")
            continue
        lines[ref] = (f.geom, "osm", f.tags)
    for ref, ho in ovr.holes.items():
        if ho.line:
            lines[ref] = (proj.line_to_local(ho.line), "override", lines.get(ref, (None, "", {}))[2])
    if not lines:
        warnings.append(
            "no golf=hole lines found: holes cannot be built. Add hole lines in OSM or in an overrides file."
        )

    oriented: dict[str, tuple[LineString, bool]] = {
        ref: _orient(line, greens, tees) for ref, (line, _, _) in lines.items()
    }

    # 2. Greens: greedy closest-first matching of line ends to greens.
    green_of: dict[str, Feature] = {}
    pairs = sorted(
        (g.geom.distance(Point(line.coords[-1])), ref, i)
        for ref, (line, _) in oriented.items()
        for i, g in enumerate(greens)
    )
    used_greens: set[int] = set()
    for dist, ref, i in pairs:
        if dist > cfg.green_snap_m or ref in green_of or i in used_greens:
            continue
        green_of[ref] = greens[i]
        used_greens.add(i)

    # 3. Tees. A tee within tee_complex_m of a hole-line start is that hole's.
    # Otherwise every hole is a candidate, scored by the tee's distance to its
    # line start (<= tee_snap_m) or, for forward tees, its distance from the
    # line (<= fwd_tee_lateral_m, in the leading part); the lowest score wins.
    # Sitting ON a hole's line beats being near another hole's tee end.
    tees_of: dict[str, list[Feature]] = defaultdict(list)
    assigned_ids: set[str] = {g.osm_id for g in green_of.values()}
    for t in tees:
        ref = _tee_hole(t, oriented, cfg)
        if ref is not None:
            tees_of[ref].append(t)
            assigned_ids.add(t.osm_id)

    # 4. Fairways: the hole whose line runs furthest through it, else the nearest line.
    fairways_of: dict[str, list[Feature]] = defaultdict(list)
    for fw in by_kind[FeatureKind.FAIRWAY]:
        overlaps = [(line.intersection(fw.geom).length, ref) for ref, (line, _) in oriented.items()]
        best_ov = max(overlaps, default=(0.0, ""))
        if best_ov[0] > 0:
            fairways_of[best_ov[1]].append(fw)
            assigned_ids.add(fw.osm_id)
            continue
        near = min(((fw.geom.distance(line), ref) for ref, (line, _) in oriented.items()), default=None)
        if near and near[0] <= cfg.hazard_buffer_m:
            fairways_of[near[1]].append(fw)
            assigned_ids.add(fw.osm_id)

    # 5. Hazards: over-assign to every hole whose corridor (line + green) is near.
    hazards_of: dict[str, list[Feature]] = defaultdict(list)
    for kind in HAZARD_KINDS:
        for hz in by_kind[kind]:
            for ref, (line, _) in oriented.items():
                corridor = line if ref not in green_of else line.union(green_of[ref].geom)
                if hz.geom.distance(corridor) <= cfg.hazard_buffer_m:
                    hazards_of[ref].append(hz)
                    assigned_ids.add(hz.osm_id)

    # 6. Assemble holes.
    holes: dict[str, Hole] = {}
    for ref in sorted(oriented, key=_sort_key):
        line, reversed_ = oriented[ref]
        _, line_source, tags = lines[ref]
        ho = ovr.holes.get(ref)
        green = green_of.get(ref)
        hole_warn: list[str] = []
        if reversed_:
            hole_warn.append("hole line was drawn green->tee; reversed")

        pin_source: str
        osm_pins = [
            p for p in by_kind[FeatureKind.PIN]
            if green is not None and p.geom.distance(green.geom) <= cfg.pin_snap_m
        ]
        if ho and ho.pin:
            pin, pin_source = Point(proj.to_local(*ho.pin)), "override"
        elif osm_pins:
            pin, pin_source = osm_pins[0].geom, "osm"
            assigned_ids.add(osm_pins[0].osm_id)
        elif green is not None:
            pin, pin_source = green.geom.centroid, "green_centroid"
        else:
            pin, pin_source = Point(line.coords[-1]), "line_end"

        par = (ho.par if ho and ho.par else None) or _int_tag(tags, "par")
        if par is None:
            hole_warn.append("par unknown")
        if green is None:
            hole_warn.append("no green found near the end of the hole line")
        if not tees_of.get(ref):
            hole_warn.append("no tee mapped for this hole")
        if not fairways_of.get(ref) and par not in (3, None):
            hole_warn.append("no fairway mapped")

        length_yd = line.length / M_PER_YD
        gc = green.geom.centroid if green is not None else Point(line.coords[-1])
        tee_yd = {t.osm_id: _playing_m(line, gc, t.geom.centroid) / M_PER_YD for t in tees_of.get(ref, [])}
        hole_tees = sorted(tees_of.get(ref, []), key=lambda t: -tee_yd[t.osm_id])
        cards = dict(ho.scorecard_yards) if ho else {}
        tee_ovr = ho.tees if ho else {}
        set_matches, set_points = _match_tee_sets(
            cards, tee_ovr, ovr.tee_tags, hole_tees, line, gc, proj, cfg, hole_warn,
        )

        hz = hazards_of.get(ref, [])
        quality = HoleQuality(
            line_source=line_source,  # type: ignore[arg-type]
            line_reversed=reversed_,
            has_green=green is not None,
            n_tees=len(tees_of.get(ref, [])),
            n_fairways=len(fairways_of.get(ref, [])),
            n_bunkers=sum(h.kind is FeatureKind.BUNKER for h in hz),
            n_water=sum(h.kind is FeatureKind.WATER for h in hz),
            n_trees=sum(h.kind is FeatureKind.TREES for h in hz),
            pin_source=pin_source,  # type: ignore[arg-type]
            par=par,
            line_length_yards=round(length_yd, 1),
            tee_playing_yards=[round(tee_yd[t.osm_id], 1) for t in hole_tees],
            scorecard_yards=cards,
            tee_sets=set_matches,
            warnings=hole_warn,
        )
        holes[ref] = Hole(
            ref=ref,
            par=par,
            handicap=_int_tag(tags, "handicap"),
            line=line,
            green=green,
            tees=hole_tees,
            fairways=fairways_of.get(ref, []),
            hazards=hz,
            pin=pin,
            quality=quality,
            tee_set_points=set_points,
        )

    skip = {FeatureKind.COURSE, FeatureKind.HOLE, FeatureKind.ROUGH, FeatureKind.CART_PATH}
    unassigned = [f for f in feats if f.kind not in skip and f.osm_id not in assigned_ids]
    return Course(name=name, projector=proj, holes=holes, unassigned=unassigned, warnings=warnings)


def _tee_hole(t: Feature, oriented: dict[str, tuple[LineString, bool]], cfg: BuildConfig) -> str | None:
    starts = {ref: Point(line.coords[0]) for ref, (line, _) in oriented.items()}
    near = min(((t.geom.distance(p), ref) for ref, p in starts.items()), default=None)
    if near is None:
        return None
    if near[0] <= cfg.tee_complex_m:
        return near[1]
    c = t.geom.centroid
    cands: list[tuple[float, str]] = []
    for ref, (line, _) in oriented.items():
        d_start = t.geom.distance(starts[ref])
        if d_start <= cfg.tee_snap_m:
            cands.append((d_start, ref))
        s = line.project(c)
        if 0 < s <= cfg.fwd_tee_max_frac * line.length:
            lateral = c.distance(line.interpolate(s))
            if lateral <= cfg.fwd_tee_lateral_m:
                cands.append((lateral, ref))
    return min(cands)[1] if cands else None


def _within(yd: float, card: int, cfg: BuildConfig) -> bool:
    return abs(yd - card) <= max(card * cfg.card_match_pct / 100, cfg.card_match_yd)


def _tol_text(cfg: BuildConfig) -> str:
    return f"{cfg.card_match_pct:g}% or {cfg.card_match_yd:g} yd"


class _TeeYards:
    """Playing distances for one mapped tee: at its centroid, and the range
    across its outline (wide for a polygon drawn around several boxes)."""

    def __init__(self, t: Feature, line: LineString, green_center: Point) -> None:
        self.tee, self.line, self.gc = t, line, green_center
        self.centroid = _playing_m(line, green_center, t.geom.centroid) / M_PER_YD
        pts = [Point(xy) for xy in shapely.get_coordinates(t.geom)] or [t.geom.centroid]
        by = sorted((_playing_m(line, green_center, p) / M_PER_YD, i) for i, p in enumerate(pts))
        (self.lo, ilo), (self.hi, ihi) = by[0], by[-1]
        self.lo_pt, self.hi_pt = pts[ilo], pts[ihi]

    def is_complex(self, cfg: BuildConfig) -> bool:
        return self.hi - self.lo > cfg.tee_complex_span_yd

    def gap(self, card: int, cfg: BuildConfig) -> float:
        """Yards between the card and what this tee can play."""
        if self.is_complex(cfg):
            return max(self.lo - card, card - self.hi, 0.0)
        return abs(self.centroid - card)

    def place(self, card: int, cfg: BuildConfig) -> tuple[Point, float, bool]:
        """Where a set with this card yardage tees off on this tee."""
        if not self.is_complex(cfg):
            return self.tee.geom.centroid, self.centroid, False
        want = min(max(card, self.lo), self.hi)
        a, b = self.hi_pt, self.lo_pt  # walk from the longest corner to the shortest

        def at(u: float) -> Point:
            return Point(a.x + (b.x - a.x) * u, a.y + (b.y - a.y) * u)

        lo_u, hi_u = 0.0, 1.0
        for _ in range(40):
            mid = (lo_u + hi_u) / 2
            if _playing_m(self.line, self.gc, at(mid)) / M_PER_YD > want:
                lo_u = mid
            else:
                hi_u = mid
        p = at((lo_u + hi_u) / 2)
        if not self.tee.geom.covers(p):  # concave outline: stay on the mapped tee
            p = ops.nearest_points(self.tee.geom, p)[0]
        return p, _playing_m(self.line, self.gc, p) / M_PER_YD, True


def _closest(cands: list[_TeeYards], card: int, cfg: BuildConfig) -> _TeeYards:
    return min(cands, key=lambda c: (c.gap(card, cfg), abs(c.centroid - card)))


def _match_tee_sets(
    cards: dict[str, int],
    tee_ovr: dict[str, tuple[float, float]],
    tee_tags: dict[str, str],
    hole_tees: list[Feature],
    line: LineString,
    green_center: Point,
    proj: LocalProjector,
    cfg: BuildConfig,
    hole_warn: list[str],
) -> tuple[list[TeeSetMatch], dict[str, Point]]:
    """Tie each scorecard tee set to a tee.

    Order: per-set override; else a tee whose tee=* tag names the set (via
    `tee_tags` aliases, default the set name) if it plays within tolerance;
    else the tee that plays closest to the card. A tee polygon drawn around
    several boxes is matched on its range, and the set is placed at the point
    inside it that plays the card yardage.
    """
    matches: list[TeeSetMatch] = []
    points: dict[str, Point] = {}
    tol = _tol_text(cfg)
    yards = [_TeeYards(t, line, green_center) for t in hole_tees]

    def pct(yd: float, card: int | None) -> float | None:
        return round(abs(yd - card) / card * 100, 1) if card else None

    for name in sorted(set(cards) | set(tee_ovr)):
        card = cards.get(name)
        if name in tee_ovr:
            p = Point(proj.to_local(*tee_ovr[name]))
            yd = _playing_m(line, green_center, p) / M_PER_YD
            points[name] = p
            matches.append(TeeSetMatch(
                name=name, card_yards=card, source="override", tee_osm_id=None,
                playing_yards=round(yd, 1), diff_pct=pct(yd, card), matched_by=None,
            ))
            if card and not _within(yd, card, cfg):
                hole_warn.append(f"{name} tee override plays {yd:.0f} yd vs card {card} yd ({pct(yd, card):.0f}% off)")
            continue
        assert card is not None
        if not yards:
            matches.append(TeeSetMatch(
                name=name, card_yards=card, source="unmatched", tee_osm_id=None,
                playing_yards=None, diff_pct=None, matched_by=None,
            ))
            hole_warn.append(f"no mapped tee within {tol} of the {name} yardage ({card} yd); no tees mapped")
            continue

        want = tee_tags.get(name, name)
        tagged = [ty for ty in yards if want in _tee_tag_values(ty.tee)]
        matched_by: Literal["tag", "distance"] = "distance"
        best = _closest(yards, card, cfg)
        if tagged:
            tb = _closest(tagged, card, cfg)
            if tb.gap(card, cfg) <= max(card * cfg.card_match_pct / 100, cfg.card_match_yd):
                best, matched_by = tb, "tag"
            else:
                hole_warn.append(
                    f"tee tagged tee={want} plays {tb.centroid:.0f} yd vs {name} card {card} yd "
                    f"({pct(tb.centroid, card):.0f}% off); fell back to distance matching"
                )
        p, yd, in_complex = best.place(card, cfg)
        ok = _within(yd, card, cfg)
        if ok:
            points[name] = p
        else:
            hole_warn.append(
                f"no mapped tee within {tol} of the {name} yardage ({card} yd); "
                f"closest mapped tee plays {yd:.0f} yd ({pct(yd, card):.0f}% off)"
            )
        matches.append(TeeSetMatch(
            name=name, card_yards=card, source="matched" if ok else "unmatched",
            tee_osm_id=best.tee.osm_id if ok else None, playing_yards=round(yd, 1),
            diff_pct=pct(yd, card), matched_by=matched_by if ok else None,
            placed_in_complex=ok and in_complex,
        ))
    return matches, points


def _tee_tag_values(t: Feature) -> set[str]:
    """OSM tee=* values, lower-cased; "white;red" (shared box) gives both."""
    v = t.tags.get("tee")
    return {x.strip().lower() for x in v.split(";") if x.strip()} if v else set()


_SUB_COURSE_KEY = "golf:course:name"
_SUB_COURSE_PRUNE = {FeatureKind.GREEN, FeatureKind.TEE, FeatureKind.FAIRWAY, FeatureKind.PIN}


def _select_sub_course(feats: list[Feature], wanted: str | None, warnings: list[str]) -> list[Feature]:
    """Keep one course when hole lines carry several golf:course:name values.

    Hole lines are grouped by the tag (untagged lines form their own group).
    Greens, tees, fairways and pins go with their own tag if they have one,
    else with whichever group's hole line is nearest. Hazards and trees are
    left alone: they are over-assigned by distance later anyway.
    """
    lines = [f for f in feats if f.kind is FeatureKind.HOLE and isinstance(f.geom, LineString)]
    groups: dict[str | None, list[Feature]] = defaultdict(list)
    for f in lines:
        groups[f.tags.get(_SUB_COURSE_KEY)].append(f)
    if wanted is None and len(groups) < 2:
        return feats

    if wanted is not None:
        keep = next((k for k in groups if k and k.lower() == wanted.lower()), None)
        if keep is None:
            known = ", ".join(sorted(repr(k) for k in groups if k)) or "none"
            raise ValueError(f"sub-course {wanted!r} not found in golf:course:name tags; known: {known}")
    else:
        keep = max(groups, key=lambda k: (len(groups[k]), sum(f.geom.length for f in groups[k])))
    if len(groups) < 2:
        return feats

    keep_lines = groups[keep]
    other_lines = [f for k, v in groups.items() if k != keep for f in v]
    other_ids = {f.osm_id for f in other_lines}
    kept: list[Feature] = []
    n_feats = 0
    for f in feats:
        if f.osm_id in other_ids:
            continue
        if f.kind in _SUB_COURSE_PRUNE:
            own = f.tags.get(_SUB_COURSE_KEY)
            if own is not None and own != keep:
                n_feats += 1
                continue
            if own is None:
                d_keep = min(f.geom.distance(h.geom) for h in keep_lines)
                d_other = min(f.geom.distance(h.geom) for h in other_lines)
                if d_other < d_keep:
                    n_feats += 1
                    continue
        kept.append(f)

    def label(k: str | None) -> str:
        return repr(k) if k else "(untagged)"

    summary = ", ".join(f"{label(k)} x{len(v)}" for k, v in sorted(groups.items(), key=lambda kv: -len(kv[1])))
    warnings.append(
        f"hole lines span {len(groups)} courses ({summary}); built {label(keep)} and dropped "
        f"{len(other_lines)} hole lines and {n_feats} greens/tees/fairways/pins of the others "
        "(choose with sub_course=)"
    )
    return kept


def _projector_from_overrides(ovr: CourseOverrides) -> LocalProjector:
    for ho in ovr.holes.values():
        if ho.line:
            lat, lon = ho.line[0]
            return LocalProjector(lat, lon)
    raise ValueError("overrides contain no hole lines to locate the course")
