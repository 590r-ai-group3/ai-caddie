"""Session import (launch monitor / simulator CSV -> profile clubs). Files are synthetic, shaped like
Garmin R10, TrackMan and a metric European export."""
import statistics

import pytest
from typer.testing import CliRunner

from ai_caddie.caddie.player import CarryReference, PlayerProfile
from ai_caddie.caddie.player.importer import (
    SessionImportError,
    build_profile,
    canonical_club,
    import_session,
    profile_yaml,
)
from ai_caddie.cli import app

SEVEN_CARRY = [150, 152, 148, 155, 147, 151, 149, 153, 150, 90]  # last one is a chunk
SEVEN_SIDE = [3, -2, 5, 1, -4, 6, 2, 0, 4, -30]


def garmin_csv() -> str:
    rows = ["Date,Player,Club Name,Club Type,Ball Speed,Launch Angle,Spin Rate,Apex Height,Carry Distance,"
            "Carry Deviation Distance,Total Distance",
            ",,,,[mph],[deg],[rpm],[ft],[yds],[yds],[yds]"]
    for c, s in zip(SEVEN_CARRY, SEVEN_SIDE, strict=True):
        rows.append(f"2026-11-30,me,My 7,7 Iron,112,17.5,6900,80,{c},{s},{c + 8}")
    for c in (230, 236, 228):
        rows.append(f"2026-11-30,me,Big stick,Driver,150,12.1,2700,95,{c},8,{c + 25}")
    rows.append("2026-11-30,me,Flat,Putter,5,1,100,0,4,0,5")
    rows.append("2026-11-30,me,3W,3 Wood,135,11,3500,80,205,0,220")  # only 2 shots of 3W
    rows.append("2026-11-30,me,3W,3 Wood,135,11,3500,80,207,0,222")
    return "\n".join(rows) + "\n"


def trackman_csv() -> str:
    rows = ["TrackMan session export", "Player: test", "",
            "Club,Carry,Total,Height,Land. Angle,Launch Angle,Spin Rate,Side"]
    for i in range(8):
        rows.append(f"7Iron,{150 + i},{158 + i},{27 + i % 2},{46 + i % 3},17,{6800 + 10 * i},{'L' if i % 2 else 'R'} {i}")
    for i in range(4):
        rows.append(f"PitchingWedge,{120 + i},{124 + i},29,49,24,8500,R 2")
        rows.append(f"W56,{80 + i},{82 + i},26,52,30,9800,L 1")
    rows.append(",Average,,,,,,")
    return "\n".join(rows) + "\n"


def metric_csv() -> str:
    rows = ["Club;Carry [m];Total [m];Height [m];Carry Side [m]"]
    for c in ("137,2", "138,0", "136,8"):
        rows.append(f"7 Iron;{c};145,0;25,0;-1,5")
    return "\n".join(rows) + "\n"


@pytest.fixture
def write(tmp_path):
    def _w(text: str, name: str = "session.csv"):
        p = tmp_path / name
        p.write_text(text)
        return p
    return _w


@pytest.mark.parametrize("raw,want", [
    ("Driver", "Driver"), ("7 Iron", "7i"), ("7Iron", "7i"), ("Iron 7", "7i"), ("7i", "7i"),
    ("3 Wood", "3w"), ("3-Wood", "3w"), ("4 Hybrid", "4h"), ("Hybrid4", "4h"), ("Pitching Wedge", "PW"),
    ("PitchingWedge", "PW"), ("Approach Wedge", "GW"), ("Sand Wedge", "SW"), ("LW", "LW"),
    ("56°", "56 deg"), ("W56", "56 deg"), ("52 Wedge", "52 deg"), ("Putter", None), ("", None),
    ("Average", None), ("Mini Driver", "Mini Driver"),
])
def test_canonical_club(raw, want):
    assert canonical_club(raw) == want


def test_garmin_style_units_row_mishits_and_dispersion(write):
    s = import_session(write(garmin_csv()))
    by = {c.name: c for c in s.clubs}
    assert list(by) == ["7i", "Driver"]  # putter skipped, 3W has too few shots
    assert any("3w: only 2 good shots" in n for n in s.notes)
    seven = by["7i"]
    good_c, good_s = SEVEN_CARRY[:-1], SEVEN_SIDE[:-1]
    assert (seven.shots, seven.dropped) == (9, 1)
    assert seven.carry == statistics.median(good_c)
    assert seven.carry_sd == pytest.approx(statistics.stdev(good_c))
    assert seven.side_sd == pytest.approx(statistics.stdev(good_s))
    assert seven.side_bias == pytest.approx(statistics.fmean(good_s))
    assert (seven.apex_ft, seven.launch, seven.spin) == (80, 17.5, 6900)
    assert by["Driver"].carry_sd is None  # 3 shots: no dispersion
    assert s.columns["club"] == "Club Type" and s.units["distance"].startswith("yd (file)")


def test_trackman_style_preamble_lr_side_and_heights_in_yards(write):
    s = import_session(write(trackman_csv()), min_dispersion_shots=8)
    by = {c.name: c for c in s.clubs}
    assert set(by) == {"7i", "PW", "56 deg"}
    assert by["7i"].apex_ft == pytest.approx(statistics.median([27 + i % 2 for i in range(8)]) * 3)
    assert "guessed" in s.units["height"]
    sides = [(-i if i % 2 else i) for i in range(8)]
    assert by["7i"].side_bias == pytest.approx(statistics.fmean(sides))
    assert by["7i"].land_angle == statistics.median([46 + i % 3 for i in range(8)])


def test_metric_semicolon_decimal_comma(write):
    s = import_session(write(metric_csv()))
    seven = s.clubs[0]
    assert seven.carry == pytest.approx(137.2 / 0.9144)
    assert seven.total == pytest.approx(145.0 / 0.9144)
    assert seven.apex_ft == pytest.approx(25.0 / 0.3048)


def test_flags_override_units_and_side_sign(write):
    s = import_session(write(garmin_csv()), distance_units="m", left_positive=True)
    seven = next(c for c in s.clubs if c.name == "7i")
    assert seven.carry == pytest.approx(statistics.median(SEVEN_CARRY[:-1]) / 0.9144)
    assert seven.side_bias == pytest.approx(-statistics.fmean(SEVEN_SIDE[:-1]) / 0.9144)


def test_no_club_or_carry_column(write):
    with pytest.raises(SessionImportError, match="club column and a carry column"):
        import_session(write("Date,Ball Speed\n2026-11-30,120\n"))


BASE = """
name: brandon
tee_set: white
home_course: Cedar Hills Golf Club
carries_measured: {elevation_m: 0, temperature_c: 15}
clubs:
  - {name: 7 Iron, carry_yards: 140, apex_ft: 70, land_angle_deg: 45, carry_sd_yards: 9, side_sd_yards: 10}
  - {name: 9i, carry_yards: 125, apex_ft: 75}
"""


def test_merge_into_existing_profile_and_yaml_round_trip(write, tmp_path):
    base = PlayerProfile.model_validate(__import__("yaml").safe_load(BASE))
    s = import_session(write(garmin_csv()))
    measured = CarryReference(description="R10, Cedar Hills range", elevation_m=1500, temperature_c=20)
    p, notes = build_profile(s, measured, base=base)
    assert (p.name, p.tee_set, p.home_course) == ("brandon", "white", "Cedar Hills Golf Club")
    seven = p.club("7i")
    assert seven.carry_yards == 150 and seven.apex_ft == 80
    assert seven.land_angle_deg == 45  # the export has no landing angle: old value kept
    assert seven.carry_sd_yards == pytest.approx(statistics.stdev(SEVEN_CARRY[:-1]), abs=0.05)
    assert p.club("9i").carry_yards == 125  # not in the session: kept
    assert any("kept from the old profile: 9i" in n for n in notes)
    assert p.carries_measured.elevation_m == 1500

    out = tmp_path / "me.yaml"
    out.write_text(profile_yaml(p, s))
    again = PlayerProfile.from_yaml(out)
    assert again.model_dump() == p.model_dump()
    assert "# 9 shots, 1 mishit dropped" in out.read_text()


def test_cli_writes_profile_and_refuses_to_overwrite(write, tmp_path):
    src, out = write(garmin_csv()), tmp_path / "players" / "new.yaml"
    args = ["player", "import", str(src), "-o", str(out), "--elevation-m", "1500", "--temp-c", "20"]
    r = CliRunner().invoke(app, args)
    assert r.exit_code == 0, r.output
    assert PlayerProfile.from_yaml(out).club("Driver").carry_yards == 230
    r = CliRunner().invoke(app, args)
    assert r.exit_code == 1 and "--overwrite" in r.output
