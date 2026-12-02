"""Build player-profile clubs from a launch-monitor or simulator session export (CSV).

    uv run caddie player import session.csv --elevation-m 1500 --temp-c 20 -o data/players/me.yaml

Works from column names, not one vendor's layout, so TrackMan, Garmin R10, Rapsodo and most
simulator exports load as long as there is a club column and a carry column. Per club:

- carry, total, apex, landing angle, launch angle, spin: the MEDIAN of the session's shots
  (a typical shot, which is what the profile asks for, not the best one);
- carry_sd / side_sd: standard deviation over the shots, and side_bias: the mean side miss,
  only when there are enough shots for them to mean something (`min_dispersion_shots`);
- mishits (carry under `mishit_fraction` of that club's median: tops, chunks) are dropped
  before any of that, and counted in the report.

Units: taken from the header ("Carry [m]", "Height (ft)") or a units row under it; flags
override; with neither, distances are yards and heights are guessed from their size.
Side: "L 5", "5R", or signed numbers with + = right (TrackMan's convention; `left_positive`
flips it). Air: the caller states where the numbers were measured (or what the simulator
normalizes to). It can't be read from the file, and getting it wrong double-counts altitude.
"""
from __future__ import annotations

import csv
import io
import re
import statistics
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from typing import Literal

import yaml

from .models import CarryReference, Club, PlayerProfile, club_key

M_TO_YD = 1 / 0.9144
FT_PER_YD = 3.0
FT_PER_M = 1 / 0.3048

DistUnit = Literal["yd", "m"]
HeightUnit = Literal["ft", "yd", "m"]

# Profile field -> header names seen in exports, compared lowercased with units and punctuation
# removed ("Carry Distance [yds]" -> "carrydistance"). First listed wins when several are present.
COLUMNS: dict[str, list[str]] = {
    "club": ["clubtype", "club", "clubname", "clubselection"],
    "carry": ["carry", "carrydistance", "carryflat", "carrydist", "carryyards"],
    "total": ["total", "totaldistance", "totalflat", "totaldist", "totalyards"],
    "apex": ["height", "maxheight", "apex", "apexheight", "peakheight"],
    "land_angle": ["landangle", "landingangle", "descentangle", "landangl"],
    "launch": ["launchangle", "vla", "verticallaunchangle", "launchv"],
    "spin": ["spinrate", "totalspin", "spin", "backspin"],
    "side": ["carryside", "side", "sidecarry", "carrydeviationdistance", "offline", "carrylateral",
             "lateralcarry", "sidedistance", "carryoffline"],
}
# Rows that summarize a session rather than record a shot.
_SUMMARY_ROWS = {"average", "avg", "mean", "std", "stddev", "standarddeviation", "consistency", "total",
                 "min", "max", "median", "sum"}
_NOT_A_CLUB = {"putter", "pt"}
_UNIT_WORDS = {"yd": "yd", "yds": "yd", "yard": "yd", "yards": "yd", "m": "m", "meter": "m", "meters": "m",
               "metre": "m", "metres": "m", "ft": "ft", "feet": "ft", "foot": "ft"}
_UNIT_ROW_TOKEN = re.compile(r"^\[?\(?\s*(yds?|yards?|m|meters?|metres?|ft|feet|mph|km/h|m/s|deg|°|degrees?|"
                             r"rpm|%|s|sec)\s*\)?\]?$", re.I)


class SessionImportError(ValueError):
    """The file can't be turned into clubs (no club/carry column, nothing usable)."""


def _norm_header(h: str) -> str:
    return re.sub(r"[^a-z0-9]", "", re.sub(r"[\[(].*?[\])]", "", h.lower()))


def _header_unit(h: str) -> str | None:
    m = re.search(r"[\[(]\s*([a-zA-Z]+)\s*[\])]", h)
    return _UNIT_WORDS.get(m.group(1).lower()) if m else None


def canonical_club(raw: str) -> str | None:
    """The profile's name for a club as an export writes it ("7 Iron", "7Iron", "Iron7" -> "7i").

    None for putters and empty cells; names it doesn't recognize are kept as written.
    """
    s = raw.strip()
    k = re.sub(r"[\s_\-.]", "", s.lower())
    if not k or k in _NOT_A_CLUB or k in _SUMMARY_ROWS:
        return None
    if k in {"driver", "dr", "1w", "1wood", "drv"}:
        return "Driver"
    # Wedges by loft ("56", "56°", "W56", "56 Wedge") first: 44-66 can't be a wood or iron number.
    if (m := re.fullmatch(r"(?:w|wedge)?(\d{2})(?:°|deg|degree|degrees)?(?:wedge|w)?", k)) and 44 <= int(m.group(1)) <= 66:
        return f"{m.group(1)} deg"
    for kind, words in (("w", "wood|w|fw|fairway"), ("h", "hybrid|hy|h|rescue|ut|utility"), ("i", "iron|i")):
        if m := re.fullmatch(rf"(\d{{1,2}})(?:{words})", k) or re.fullmatch(rf"(?:{words})(\d{{1,2}})", k):
            return f"{int(m.group(1))}{kind}"
    for name, words in (("PW", "pw|pitchingwedge|pitching"), ("GW", "gw|aw|gapwedge|approachwedge|gap|uw"),
                        ("SW", "sw|sandwedge|sand"), ("LW", "lw|lobwedge|lob")):
        if re.fullmatch(words, k):
            return name
    return s


def _number(cell: str, decimal_comma: bool) -> float | None:
    c = cell.strip().replace("−", "-")
    if not c or c.lower() in {"-", "--", "n/a", "na", "nan", "null"}:
        return None
    c = c.replace(",", ".") if decimal_comma else c.replace(",", "")
    try:
        return float(c)
    except ValueError:
        return None


def _side(cell: str, decimal_comma: bool, left_positive: bool) -> float | None:
    """Yards/metres right of target as +, left as -. Accepts "L 5.2", "5.2R", "Left 3", "-4"."""
    c = cell.strip()
    if m := re.fullmatch(r"(?i)(l|left|r|right)\s*([\d.,]+)|([\d.,]+)\s*(l|left|r|right)", c):
        letter = (m.group(1) or m.group(4)).lower()[0]
        v = _number(m.group(2) or m.group(3), decimal_comma)
        return None if v is None else (v if letter == "r" else -v)
    v = _number(c, decimal_comma)
    return None if v is None else (-v if left_positive else v)


@dataclass
class ClubStats:
    name: str
    shots: int  # used, after dropping mishits
    dropped: int
    carry: float
    total: float | None = None
    apex_ft: float | None = None
    land_angle: float | None = None
    launch: float | None = None
    spin: float | None = None
    carry_sd: float | None = None
    side_sd: float | None = None
    side_bias: float | None = None


@dataclass
class SessionImport:
    source: str
    clubs: list[ClubStats]
    columns: dict[str, str]  # field -> header used
    units: dict[str, str]  # "distance"/"height"/"side" -> unit, with how it was decided
    skipped_rows: int
    notes: list[str] = field(default_factory=list)


def _read_rows(text: str) -> tuple[list[list[str]], str]:
    sample = text[:8192]
    try:
        delim = csv.Sniffer().sniff(sample, delimiters=",;\t").delimiter
    except csv.Error:
        delim = ","
    return [r for r in csv.reader(io.StringIO(text), delimiter=delim)], delim


def _find_header(rows: list[list[str]]) -> tuple[int, dict[str, int]]:
    for i, row in enumerate(rows[:40]):
        normed = [_norm_header(h) for h in row]
        found: dict[str, int] = {}
        for fld, aliases in COLUMNS.items():
            for alias in aliases:
                if alias in normed:
                    found[fld] = normed.index(alias)
                    break
        if "club" in found and "carry" in found:
            return i, found
    raise SessionImportError("no header row with both a club column and a carry column in the first 40 rows; "
                       f"expected names like {COLUMNS['club'][:3]} and {COLUMNS['carry'][:3]}")


def import_session(path: str | Path, *, distance_units: DistUnit | None = None,
                   height_units: HeightUnit | None = None, left_positive: bool = False,
                   mishit_fraction: float = 0.75, min_shots: int = 3,
                   min_dispersion_shots: int = 8) -> SessionImport:
    """Read a session export and boil it down to per-club numbers (in yards and feet)."""
    path = Path(path)
    return import_text(path.read_text(encoding="utf-8-sig", errors="replace"), path.name,
                       distance_units=distance_units, height_units=height_units, left_positive=left_positive,
                       mishit_fraction=mishit_fraction, min_shots=min_shots,
                       min_dispersion_shots=min_dispersion_shots)


def import_text(text: str, source: str, *, distance_units: DistUnit | None = None,
                height_units: HeightUnit | None = None, left_positive: bool = False,
                mishit_fraction: float = 0.75, min_shots: int = 3,
                min_dispersion_shots: int = 8) -> SessionImport:
    """`import_session` for CSV text already in memory (e.g. a browser upload); `source` names it."""
    text = text.lstrip("\ufeff")
    rows, delim = _read_rows(text)
    h, cols = _find_header(rows)
    header = rows[h]
    body = rows[h + 1:]
    unit_row: list[str] = []
    if body and all(not c.strip() or _number(c, False) is None for c in body[0]) \
            and any(_UNIT_ROW_TOKEN.match(c.strip()) for c in body[0] if c.strip()):
        unit_row, body = body[0], body[1:]
    decimal_comma = delim != "," and bool(re.search(r"\d,\d", "\n".join(";".join(r) for r in body[:50])))

    def col_unit(fld: str) -> str | None:
        i = cols.get(fld)
        if i is None:
            return None
        u = _header_unit(header[i])
        if u is None and i < len(unit_row):
            u = _UNIT_WORDS.get(re.sub(r"[\[\]()\s]", "", unit_row[i]).lower())
        return u

    notes: list[str] = []
    units: dict[str, str] = {}
    file_dist = col_unit("carry")
    dist: str = distance_units or file_dist or "yd"
    units["distance"] = f"{dist} ({'flag' if distance_units else 'file' if file_dist else 'assumed'})"

    # Collect raw shots per club.
    shots: dict[str, list[dict[str, float | None]]] = {}
    order: list[str] = []
    skipped = 0
    for row in body:
        if not any(c.strip() for c in row):
            continue
        def get(fld: str, row: list[str] = row) -> str:
            return row[cols[fld]] if fld in cols and cols[fld] < len(row) else ""

        name = canonical_club(get("club"))
        carry = _number(get("carry"), decimal_comma)
        if name is None or carry is None or carry <= 0:
            skipped += 1
            continue
        shot = {
            "carry": carry,
            "total": _number(get("total"), decimal_comma),
            "apex": _number(get("apex"), decimal_comma),
            "land_angle": _number(get("land_angle"), decimal_comma),
            "launch": _number(get("launch"), decimal_comma),
            "spin": _number(get("spin"), decimal_comma),
            "side": _side(get("side"), decimal_comma, left_positive) if "side" in cols else None,
        }
        if name not in shots:
            order.append(name)
        shots.setdefault(name, []).append(shot)
    if not shots:
        raise SessionImportError(f"no usable shots in {source} (rows skipped: {skipped})")

    # Heights: header/units row, else flag, else guess from size (apex is 40-140 ft for almost
    # every full shot, i.e. 13-47 yd or 12-43 m).
    file_h = col_unit("apex")
    h_unit: str = height_units or file_h or "ft"
    if "apex" in cols:
        how = "flag" if height_units else "file" if file_h else "assumed"
        all_apex = [s["apex"] for ss in shots.values() for s in ss if s["apex"]]
        if how == "assumed" and all_apex and statistics.median(all_apex) < 50:
            h_unit, how = "yd", "guessed from size"
            notes.append("apex heights have no unit in the file and are small for feet, so they were read as "
                         "yards; pass --height-units if that's wrong")
        units["height"] = f"{h_unit} ({how})"
    if "side" in cols:
        units["side"] = f"{dist}, + = right" + (" (flipped: file has + = left)" if left_positive else "")

    to_yd = M_TO_YD if dist == "m" else 1.0
    to_ft = {"ft": 1.0, "yd": FT_PER_YD, "m": FT_PER_M}[h_unit]

    def med(vals: list[float | None], scale: float = 1.0) -> float | None:
        v = [x * scale for x in vals if x is not None]
        return statistics.median(v) if v else None

    out: list[ClubStats] = []
    for name in order:
        ss = shots[name]
        m0 = statistics.median(s["carry"] for s in ss)  # type: ignore[misc]
        kept = [s for s in ss if s["carry"] >= mishit_fraction * m0]  # type: ignore[operator]
        dropped = len(ss) - len(kept)
        if len(kept) < min_shots:
            notes.append(f"{name}: only {len(kept)} good shot{'s' if len(kept) != 1 else ''} "
                         f"(need {min_shots}), left out")
            continue
        carries = [s["carry"] * to_yd for s in kept]  # type: ignore[operator]
        st = ClubStats(name=name, shots=len(kept), dropped=dropped, carry=statistics.median(carries),
                       total=med([s["total"] for s in kept], to_yd), apex_ft=med([s["apex"] for s in kept], to_ft),
                       land_angle=med([s["land_angle"] for s in kept]), launch=med([s["launch"] for s in kept]),
                       spin=med([s["spin"] for s in kept]))
        if len(kept) >= min_dispersion_shots:
            st.carry_sd = statistics.stdev(carries)
            sides = [s["side"] * to_yd for s in kept if s["side"] is not None]  # type: ignore[operator]
            if len(sides) >= min_dispersion_shots:
                st.side_sd, st.side_bias = statistics.stdev(sides), statistics.fmean(sides)
        elif "side" in cols:
            notes.append(f"{name}: {len(kept)} shots, under {min_dispersion_shots}: no dispersion from this session")
        out.append(st)
    if not out:
        raise SessionImportError(f"no club in {source} has {min_shots}+ good shots")
    used = {k: header[i].strip() for k, i in cols.items()}
    return SessionImport(source=source, clubs=out, columns=used, units=units, skipped_rows=skipped, notes=notes)


def _club(st: ClubStats, old: Club | None, notes: list[str]) -> Club:
    """Profile club from session stats; anything the session lacks keeps the old profile's value."""
    def keep(new: float | None, old_v: float | None, lo: float, hi: float, label: str) -> float | None:
        if new is not None and not lo < new < hi:
            notes.append(f"{st.name}: {label} {new:.0f} is out of range, not used")
            new = None
        return new if new is not None else old_v

    o = old.model_dump() if old else {}
    total = st.total if st.total is not None and st.total >= st.carry else o.get("total_yards")
    if total is not None and total < st.carry:  # an old total shorter than the new carry is stale
        total = None
    return Club(
        name=st.name,
        carry_yards=round(st.carry, 1),
        total_yards=_r(total, 1),
        apex_ft=_r(keep(st.apex_ft, o.get("apex_ft"), 0, 300, "apex ft"), 0),
        land_angle_deg=_r(keep(st.land_angle, o.get("land_angle_deg"), 15, 75, "landing angle"), 1),
        carry_sd_yards=_r(st.carry_sd if st.carry_sd is not None else o.get("carry_sd_yards"), 1),
        side_sd_yards=_r(st.side_sd if st.side_sd is not None else o.get("side_sd_yards"), 1),
        side_bias_yards=_r(st.side_bias if st.side_bias is not None else o.get("side_bias_yards", 0.0), 1) or 0.0,
        launch_deg=_r(keep(st.launch, o.get("launch_deg"), 0, 60, "launch angle"), 1),
        spin_rpm=_r(keep(st.spin, o.get("spin_rpm"), 0, 15000, "spin"), -1),
    )


def _r(v: float | None, nd: int) -> float | None:
    return None if v is None else float(round(v, nd))


def build_profile(session: SessionImport, measured: CarryReference, *, base: PlayerProfile | None = None,
                  name: str | None = None) -> tuple[PlayerProfile, list[str]]:
    """A profile with the session's clubs. With `base`, its other settings and any clubs the session
    didn't hit are kept, and fields the export lacks (e.g. landing angle) keep the old values."""
    notes: list[str] = []
    old = {club_key(canonical_club(c.name) or c.name): c for c in base.clubs} if base else {}
    clubs, hit = [], set()
    for st in session.clubs:
        k = club_key(st.name)
        hit.add(k)
        clubs.append(_club(st, old.get(k), notes))
    kept = [c for k, c in old.items() if k not in hit]
    if kept:
        notes.append(f"not in this session, kept from the old profile: {', '.join(c.name for c in kept)} "
                     "(these were measured under the old carries_measured)")
    clubs += kept
    p = PlayerProfile(name=name or (base.name if base else "me"), tee_set=base.tee_set if base else None,
                      home_course=base.home_course if base else None, carries_measured=measured, clubs=clubs)
    return p, notes


def profile_yaml(p: PlayerProfile, session: SessionImport | None = None) -> str:
    """The profile as YAML in the same layout as data/players/me.yaml: one line per club.
    With `session`, the header names it and each imported club notes its shot count."""
    by_name = {c.name: c for c in session.clubs} if session else {}
    head = ([f"# Player profile. Clubs from {session.source}, imported {date.today().isoformat()}:"] if session
            else [f"# Player profile, saved {date.today().isoformat()}."])
    head += ["# carry/total/apex/angles/spin are typical (median) shots; carry_sd/side_sd are 1 standard",
             "# deviation and side_bias the mean miss (+ right). Edit here or in the caddie UI (Bag & profile).",
             ""]
    top = {k: v for k, v in p.model_dump(exclude={"clubs", "carries_measured"}).items() if v is not None}
    cm = p.carries_measured.model_dump(exclude_none=True) if p.carries_measured else None
    body = yaml.safe_dump(top, sort_keys=False)
    if cm:
        body += "carries_measured: " + yaml.safe_dump(cm, default_flow_style=True, sort_keys=False, width=200)
    lines = ["clubs:"]
    for c in p.clubs:
        d = {k: v for k, v in c.model_dump().items() if v is not None and not (k == "side_bias_yards" and v == 0)}
        d = {k: (int(v) if isinstance(v, float) and v.is_integer() else v) for k, v in d.items()}
        flow = yaml.safe_dump(d, default_flow_style=True, sort_keys=False, width=1000).strip()
        st = by_name.get(c.name)
        note = (f"  # {st.shots} shots" + (f", {st.dropped} mishit{'s' if st.dropped != 1 else ''} dropped" if st.dropped else "")) if st \
            else "  # kept from the old profile" if session else ""
        lines.append(f"  - {flow}{note}")
    return "\n".join(head) + body + "\n" + "\n".join(lines) + "\n"
