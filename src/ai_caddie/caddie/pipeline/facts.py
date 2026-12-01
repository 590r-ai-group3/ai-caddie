"""Code stages: resolve the question, run the tools it needs, and boil their JSON down to a short fact sheet.

The fact sheet is what the later agents see instead of raw tool output: a
dozen labelled lines, every number already rounded the way a caddie would
say it, and any difference worth mentioning ("plays 6 yd shorter")
pre-computed so no agent has to subtract.
"""
from __future__ import annotations

import json
import re
from typing import Any

from ..agent.tools import CaddieContext, run_tool
from ..lie import LieBag, read_lie, worse
from ..player import club_key
from .models import Resolved, RoundState, ShotQuery

MAX_HAZARDS = 5


def sanity(q: ShotQuery, text: str, state: RoundState) -> ShotQuery:
    """Catch the intake misreads seen in testing, in code."""
    fix: dict[str, Any] = {}
    # "145 left" (to go) read as 145 yd left of the line
    if q.yards_out and q.offset_yards and abs(abs(q.offset_yards) - q.yards_out) < 1:
        fix["offset_yards"] = None
    # "go for it or lay up?" read as a new tee shot, mid-hole, without the word "tee"
    mid_hole = state.yards_out is not None or state.lat is not None
    if (q.position == "tee" and mid_hole and (q.hole in (None, state.hole))
            and not re.search(r"\btee|drive\b|off the", text, re.IGNORECASE)):
        fix.update(position="same", intent="shot_advice" if q.intent == "tee_plan" else q.intent)
    # the lie and trees, read by keyword too: a small model often leaves them out ("it's deep in the rough")
    lie, blocked = read_lie(text)
    if worse(q.lie, lie) != q.lie:
        fix["lie"] = lie
    if blocked != "none" and q.blocked == "none":
        fix["blocked"] = blocked
    return q.model_copy(update=fix) if fix else q


def resolve(q: ShotQuery, state: RoundState, ctx: CaddieContext, ball: dict[str, float] | None = None) -> Resolved:
    """Fill the query in from the round state, apply relative moves, and decide if we must ask instead.
    The lie goes with the ball: said now, or kept from the last question when the ball hasn't moved."""
    r = _resolve(q, state, ctx, ball)
    a = r.tool_args
    if r.clarify is None and any(a.get(k) is not None for k in ("yards_out", "lat")):  # a ball mid-hole
        here = (a.get("yards_out"), a.get("lat"), a.get("lon")) == (state.yards_out, state.lat, state.lon)
        keep = r.hole == state.hole and (here or q.position == "same")
        r.lie = q.lie if q.lie != "unknown" else (state.lie if keep else "unknown")
        r.blocked = q.blocked if q.blocked != "none" else (state.blocked if keep else "none")
    return r


def _resolve(q: ShotQuery, state: RoundState, ctx: CaddieContext, ball: dict[str, float] | None) -> Resolved:
    hole = (q.hole or "").strip().lstrip("#") or state.hole
    if q.intent == "club_check" and q.club and hole is None and q.position == "unknown" and not ball:
        q = q.model_copy(update={"intent": "bag"})  # "how far does my 8 iron go?" with no shot in play
    if q.intent in {"bag", "conditions", "rules", "other"}:
        return Resolved(q.intent, hole, {})
    if hole is None:
        return Resolved(q.intent, None, {}, clarify="Which hole are you on?")
    if hole not in ctx.course.holes:
        return Resolved(q.intent, hole, {}, clarify=f"I don't have a hole {hole}. Which hole are you on?")
    club = _bag_club(ctx, q.club) if q.club else None
    if q.club and club is None:
        names = ", ".join(c.name for c in ctx.player.clubs)
        return Resolved(q.intent, hole, {}, clarify=f"I don't see a {q.club} in your bag ({names}). Which club?")
    if q.intent == "hole_info":
        return Resolved(q.intent, hole, {}, club=club)

    none = {"yards_out": None, "offset_yards": None, "lat": None, "lon": None}
    same_hole = hole == state.hole
    pos = q.position
    if q.yards_delta and same_hole and state.yards_out is not None:
        pos = "same"  # a relative move: code applies it, even if the model also did the sum itself
    if pos == "map" or (pos == "unknown" and ball):
        if not ball:
            return Resolved(q.intent, hole, {}, clarify="Mark your ball on the map, or tell me how far out you are.")
        return Resolved(q.intent, hole, none | {"lat": ball["lat"], "lon": ball["lon"]}, club=club)
    if pos == "yards_out" and q.yards_out:
        return Resolved(q.intent, hole, none | {"yards_out": q.yards_out, "offset_yards": q.offset_yards}, club=club)
    if pos == "tee" or q.intent == "tee_plan" or (not same_hole and pos in {"same", "unknown"}):
        # A new hole with no position given starts on the tee ("Hole 3 now, what's the club?").
        return Resolved(q.intent, hole, dict(none), club=club)
    if pos in {"same", "unknown"} and same_hole and (state.yards_out is not None or state.lat is not None
                                                     or pos == "same"):
        if state.lat is not None:
            return Resolved(q.intent, hole, none | {"lat": state.lat, "lon": state.lon}, club=club)
        if state.yards_out is None:  # still on the tee
            return Resolved(q.intent, hole, dict(none), club=club)
        out = state.yards_out + (q.yards_delta or 0.0)  # code does the arithmetic, not the model
        off = q.offset_yards if q.offset_yards is not None else state.offset_yards
        return Resolved(q.intent, hole, none | {"yards_out": out, "offset_yards": off}, club=club)
    return Resolved(q.intent, hole, {}, club=club,
                    clarify=f"Where's the ball on {hole}: on the tee, or how far from the pin?")


def remember(state: RoundState, r: Resolved) -> None:
    if r.hole and r.clarify is None and (r.hole != state.hole or r.tool_args):
        state.hole = r.hole
        state.yards_out = r.tool_args.get("yards_out")
        state.offset_yards = r.tool_args.get("offset_yards")
        state.lat, state.lon = r.tool_args.get("lat"), r.tool_args.get("lon")
        state.lie, state.blocked = r.lie, r.blocked


def _bag_club(ctx: CaddieContext, name: str) -> str | None:
    from ..grounding import club_mentions

    key = club_key(name)
    for c in ctx.player.clubs:
        if c.key == key:
            return c.name
    hits = club_mentions(name, [c.name for c in ctx.player.clubs])
    return hits[0] if hits else None


def gather(ctx: CaddieContext, r: Resolved, distances_only: bool = False,
           lie: LieBag | None = None) -> list[tuple[str, dict[str, Any], str, bool]]:
    """Run the tools this kind of question needs (fixed per intent: no model picks tools here).

    `distances_only` (competition mode): the shot or hole overview, cut down to distance and direction.
    `lie`: ctx already carries the lie's bag; an asked club it rules out isn't run (the sheet says why)."""
    pos = r.tool_args
    if distances_only:
        return _distances(ctx, r)
    if lie is not None and r.club and r.club not in lie.clubs:
        r = Resolved(r.intent, r.hole, r.tool_args, club=None, lie=r.lie, blocked=r.blocked)
    plan: list[tuple[str, dict[str, Any]]] = {
        "shot_advice": [("shot", {"hole": r.hole, **pos, "club": None}), ("aim", {"hole": r.hole, **pos})],
        "tee_plan": [("hole_overview", {"hole": r.hole}), ("aim", {"hole": r.hole, **pos})],
        "club_check": [("shot", {"hole": r.hole, **pos, "club": r.club}), ("aim", {"hole": r.hole, **pos})],
        "hole_info": [("hole_overview", {"hole": r.hole})],
        "bag": [("bag", {})],
        "conditions": [("conditions", {"refresh": False})],
        "rules": [],
        "other": [],
    }[r.intent]
    if r.intent == "shot_advice" and r.club:  # "160 out on 4, is it a 7?"
        plan.append(("shot", {"hole": r.hole, **pos, "club": r.club}))
    out = []
    for name, args in plan:
        text, err = run_tool(ctx, name, args)
        if name == "aim" and not err:
            d = json.loads(text)
            d.pop("_ellipses", None)
            text = json.dumps(d)
        out.append((name, args, text, err))
    return out


def _distances(ctx: CaddieContext, r: Resolved) -> list[tuple[str, dict[str, Any], str, bool]]:
    from ..competition import overview_distances, shot_distances

    if r.intent in {"tee_plan", "hole_info"}:
        name, args, strip = "hole_overview", {"hole": r.hole}, overview_distances
    else:
        name, args, strip = "shot", {"hole": r.hole, **r.tool_args, "club": None}, shot_distances
    text, err = run_tool(ctx, name, args)
    return [(name, args, text if err else json.dumps(strip(json.loads(text))), err)]


# ---- fact sheet ------------------------------------------------------------------

def _yd(x: float | None) -> str:
    return "?" if x is None else f"{x:.0f}"


def _signed(x: float) -> str:
    return f"{x:+.0f}"


def _carry(ctx: CaddieContext, name: str | None) -> str:
    if not name:
        return ""
    c = ctx.player.club(name)
    return f"{name} (carry {_yd(c.carry_yards)})"


def _hazards(hz: list[dict[str, Any]]) -> list[str]:
    lines = []
    for z in sorted(hz, key=lambda z: z["front_yards"])[:MAX_HAZARDS]:
        what = z.get("name") or z["kind"].replace("_", " ")
        if z.get("penalty_area_color"):
            what += f" ({z['penalty_area_color']} penalty area)"
        where = "across the line" if z["side"] == "crosses" else (
            f"{z['side']}, {_yd(z['nearest_lateral_yards'])} yd off the line")
        lines.append(f"  - {what}: {where}, {_yd(z['front_yards'])} to {_yd(z['back_yards'])} yd away")
    return lines


def _plays_like(p: dict[str, Any], label: str) -> list[str]:
    diff = p["plays_like_yards"] - p["actual_yards"]
    parts = []
    if abs(p["elevation_yards"]) >= 0.5:
        slope = "uphill" if p["elevation_change_ft"] >= 0 else "downhill"
        parts.append(f"elevation {_signed(p['elevation_yards'])} yd ({abs(p['elevation_change_ft']):.0f} ft {slope})")
    if abs(p["wind_yards"]) >= 0.5:
        into = "into you" if p["headwind_mph"] > 0 else "helping"
        parts.append(f"wind {_signed(p['wind_yards'])} yd ({abs(p['headwind_mph']):.0f} mph {into})")
    if abs(p["air_yards"]) >= 0.5:
        parts.append(f"air/altitude {_signed(p['air_yards'])} yd")
    head = f"{label}: {_yd(p['actual_yards'])} yd actual, plays like {_yd(p['plays_like_yards'])} yd"
    if abs(diff) < 0.5 and not parts:
        return [head + "."]
    longer = "longer" if diff > 0 else "shorter"
    return [f"{head} ({abs(diff):.0f} yd {longer}): " + ", ".join(parts) + "."]


def _club_line(ctx: CaddieContext, c: dict[str, Any], label: str) -> str:
    if c["out_of_range"]:
        return f"{label}: out of reach in one shot (longest club {_carry(ctx, c['club'])})."
    spare = c["margin_yards"]
    fit = f"{abs(spare):.0f} yd {'to spare' if spare >= 0 else 'short of the number'}"
    line = f"{label}: {_carry(ctx, c['club'])}, {fit}."
    nb = [x for x in (c.get("shorter") and f"shorter {_carry(ctx, c['shorter'])}",
                      c.get("longer") and f"longer {_carry(ctx, c['longer'])}") if x]
    return line + (" Neighbours: " + ", ".join(nb) + "." if nb else "")


def _wind_line(cross: float | None) -> str | None:
    if cross is None or abs(cross) < 1:
        return None
    return f"Crosswind {abs(cross):.0f} mph, pushes the ball {'right' if cross > 0 else 'left'}."


def facts_shot(ctx: CaddieContext, d: dict[str, Any], with_club: bool, distances_only: bool = False) -> list[str]:
    """`distances_only`: competition mode, just what a rangefinder would say (no plays-like, club or wind)."""
    w = d["where"]
    lines = []
    if d["position"] == "tee":
        lines.append(f"Hole {d['hole']}, par {d['par']}. Ball: on the tee, {_yd(w['to_pin_yards'])} yd to the pin.")
    else:
        side = "on the hole line" if w["side"] == "on_line" else f"{abs(w['offset_yards']):.0f} yd {w['side']} of the hole line"
        lines.append(f"Hole {d['hole']}, par {d['par']}. Ball: {_yd(w['to_pin_yards'])} yd to the pin, {side}.")
    if not distances_only:
        lines += _plays_like(d["plays_like"], "To the pin")
        lines.append(_club_line(ctx, d["club"], "Club for the asked club" if with_club else "Club for the pin distance"))
    if g := d.get("green"):
        lines.append(f"Green: front {_yd(g['front_yards'])}, centre {_yd(g['center_yards'])}, "
                     f"back {_yd(g['back_yards'])} yd.")
    if not distances_only and (wl := _wind_line(d.get("crosswind_mph"))):
        lines.append(wl)
    if d.get("hazards"):
        lines.append("Hazards on the way:")
        lines += _hazards(d["hazards"])
    return lines


def aim_club(d: dict[str, Any]) -> str:
    """The club an aim result says to hit (the aim tool re-picks it for the aim point on an approach)."""
    a = d["aim"]
    return a["club"] if a["mode"] != "approach" or d["club"]["out_of_range"] else d["club"]["club"]


def aim_where(d: dict[str, Any]) -> str:
    """Where an aim result points, in words (no club)."""
    a = d["aim"]
    if a["mode"] == "approach":
        off = a.get("aim_offset_from_pin_yards") or 0
        return "at the pin" if off < 1 else f"{off:.0f} yd {a['aim_side_of_line']} of the pin"
    lat = abs(a.get("aim_lateral_yards") or 0)
    side = "straight down the hole line" if lat < 1 else f"{lat:.0f} yd {a['aim_side_of_line']} of the hole line"
    return f"about {_yd(a['distance_yards'])} yd, {side}"


def chances(d: dict[str, Any]) -> dict[str, float]:
    """Landing chances as whole percents, as the fact sheet prints them."""
    return {k: round(v * 100) for k, v in d["aim"]["outcomes"].items() if v >= 0.005}


def facts_aim(ctx: CaddieContext, d: dict[str, Any], safer: bool = False) -> list[str]:
    """`safer`: the cautious target offered when the golfer asks for a safer play (labelled apart from
    the best target, which stays on the sheet above it)."""
    a = d["aim"]
    if safer:
        odds = chances(d)
        lines = [f"Safer target: {aim_where(d)} with the {aim_club(d)}.",
                 *_plays_like(d["plays_like_to_aim"], "To the safer target"),
                 _club_line(ctx, d["club"], "Club for the safer target"),
                 "Chances with the safer target (approximate): "
                 + ", ".join(f"{k.replace('_', ' ')} {v}%" for k, v in sorted(odds.items(), key=lambda kv: -kv[1])) + "."]
        return lines
    lines = []
    if a["mode"] == "approach":
        off = a.get("aim_offset_from_pin_yards") or 0
        where = "at the pin" if off < 1 else f"{off:.0f} yd {a['aim_side_of_line']} of the pin"
        # The aim tool re-picks the club for the aim point; say that one, so the sheet names one club.
        club = a["club"] if d["club"]["out_of_range"] else d["club"]["club"]
        lines.append(f"Best target: {where} with the {club}.")
    else:
        lat = abs(a.get("aim_lateral_yards") or 0)
        side = "straight down the hole line" if lat < 1 else f"{lat:.0f} yd {a['aim_side_of_line']} of the hole line"
        lines.append(f"Best target: {a['club']} to about {_yd(a['distance_yards'])} yd, {side}.")
    lines += _plays_like(d["plays_like_to_aim"], "To the target")
    lines.append(_club_line(ctx, d["club"], "Club for the target"))
    odds = {k: v for k, v in a["outcomes"].items() if v >= 0.005}
    lines.append("Chances (approximate): " + ", ".join(f"{k.replace('_', ' ')} {v * 100:.0f}%" for k, v in
                                                       sorted(odds.items(), key=lambda kv: -kv[1])) + ".")
    gain = a["baseline_cost"] - a["expected_cost"]
    lines.append(f"Versus {a['baseline']}: saves {gain:.2f} strokes on average." if gain >= 0.005
                 else f"About the same as {a['baseline']}.")
    if abs(a.get("wind_drift_yards") or 0) >= 1:
        drift = a["wind_drift_yards"]
        lines.append(f"The aim allows for the wind moving the ball {abs(drift):.0f} yd {'right' if drift > 0 else 'left'}.")
    if a.get("dispersion_source") == "default":
        lines.append("Spread used: a typical amateur's (no dispersion data in the profile).")
    return lines


def facts_overview(ctx: CaddieContext, d: dict[str, Any]) -> list[str]:
    """Without `elevation_tee_to_green_ft` (competition mode strips it) the elevation goes unsaid."""
    to_pin = f"From the tee: {_yd(d['to_pin_yards'])} yd to the pin"
    if (elev := d.get("elevation_tee_to_green_ft")) is not None:
        to_pin += f"; green is {abs(elev):.0f} ft {'above' if elev >= 0 else 'below'} the tee"
    lines = [f"Hole {d['hole']}, par {d['par']}" + (f", handicap {d['handicap']}" if d.get("handicap") else "")
             + (f", {d['card_yards']} yd on the card from the {d['tee_set']} tees" if d.get("card_yards") else "") + ".",
             to_pin + "."]
    if g := d.get("green"):
        lines.append(f"Green from the tee: front {_yd(g['front_yards'])}, centre {_yd(g['center_yards'])}, "
                     f"back {_yd(g['back_yards'])} yd.")
    for b in d.get("doglegs") or []:
        lines.append(f"Dogleg {b['direction']} ({b['turn_deg']:.0f} degree turn), corner {_yd(b['from_start_yards'])} yd "
                     f"from the tee, then {_yd(b['corner_to_green_yards'])} yd to the green.")
    if not d.get("doglegs"):
        lines.append("The hole runs straight.")
    if d.get("hazards_from_tee"):
        lines.append(f"Hazards within {d['hazard_search_yards']} yd of the tee:")
        lines += _hazards(d["hazards_from_tee"])
    return lines


def facts_bag(d: dict[str, Any]) -> list[str]:
    parts = []
    for c in d["clubs"]:
        s = f"{c['name']} {_yd(c['carry_yards'])}"
        if c.get("total_yards"):
            s += f" (total {_yd(c['total_yards'])})"
        parts.append(s)
    return ["Carries: " + ", ".join(parts) + "."]


def facts_conditions(d: dict[str, Any]) -> list[str]:
    f = d["temperature_c"] * 9 / 5 + 32
    gust = f", gusts {d['wind_gusts_10m_mph']:.0f}" if d.get("wind_gusts_10m_mph") else ""
    return [f"Weather ({d['time']}): {f:.0f} F, humidity {d['relative_humidity_pct']:.0f}%, "
            f"wind {d['wind_speed_10m_mph']:.0f} mph{gust} from {d['wind_from_deg']:.0f} degrees (true)."]


def fact_sheet(ctx: CaddieContext, r: Resolved, outputs: list[tuple[str, dict[str, Any], str, bool]],
               distances_only: bool = False, lie: LieBag | None = None) -> str:
    """`lie`: the lie's bag (ctx carries it too); its lines go first, so every number below reads with it."""
    lines: list[str] = []
    notes: list[str] = []
    if lie is not None and not distances_only:
        lines += lie.fact_lines()
        if r.club and r.club not in lie.clubs:
            lines.append(f"Asked about the {r.club}: it won't get the ball out from here.")
    for name, args, text, err in outputs:
        d = json.loads(text)
        if err:
            lines.append(f"({name} failed: {d.get('error')})")
            continue
        if name == "shot":
            lines += facts_shot(ctx, d, with_club=bool(args.get("club")), distances_only=distances_only)
        elif name == "aim":
            lines += facts_aim(ctx, d)
        elif name == "hole_overview":
            lines += facts_overview(ctx, d)
            notes += d.get("data_warnings") or []
        elif name == "bag":
            lines += facts_bag(d)
            notes += d.get("profile_gaps") or []
        elif name == "conditions":
            lines += facts_conditions(d)
        notes += [n for n in d.get("notes") or [] if "dispersion" not in n and "aim allows" not in n]
    seen: set[str] = set()
    uniq = [n for n in notes if not (n in seen or seen.add(n))]
    if uniq:
        lines.append("Data notes: " + "; ".join(uniq))
    # The same line can come from two tools (e.g. the hazards list); keep the first.
    seen.clear()
    return "\n".join(x for x in lines if not (x in seen or seen.add(x)))
