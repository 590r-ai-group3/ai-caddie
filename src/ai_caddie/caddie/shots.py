"""Shot log: record where each shot is hit from on the course, and learn the bag from it.

Live use, on a phone: at the ball, the golfer logs "hit 7i from here" (GPS position). The
next shot's position (or "on the green" / "holed") is where that ball finished, so each
shot gets measured when the next one starts:

- actual yards (start -> finish, so carry + roll) and, from the plays-like model, the
  same shot in the air its numbers are measured in ("standard" yards): a downhill,
  downwind 7-iron that went 165 might be a 150 7-iron. That keeps rounds in different
  weather and at different courses comparable;
- side and long/short miss against where the caddie said to aim (when the golfer aimed there).

`learn` then blends the shots into the profile club by club. Each club's numbers count as
`prior_shots` shots, so a handful of shots nudges them and a few dozen mostly replace them.
On-course shots measure where the ball STOPPED: the blend moves carry and total together
by the same amount and keeps the club's roll as it was.

Rounds are JSON files in data/shots/ (gitignored): the golfer's own data, kept locally.
"""
from __future__ import annotations

import json
import math
import statistics
import uuid
from datetime import datetime
from pathlib import Path
from typing import TYPE_CHECKING, Literal

from pydantic import BaseModel, Field
from shapely.geometry import Point

from .player import Club, PlayerProfile, club_key

if TYPE_CHECKING:
    from .agent.tools import CaddieContext

YD = 0.9144
SHOTS_DIR = Path("data/shots")

Lie = Literal["tee", "fairway", "rough", "bunker", "green", "other"]
EndHow = Literal["next_shot", "on_green", "holed", "unknown"]
LEARN_LIES = {"tee", "fairway"}  # full shots from a clean lie; rough/bunker shots fly shorter


class Shot(BaseModel):
    id: str
    hole: str
    club: str
    start: tuple[float, float]  # lat, lon
    start_accuracy_m: float | None = None  # GPS accuracy, when the position came from GPS
    lie: Lie = "fairway"
    aim: tuple[float, float] | None = None  # where the caddie said to aim
    followed_aim: bool = True
    hit_at: str
    # Filled in when the next shot (or "on the green" / "holed") says where the ball finished.
    end: tuple[float, float] | None = None
    end_accuracy_m: float | None = None
    end_how: EndHow | None = None
    actual_yards: float | None = None
    standard_yards: float | None = None  # plays-like of the same shot: in the profile's measured air
    side_yards: float | None = None  # + right of the aim line
    long_yards: float | None = None  # + past the aim point
    excluded: bool = False
    note: str | None = None

    @property
    def open(self) -> bool:
        return self.end_how is None


class Round(BaseModel):
    id: str
    course: str | None = None
    config: str | None = None
    player: str
    started_at: str
    ended_at: str | None = None
    shots: list[Shot] = Field(default_factory=list)

    @property
    def open_shot(self) -> Shot | None:
        return self.shots[-1] if self.shots and self.shots[-1].open else None


def _now() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")


class ShotLog:
    """The rounds on disk, and the round being played."""

    def __init__(self, directory: str | Path = SHOTS_DIR) -> None:
        self.dir = Path(directory)

    def _path(self, round_id: str) -> Path:
        return self.dir / f"{round_id}.json"

    def rounds(self) -> list[Round]:
        if not self.dir.is_dir():
            return []
        return [Round.model_validate_json(p.read_text()) for p in sorted(self.dir.glob("*.json"))]

    def current(self) -> Round | None:
        live = [r for r in self.rounds() if r.ended_at is None]
        return live[-1] if live else None

    def save(self, r: Round) -> None:
        self.dir.mkdir(parents=True, exist_ok=True)
        tmp = self._path(r.id).with_suffix(".tmp")
        tmp.write_text(r.model_dump_json(indent=1))
        tmp.replace(self._path(r.id))

    def start(self, player: str, course: str | None, config: str | None) -> Round:
        for r in self.rounds():  # one round at a time
            if r.ended_at is None:
                self.end(r)
        r = Round(id=datetime.now().strftime("%Y-%m-%d-%H%M%S"), course=course, config=config, player=player,
                  started_at=_now())
        self.save(r)
        return r

    def end(self, r: Round) -> Round:
        if (s := r.open_shot) is not None:
            s.end_how, s.note = "unknown", "round ended before the ball was found"
        r.ended_at = _now()
        self.save(r)
        return r


# ---- measuring a shot ----
def _local(ctx: CaddieContext, ll: tuple[float, float]) -> Point:
    return Point(*ctx.course.projector.to_local(*ll))


def detect_lie(ctx: CaddieContext, hole: str, ll: tuple[float, float]) -> Lie:
    from .agent.tools import _on_tee
    from .course.strategy import ground_at

    h = ctx.course.hole(hole)
    p = _local(ctx, ll)
    if _on_tee(h, p):
        return "tee"
    kind = ground_at(h, p)
    return {"fairway": "fairway", "rough": "rough", "trees": "rough", "bunker": "bunker",
            "green": "green"}.get(kind, "other")  # type: ignore[return-value]


def close_shot(ctx: CaddieContext, s: Shot, end: tuple[float, float] | None, how: EndHow,
               accuracy_m: float | None = None) -> Shot:
    """Record where the ball finished and measure the shot."""
    s.end_how, s.end, s.end_accuracy_m = how, end, accuracy_m
    if end is None:
        return s
    from .course.plays_like import shot_plays_like

    a, b = _local(ctx, s.start), _local(ctx, end)
    s.actual_yards = round(a.distance(b) / YD, 1)
    if s.aim is not None:
        t = _local(ctx, s.aim)
        n = math.hypot(t.x - a.x, t.y - a.y) or 1.0
        ux, uy = (t.x - a.x) / n, (t.y - a.y) / n
        vx, vy = b.x - a.x, b.y - a.y
        s.side_yards = round((vx * uy - vy * ux) / YD, 1)  # right of the line of play is +
        s.long_yards = round((vx * ux + vy * uy - n) / YD, 1)
    try:
        h = ctx.course.hole(s.hole)
        r = shot_plays_like(ctx.course, h, ctx.player, ctx.weather(), ctx.elevation, ball=a, target=b,
                            club=ctx.player.club(s.club), config=ctx.config)
        s.standard_yards = round(r.plays_like.plays_like_yards, 1)
    except Exception as err:  # noqa: BLE001 - weather/elevation down: keep the raw distance
        s.note = f"not adjusted for conditions ({type(err).__name__}: {err})"
    return s


def hit(ctx: CaddieContext, r: Round, hole: str, club: str, start: tuple[float, float] | None,
        accuracy_m: float | None = None, lie: Lie | None = None, aim: tuple[float, float] | None = None,
        followed_aim: bool = True) -> Shot:
    """Log a shot from `start` (None: the player's tee). The open shot before it finishes here."""
    from .course.queries import tee_position

    h = ctx.course.hole(hole)
    ctx.player.club(club)  # must be in the bag
    if start is None:
        start = ctx.course.projector.to_latlon(*tee_position(h, ctx.player.tee_set).coords[0])
        accuracy_m = None
    prev = r.open_shot
    if prev is not None:
        if prev.hole == h.ref:
            close_shot(ctx, prev, start, "next_shot", accuracy_m)
        else:  # a new hole: we don't know where the last ball on the old one finished
            close_shot(ctx, prev, None, "unknown")
            prev.note = "next shot was on another hole"
    s = Shot(id=uuid.uuid4().hex[:8], hole=h.ref, club=ctx.player.club(club).name, start=tuple(start),  # type: ignore[arg-type]
             start_accuracy_m=accuracy_m, lie=lie or detect_lie(ctx, h.ref, start), aim=aim,
             followed_aim=followed_aim, hit_at=_now())
    r.shots.append(s)
    return s


def finish(ctx: CaddieContext, r: Round, how: Literal["on_green", "holed"], at: tuple[float, float] | None,
           accuracy_m: float | None = None) -> Shot:
    """The open shot finished on the green (at the golfer's position) or in the hole."""
    s = r.open_shot
    if s is None:
        raise ValueError("no shot in the air: log a shot first")
    if how == "holed":
        pin = ctx.course.hole(s.hole).pin
        at, accuracy_m = ctx.course.projector.to_latlon(pin.x, pin.y), None
    elif at is None:
        raise ValueError("where did it stop? mark the ball on the map or use your location")
    return close_shot(ctx, s, at, how, accuracy_m)


# ---- learning ----
class ClubLearning(BaseModel):
    club: str
    shots: int  # used
    dropped: int  # mishits / outliers
    standard_yards: float | None = None  # median, in the profile's measured air
    change_yards: float = 0.0  # applied to carry and total
    side_sd_yards: float | None = None
    carry_sd_yards: float | None = None
    side_bias_yards: float | None = None


def usable(s: Shot, min_yards: float, max_accuracy_m: float) -> bool:
    acc = [a for a in (s.start_accuracy_m, s.end_accuracy_m) if a is not None]
    return (not s.excluded and s.end_how in {"next_shot", "on_green", "holed"} and s.actual_yards is not None
            and s.actual_yards >= min_yards and s.lie in LEARN_LIES and all(a <= max_accuracy_m for a in acc))


def learn(player: PlayerProfile, rounds: list[Round], *, prior_shots: float = 10.0, min_yards: float = 50.0,
          max_accuracy_m: float = 20.0, mishit_fraction: float = 0.75,
          min_dispersion_shots: int = 8) -> tuple[PlayerProfile, list[ClubLearning], list[str]]:
    """The profile with on-course shots blended in, what changed per club, and notes."""
    by: dict[str, list[Shot]] = {}
    for r in rounds:
        for s in r.shots:
            if usable(s, min_yards, max_accuracy_m):
                by.setdefault(club_key(s.club), []).append(s)
    out: list[ClubLearning] = []
    notes: list[str] = []
    clubs: list[Club] = []
    k = prior_shots
    for c in player.clubs:
        shots = by.pop(c.key, [])
        dist = [s.standard_yards if s.standard_yards is not None else s.actual_yards for s in shots]
        if not shots:
            clubs.append(c)
            continue
        ref = c.total_yards or c.carry_yards
        # Mishits: well short of the club's typical shot. With only a few shots their own median
        # can be a mishit, so judge those against the profile's number instead.
        typical = statistics.median(dist) if len(dist) >= 5 else ref  # type: ignore[type-var]
        keep = [(s, d) for s, d in zip(shots, dist, strict=True) if d >= mishit_fraction * typical]  # type: ignore[operator]
        n = len(keep)
        if n == 0:
            notes.append(f"{c.name}: {len(shots)} shot{'s' if len(shots) != 1 else ''}, all well short of "
                         f"{ref:g} yd: treated as mishits")
            clubs.append(c)
            continue
        seen = statistics.median(d for _, d in keep)  # type: ignore[type-var]
        change = (n * (seen - ref)) / (k + n)  # type: ignore[operator]
        lc = ClubLearning(club=c.name, shots=n, dropped=len(shots) - n, standard_yards=round(seen, 1),  # type: ignore[arg-type]
                          change_yards=round(change, 1))
        upd: dict[str, float | None] = {"carry_yards": round(c.carry_yards + change, 1)}
        if c.total_yards is not None:
            upd["total_yards"] = round(c.total_yards + change, 1)
        sides = [s.side_yards for s, _ in keep if s.followed_aim and s.side_yards is not None]
        if len(sides) >= min_dispersion_shots:
            obs_sd, obs_bias = statistics.stdev(sides), statistics.fmean(sides)
            upd["side_sd_yards"] = round(_blend_sd(c.side_sd_yards, obs_sd, k, len(sides)), 1)
            upd["side_bias_yards"] = round((k * c.side_bias_yards + len(sides) * obs_bias) / (k + len(sides)), 1)
            lc.side_sd_yards, lc.side_bias_yards = round(obs_sd, 1), round(obs_bias, 1)
        if n >= min_dispersion_shots:
            obs = statistics.stdev(d for _, d in keep)  # type: ignore[type-var]
            upd["carry_sd_yards"] = round(_blend_sd(c.carry_sd_yards, obs, k, n), 1)
            lc.carry_sd_yards = round(obs, 1)
        elif sides or n:
            notes.append(f"{c.name}: {n} shot{'s' if n != 1 else ''}; spread needs {min_dispersion_shots}+")
        clubs.append(c.model_copy(update=upd))
        out.append(lc)
    for shots in by.values():
        notes.append(f"{shots[0].club}: {len(shots)} shots logged but the club isn't in the bag")
    total, used = sum(len(r.shots) for r in rounds), sum(c.shots for c in out)
    if total > used:
        notes.append(f"{total - used} of {total} logged shots not used: under {min_yards:.0f} yd, from rough/bunker, "
                     "excluded, GPS too rough, mishits, or finish unknown")
    # Re-validate: the profile sorts clubs and checks total >= carry.
    return PlayerProfile.model_validate({**player.model_dump(), "clubs": [c.model_dump() for c in clubs]}), out, notes


def _blend_sd(prior: float | None, observed: float, k: float, n: int) -> float:
    """Pooled spread: the profile's (worth k shots) with the observed one (n shots)."""
    if prior is None:
        return observed
    return math.sqrt((k * prior**2 + n * observed**2) / (k + n))


def round_summary(r: Round) -> dict:
    """What the UI shows: the round and its shots."""
    d = json.loads(r.model_dump_json())
    d["open_shot"] = r.open_shot.id if r.open_shot else None
    return d
