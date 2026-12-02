"""Local web UI: the course map, hole and shot numbers, and the caddie chat.

    uv run python -m ai_caddie.caddie.ui              # then open http://127.0.0.1:8765

Chat goes through Claude Code's /caddie command (your Claude subscription) when
the Claude Code CLI can be found, or through the Anthropic API when
ANTHROPIC_API_KEY is set and --chat api is given. The map and numbers work
without either.

Binds to 127.0.0.1 by default: it runs tools and Claude Code on this machine.

    uv run python -m ai_caddie.caddie.ui --phone      # also reachable from a phone on the same Wi-Fi

--phone listens on the local network and requires a secret key, which is in the
link it prints (open that link once on the phone; a cookie remembers it).
Phone GPS ("Use my location") needs HTTPS: pass --cert/--key (e.g. made with mkcert).
"""
from __future__ import annotations

import argparse
import errno
import glob
import json
import os
import secrets
import shutil
import socket
import ssl
import subprocess
import threading
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs

import shapely
from shapely.geometry import mapping
from shapely.geometry.base import BaseGeometry

from ..agent.tools import CaddieContext, run_tool
from ..competition import overview_distances, shot_distances
from ..course.models import Course
from ..course.queries import tee_position

STATIC = Path(__file__).parent / "static"
REPO = Path(__file__).resolve().parents[4]  # ai-caddie/
# The /caddie skill lives in the repo (.claude/skills/caddie), or one folder up in the original layout.
_SKILL_IN_REPO = (REPO / ".claude" / "skills" / "caddie").is_dir()
WORKSPACE = REPO if _SKILL_IN_REPO else REPO.parent
_CLI = "uv run python -m ai_caddie.caddie.agent.cli" if _SKILL_IN_REPO else f"uv run --directory {REPO} python -m ai_caddie.caddie.agent.cli"
CLI_TOOL = f"Bash({_CLI} *)"  # the only command the chat's Claude Code may run


# ---- map data -------------------------------------------------------------------

def course_geojson(course: Course) -> dict[str, Any]:
    """Every mapped feature in lon/lat, deduplicated (hazards can belong to several holes)."""
    inv = course.projector._inv  # local metres -> lon/lat

    def ll(g: BaseGeometry) -> dict[str, Any]:
        return mapping(shapely.transform(g, inv.transform, interleaved=False))

    feats: dict[str, dict[str, Any]] = {}

    def add(f, ref: str | None) -> None:
        if f.osm_id in feats:
            if ref and ref not in feats[f.osm_id]["properties"]["holes"]:
                feats[f.osm_id]["properties"]["holes"].append(ref)
            return
        feats[f.osm_id] = {"type": "Feature", "geometry": ll(f.geom), "properties": {
            "kind": f.kind.value, "osm_id": f.osm_id, "name": f.name or None, "holes": [ref] if ref else [],
            "source": f.tags.get("source", "osm"),
            "traced_id": f.osm_id.removeprefix("drawn-") if f.osm_id.startswith("drawn-") else None}}

    out = []
    for ref, h in course.holes.items():
        for f in [*h.fairways, *h.hazards, *h.tees, *([h.green] if h.green else [])]:
            add(f, ref)
        out.append({"type": "Feature", "geometry": ll(h.line),
                    "properties": {"kind": "hole", "ref": ref, "par": h.par, "holes": [ref]}})
        out.append({"type": "Feature", "geometry": ll(h.pin), "properties": {"kind": "pin", "ref": ref, "holes": [ref]}})
        for name, p in h.tee_set_points.items():
            out.append({"type": "Feature", "geometry": ll(p),
                        "properties": {"kind": "tee_set", "tee_set": name, "ref": ref, "holes": [ref]}})
    for f in course.unassigned:
        add(f, None)
    order = {"fairway": 0, "trees": 1, "water": 2, "bunker": 3, "green": 4, "tee": 5}
    polys = sorted(feats.values(), key=lambda f: order.get(f["properties"]["kind"], 9))
    return {"type": "FeatureCollection", "features": polys + out, "name": course.name}


# ---- chat backends ----------------------------------------------------------------

def find_claude() -> str | None:
    if os.environ.get("CLAUDE_BIN"):
        return os.environ["CLAUDE_BIN"]
    if found := shutil.which("claude"):
        return found
    pattern = os.path.expanduser("~/.vscode/extensions/anthropic.claude-code-*/resources/native-binary/claude")
    found_all = sorted(glob.glob(pattern), key=lambda p: [int(x) if x.isdigit() else x
                                                         for x in Path(p).parts[-4].replace("-", ".").split(".")])
    return found_all[-1] if found_all else None


class ClaudeCodeChat:
    """/caddie through Claude Code in print mode; one resumed Claude Code session per UI session."""

    name = "Claude Code (/caddie, your subscription)"

    def __init__(self, binary: str, timeout_s: float = 300) -> None:
        self.binary = binary
        self.timeout_s = timeout_s
        self.session_id: str | None = None
        self.lock = threading.Lock()

    def reset(self) -> None:
        self.session_id = None

    def ask(self, text: str) -> str:
        cmd = [self.binary, "-p", f"/caddie {text}", "--output-format", "json", "--allowedTools", CLI_TOOL]
        if self.session_id:
            cmd += ["--resume", self.session_id]
        with self.lock:
            proc = subprocess.run(cmd, cwd=WORKSPACE, capture_output=True, text=True, timeout=self.timeout_s, check=False)
            try:
                data = json.loads(proc.stdout)
            except json.JSONDecodeError:
                raise RuntimeError(f"Claude Code failed: {(proc.stderr or proc.stdout).strip()[:400]}") from None
            if data.get("is_error"):
                raise RuntimeError(f"Claude Code error: {data.get('result') or data.get('subtype')}")
            self.session_id = data.get("session_id") or self.session_id
            return data.get("result", "")


class ApiChat:
    name = "Anthropic API"

    def __init__(self, ctx: CaddieContext) -> None:
        import anthropic

        from ..agent.session import CaddieSession

        self._make = lambda: CaddieSession(anthropic.Anthropic(), ctx)
        self.session = self._make()

    def reset(self) -> None:
        self.session = self._make()

    def ask(self, text: str) -> str:
        return self.session.ask(text)


class PipelineChat:
    """The sequential caddie (intake -> tools -> strategist -> writer) on Ollama or Claude."""

    accepts_map = True  # gets the marked ball and the hole on screen as data, not as prompt text
    supports_modes = True  # plan approval and competition mode

    def __init__(self, ctx: CaddieContext, model, split: bool = True, approve_plan: bool = False,
                 competition: bool = False) -> None:
        from ..pipeline import CaddiePipeline

        self.pipeline = CaddiePipeline(ctx, model, split=split, approve_plan=approve_plan, competition=competition)
        self.name = f"Sequential caddie ({self.pipeline.name}, {model.name})"
        self.lock = threading.Lock()

    def reset(self, ctx: CaddieContext | None = None) -> None:
        self.pipeline.reset(ctx)

    def _out(self, r) -> dict[str, Any]:
        out: dict[str, Any] = {"reply": r.text if not r.error else f"{r.text}\n\n({r.error})"}
        if r.card is not None:  # the shot at a glance (the UI draws it; "reply" has the same as markdown)
            out["card"] = r.card
            if r.error:
                out["error"] = r.error
        if r.awaiting_approval and r.decision:
            out["plan"] = {**r.decision.model_dump(), "clubs": self.pipeline.clubs}
        if r.rules is not None:  # the Rules official answered: the UI shows its options and cited Rules
            out["rules"] = r.rules.to_json()
        return out

    def ask(self, text: str, ball: dict[str, float] | None = None, hole: str | None = None) -> dict[str, Any]:
        with self.lock:
            return self._out(self.pipeline.ask(text, ball=ball, hole=hole))

    def resume(self, action: str, club: str | None = None) -> dict[str, Any]:
        with self.lock:
            return self._out(self.pipeline.resume(action, club))


class LocalAgentChat:
    """The single tool-using agent on any ChatModel (e.g. a local Ollama model)."""

    def __init__(self, ctx: CaddieContext, model) -> None:
        from ..agent.loop import ToolAgent

        self._make = lambda c: ToolAgent(model, c)
        self.agent = self._make(ctx)
        self.name = f"Single agent ({model.name})"
        self.lock = threading.Lock()

    def reset(self, ctx: CaddieContext | None = None) -> None:
        self.agent = self._make(ctx or self.agent.ctx)

    def ask(self, text: str) -> str:
        with self.lock:
            r = self.agent.ask(text)
        return r.text or f"({r.error})"


# ---- HTTP -------------------------------------------------------------------------

def course_configs(data_dir: str | Path = "data") -> dict[str, dict[str, str]]:
    """Course configs the UI can switch between: data/caddie*.yaml -> {name, place, tee_set}."""
    import yaml

    out = {}
    for p in sorted(Path(data_dir).glob("caddie*.yaml")):
        try:
            cfg = yaml.safe_load(p.read_text()) or {}
        except (OSError, yaml.YAMLError):
            continue
        full = (cfg.get("course") or {}).get("name") or p.stem
        name, _, place = full.partition(",")
        out[str(p)] = {"name": name.strip(), "place": place.strip(), "tee_set": str(cfg.get("tee_set") or "")}
    return out


def _validation_text(err) -> str:
    """A pydantic error as one readable line: "clubs.2.carry_yards: Input should be greater than 0"."""
    return "; ".join(f"{'.'.join(str(x) for x in e['loc'])}: {e['msg']}" if e["loc"] else e["msg"]
                     for e in err.errors())


class App:
    def __init__(self, ctx: CaddieContext, chat, config_path: str | None = None, loader=None,
                 competition: bool = False, rules=None) -> None:
        self.ctx = ctx
        self.chat = chat
        self.rules = rules  # rules_chat.RulesChat: the Rules of Golf assistant, or None
        self.config_path = config_path
        self.geojson = course_geojson(ctx.course)
        self.edit_lock = threading.Lock()
        self.contexts: dict[str, CaddieContext] = {config_path: ctx} if config_path else {}
        self._loader = loader
        self.last_import = None  # the CSV import being previewed in the profile dialog
        from ..shots import ShotLog

        self.shotlog = ShotLog()  # data/shots/: the golfer's logged rounds
        self.competition = False
        self.set_modes(competition=competition)
        if self.pipeline is not None:
            self.pipeline.rules = rules  # Rules questions typed to the caddie go to the Rules official

    @property
    def pipeline(self):
        """The sequential caddie behind the chat, if that's the chat: only it does plan approval and competition."""
        return self.chat.pipeline if getattr(self.chat, "supports_modes", False) else None

    def modes(self) -> dict[str, Any]:
        p = self.pipeline
        return {"competition": self.competition, "approve_plan": p.approve_plan if p else None}

    def set_modes(self, competition: bool | None = None, approve_plan: bool | None = None) -> tuple[int, Any]:
        p = self.pipeline
        if approve_plan is not None:
            if p is None:
                return 409, {"error": "plan approval needs the sequential caddie (--chat pipeline)"}
            p.approve_plan, p.pending = bool(approve_plan), None
        if competition is not None:
            self.competition = bool(competition)
            if p is not None:
                p.competition, p.pending = self.competition, None
        return 200, self.modes()

    def select(self, config: str) -> tuple[int, Any]:
        """Switch the UI (and the chat) to another course config."""
        available = course_configs()
        if config not in available:
            return 400, {"error": f"unknown course config {config!r}"}
        with self.edit_lock:
            if config not in self.contexts:
                if self._loader is None:
                    from ..agent.cli import load_context

                    self._loader = load_context
                self.contexts[config] = self._loader(config)
            self.ctx, self.config_path = self.contexts[config], config
            self.geojson = course_geojson(self.ctx.course)
            if self.rules:
                self.rules.reset()
            if isinstance(self.chat, (PipelineChat, LocalAgentChat)):
                self.chat.reset(self.ctx)  # a new conversation on the new course
            elif self.chat:
                self.chat.reset()  # a new conversation for the new course
        return 200, {"ok": True}

    def _features_file(self) -> Path | None:
        if not self.config_path:
            return None
        import yaml

        f = (yaml.safe_load(Path(self.config_path).read_text()) or {}).get("course", {}).get("features")
        return Path(f) if f else None

    def _edit_features(self, change) -> tuple[int, Any]:
        """Apply `change(list) -> list` to the traced-features file, then rebuild the course."""
        from ..agent.cli import build_from_config
        from ..course.models import load_features, save_features

        path = self._features_file()
        if path is None:
            return 400, {"error": "no features file configured (course.features in the caddie config)"}
        with self.edit_lock:
            save_features(path, change(load_features(path)))
            self.ctx.course = build_from_config(self.config_path)
            self.geojson = course_geojson(self.ctx.course)
        return 200, {"ok": True}

    # ---- the player profile (Bag & profile dialog) ----
    def _player_path(self, config_path: str | None = None) -> Path | None:
        cfg_path = config_path or self.config_path
        if not cfg_path:
            return None
        import yaml

        p = (yaml.safe_load(Path(cfg_path).read_text()) or {}).get("player")
        return Path(p) if p else None

    def _profile_out(self, profile, notes: list[str] | None = None, **extra: Any) -> dict[str, Any]:
        path = self._player_path()
        return {"path": str(path) if path else None, "profile": profile.model_dump(mode="json"),
                "warnings": profile.warnings(), "notes": notes or [], **extra}

    def profile_get(self) -> tuple[int, Any]:
        from ..player import PlayerProfile

        path = self._player_path()
        if path is None or not path.is_file():
            return 404, {"error": "no player profile file in the caddie config (`player:`)"}
        return 200, self._profile_out(PlayerProfile.from_yaml(path))

    def profile_import(self, body: dict[str, Any]) -> tuple[int, Any]:
        """Preview a launch-monitor CSV as profile clubs. Nothing is saved until profile_save."""
        from pydantic import ValidationError

        from ..player import CarryReference, PlayerProfile
        from ..player.importer import SessionImportError, build_profile, import_text

        if not (body.get("csv") or "").strip():
            return 400, {"error": "choose a CSV file first"}
        try:
            measured = CarryReference(description=body.get("where") or None, elevation_m=body["elevation_m"],
                                      temperature_c=body["temp_c"])
        except (KeyError, TypeError, ValidationError):
            return 400, {"error": "give the elevation (m) and temperature (°C) the shots were hit in, "
                                  "or what the simulator is set to"}
        try:
            s = import_text(body["csv"], body.get("filename") or "upload.csv",
                            distance_units=body.get("distance_units") or None,
                            height_units=body.get("height_units") or None,
                            left_positive=bool(body.get("left_positive")))
        except SessionImportError as e:
            return 400, {"error": str(e)}
        base = None
        if body.get("merge", True):
            try:  # merge into what's in the dialog (may have unsaved edits), else the saved file
                base = PlayerProfile.model_validate(body["base"]) if body.get("base") else None
            except ValidationError as e:
                return 400, {"error": _validation_text(e)}
            if base is None and (path := self._player_path()) and path.is_file():
                base = PlayerProfile.from_yaml(path)
        profile, notes = build_profile(s, measured, base=base)
        self.last_import = s
        imported = {c.name: {"shots": c.shots, "dropped": c.dropped} for c in s.clubs}
        return 200, self._profile_out(profile, s.notes + notes, imported=imported, source=s.source,
                                      units=s.units, columns=s.columns)

    def profile_save(self, body: dict[str, Any]) -> tuple[int, Any]:
        """Validate and write the profile, then use it right away on every loaded course."""
        from pydantic import ValidationError

        from ..player import PlayerProfile
        from ..player.importer import profile_yaml

        path = self._player_path()
        if path is None:
            return 400, {"error": "no player profile file in the caddie config (`player:`)"}
        try:
            profile = PlayerProfile.model_validate(body.get("profile") or {})
        except ValidationError as e:
            return 400, {"error": _validation_text(e)}
        session = self.last_import if body.get("from_import") else None
        import yaml

        with self.edit_lock:
            if path.is_file():
                shutil.copyfile(path, path.with_name(path.name + ".bak"))
            path.write_text(profile_yaml(profile, session))
            self.last_import = None
            contexts = dict(self.contexts) or ({self.config_path or "": self.ctx})
            for cfg_path, ctx in contexts.items():
                if cfg_path and self._player_path(cfg_path) != path:
                    continue
                tee = (yaml.safe_load(Path(cfg_path).read_text()) or {}).get("tee_set") if cfg_path else None
                ctx.player = profile.model_copy(update={"tee_set": str(tee).lower()}) if tee else profile
        return 200, self._profile_out(profile, tee_set=self.ctx.player.tee_set, player=self.ctx.player.name)

    # ---- shot tracking (live, on the phone) and learning the bag from it ----
    def _round_out(self, r, **extra: Any) -> dict[str, Any]:
        from ..shots import round_summary

        return {"round": round_summary(r) if r else None, "clubs": [c.name for c in self.ctx.player.clubs], **extra}

    def round_action(self, body: dict[str, Any]) -> tuple[int, Any]:
        with self.edit_lock:
            r = self.shotlog.current()
            if body.get("action") == "start":
                r = self.shotlog.start(self.ctx.player.name, self.ctx.course.name, self.config_path)
            elif body.get("action") == "end":
                if r is None:
                    return 409, {"error": "no round in progress"}
                self.shotlog.end(r)
                r = None
            else:
                return 400, {"error": "action must be start or end"}
        return 200, self._round_out(r)

    def shot_action(self, kind: str, body: dict[str, Any]) -> tuple[int, Any]:
        from ..shots import close_shot, finish, hit

        def ll(prefix: str = "") -> tuple[float, float] | None:
            lat, lon = body.get(prefix + "lat"), body.get(prefix + "lon")
            return (float(lat), float(lon)) if lat is not None and lon is not None else None

        with self.edit_lock:
            r = self.shotlog.current()
            if r is None:
                return 409, {"error": "start a round first"}
            closed = r.open_shot
            try:
                if kind == "hit":
                    shot = hit(self.ctx, r, str(body["hole"]), str(body["club"]), ll(), body.get("accuracy_m"),
                               lie=body.get("lie") or None, aim=ll("aim_"),
                               followed_aim=bool(body.get("followed_aim", True)))
                elif kind == "finish":
                    shot = finish(self.ctx, r, body.get("how", "on_green"), ll(), body.get("accuracy_m"))
                    closed = shot
                elif kind == "update":
                    shot = next((x for x in r.shots if x.id == body.get("id")), None)
                    if shot is None:
                        return 404, {"error": "no such shot"}
                    for f in ("excluded", "followed_aim"):
                        if f in body:
                            setattr(shot, f, bool(body[f]))
                    if body.get("club"):
                        shot.club = self.ctx.player.club(body["club"]).name
                    if body.get("lie"):
                        shot.lie = body["lie"]
                    if shot.end is not None and ("club" in body or "followed_aim" in body):
                        close_shot(self.ctx, shot, shot.end, shot.end_how, shot.end_accuracy_m)  # re-measure
                    closed = None
                elif kind == "undo":
                    if not r.shots:
                        return 409, {"error": "nothing to undo"}
                    reopen = ("end", "end_accuracy_m", "end_how", "actual_yards", "standard_yards",
                              "side_yards", "long_yards")
                    last = r.shots[-1]
                    if last.end_how in ("on_green", "holed"):  # undo the finish: the ball is back in the air
                        shot = last
                        for f in reopen:
                            setattr(shot, f, None)
                    else:  # undo the hit; the shot before it is back in the air
                        shot = r.shots.pop()
                        prev = r.shots[-1] if r.shots else None
                        if prev is not None and prev.end_how == "next_shot" and prev.end == shot.start:
                            for f in reopen:
                                setattr(prev, f, None)
                    closed = None
                else:
                    return 404, {"error": "unknown shot action"}
            except (LookupError, ValueError) as e:
                return 400, {"error": str(e).strip("'\"")}
            self.shotlog.save(r)
        measured = closed.model_dump() if closed is not None and closed.end_how not in (None, "unknown") else None
        return 200, self._round_out(r, shot=shot.model_dump(), measured=measured)

    def profile_learn(self, body: dict[str, Any]) -> tuple[int, Any]:
        """Preview the profile with the logged shots blended in. Nothing is saved until profile_save."""
        from pydantic import ValidationError

        from ..player import PlayerProfile
        from ..shots import learn

        try:
            base = PlayerProfile.model_validate(body["base"]) if body.get("base") else None
        except ValidationError as e:
            return 400, {"error": _validation_text(e)}
        if base is None:
            path = self._player_path()
            base = PlayerProfile.from_yaml(path) if path and path.is_file() else self.ctx.player
        rounds = [r for r in self.shotlog.rounds() if r.player == base.name] or self.shotlog.rounds()
        if not any(r.shots for r in rounds):
            return 400, {"error": "no shots logged yet: track a round first (Shot panel, Track this round)"}
        profile, per_club, notes = learn(base, rounds)
        if not per_club:
            return 400, {"error": "none of the logged shots can be used yet. " + " ".join(notes)}
        imported = {c.club: {"shots": c.shots, "dropped": c.dropped} for c in per_club}
        changes = [f"{c.club}: {c.shots} shot{'s' if c.shots != 1 else ''}, {c.standard_yards:g} yd in standard air → "
                   f"{'+' if c.change_yards >= 0 else ''}{c.change_yards:g} yd"
                   + (f", side ±{c.side_sd_yards:g}" if c.side_sd_yards is not None else "")
                   + (f", average miss {c.side_bias_yards:+g}" if c.side_bias_yards is not None else "")
                   for c in per_club]
        return 200, self._profile_out(profile, changes + notes, imported=imported,
                                      source=f"{len(rounds)} logged round{'s' if len(rounds) != 1 else ''}",
                                      units={"distances": "standard air (plays-like)"})

    def handle(self, method: str, path: str, body: dict[str, Any]) -> tuple[int, Any]:
        if method == "GET" and path == "/api/round":
            return 200, self._round_out(self.shotlog.current())
        if method == "POST" and path == "/api/round":
            return self.round_action(body)
        if method == "POST" and path.startswith("/api/shots/"):
            return self.shot_action(path.rsplit("/", 1)[1], body)
        if method == "POST" and path == "/api/profile/learn":
            return self.profile_learn(body)
        if method == "GET" and path == "/api/profile":
            return self.profile_get()
        if method == "POST" and path == "/api/profile/import":
            return self.profile_import(body)
        if method == "POST" and path == "/api/profile":
            return self.profile_save(body)
        if method == "GET" and path == "/api/course":
            c = self.ctx.course
            return 200, {"geojson": self.geojson, "name": c.name, "player": self.ctx.player.name,
                         "tee_set": self.ctx.player.tee_set, "holes": [
                             {"ref": r, "par": h.par, "card_yards": h.quality.scorecard_yards.get(self.ctx.player.tee_set or ""),
                              "bearing_deg": self._bearing(h)}
                             for r, h in c.holes.items()],
                         "chat": self.chat.name if self.chat else None, "warnings": c.warnings,
                         "modes": self.modes(), "rules": self.rules.status() if self.rules else None,
                         "config": self.config_path, "courses": [{"config": k, **v} for k, v in course_configs().items()]}
        if method == "GET" and path.startswith("/api/hole/"):
            status, d = self._tool("hole_overview", {"hole": path.rsplit("/", 1)[1]})
            return status, (overview_distances(d) if self.competition and status == 200 else d)
        if method == "POST" and path == "/api/shot":
            args = {k: body.get(k) for k in ("yards_out", "offset_yards", "lat", "lon", "club")}
            status, d = self._tool("shot", {"hole": str(body.get("hole")), **args})
            return status, (shot_distances(d) if self.competition and status == 200 else d)
        if method == "POST" and path == "/api/modes":
            return self.set_modes(competition=body.get("competition"), approve_plan=body.get("approve_plan"))
        if method == "POST" and path == "/api/select":
            return self.select(str(body.get("config", "")))
        if method == "POST" and path == "/api/features":
            import secrets

            from ..course.models import ExtraFeature

            try:
                feat = ExtraFeature(id=secrets.token_hex(3), kind=body.get("kind"), polygon=body.get("polygon") or [],
                                    name=(body.get("name") or None), note="traced in the caddie UI")
            except ValueError as err:
                return 400, {"error": str(err)}
            return self._edit_features(lambda fs: [*fs, feat])
        if method == "POST" and path == "/api/features/delete":
            fid = str(body.get("id", ""))
            return self._edit_features(lambda fs: [f for f in fs if f.id != fid])
        if method == "POST" and path == "/api/aim":
            if self.competition:
                return 403, {"error": "competition mode: no aim point or club (Rule 4.3)"}
            args = {k: body.get(k) for k in ("yards_out", "offset_yards", "lat", "lon")}
            return self._tool("aim", {"hole": str(body.get("hole")), **args})
        if method == "GET" and path == "/api/conditions":
            return self._tool("conditions", {"refresh": False})
        if method == "POST" and path == "/api/rules":
            return self._rules(body)
        if method == "POST" and path == "/api/chat":
            if self.chat is None:
                return 503, {"error": "no chat backend: install Claude Code or set ANTHROPIC_API_KEY and use --chat api"}
            if body.get("reset"):
                self.chat.reset()
                return 200, {"reply": None}
            if self.competition and self.pipeline is None:
                return 409, {"error": "Competition mode only works with the sequential caddie (--chat pipeline): "
                                      "this chat could still give advice."}
            if body.get("plan_action"):
                if self.pipeline is None:
                    return 409, {"error": "plan approval needs the sequential caddie (--chat pipeline)"}
                try:
                    return 200, self.chat.resume(str(body["plan_action"]), body.get("club"))
                except ValueError as err:
                    return 400, {"error": str(err)}
                except Exception as err:  # noqa: BLE001 - surface any backend failure in the chat panel
                    return 502, {"error": str(err)}
            text = str(body.get("message", "")).strip()
            if not text:
                return 400, {"error": "empty message"}
            if getattr(self.chat, "accepts_map", False):
                ball = body.get("ball")
                try:
                    out = self.chat.ask(text, ball=ball or None, hole=str(body["hole"]) if body.get("hole") else None)
                    return 200, (out if isinstance(out, dict) else {"reply": out})
                except Exception as err:  # noqa: BLE001 - surface any backend failure in the chat panel
                    return 502, {"error": str(err)}
            if self.config_path and Path(self.config_path).name != "caddie.yaml":
                text += (f"\n\n(Course: {self.ctx.course.name}. Add `--config {self.config_path}` to every caddie "
                         "command.)")
            ball = body.get("ball")
            if ball and body.get("hole"):
                text += (f"\n\n(From the map: the player marked their ball on hole {body['hole']} at GPS "
                         f"{ball['lat']:.6f}, {ball['lon']:.6f}. Use these coordinates if the question is about this shot.)")
            try:
                return 200, {"reply": self.chat.ask(text)}
            except Exception as err:  # noqa: BLE001 - surface any backend failure in the chat panel
                return 502, {"error": str(err)}
        return 404, {"error": "not found"}

    def _rules(self, body: dict[str, Any]) -> tuple[int, Any]:
        """A Rules question, answered for the player's hole and lie. Stays on in competition
        mode: the Rules are public information, not advice (Rule 10.2a)."""
        if self.rules is None:
            return 503, {"error": "the rules assistant is off (--rules-model none)"}
        if body.get("reset"):
            self.rules.reset()
            return 200, {"ok": True}
        text = str(body.get("message", "")).strip()
        if len(text) < 3:
            return 400, {"error": "ask a Rules question"}
        if len(text) > 2000:
            return 400, {"error": "question too long (2000 characters at most)"}
        status = self.rules.status()
        if not status["ready"]:
            return 503, {"error": status["error"]}
        from ...llm.base import LLMError as RulesLLMError

        ball = body.get("ball") if isinstance(body.get("ball"), dict) else None
        try:
            reply = self.rules.ask(text, self.ctx, hole=str(body["hole"]) if body.get("hole") else None,
                                   ball=ball, competition=self.competition)
        except RulesLLMError as err:
            return 502, {"error": str(err)}
        return 200, reply.to_json()

    def _bearing(self, hole) -> float:
        """True bearing from the player's tee to the green, for turning the map so the hole runs up the screen."""
        try:
            tee = tee_position(hole, self.ctx.player.tee_set)
        except LookupError:
            tee = tee_position(hole)
        return round(self.ctx.course.projector.true_bearing(tee, hole.green_center), 1)

    def _tool(self, name: str, args: dict[str, Any]) -> tuple[int, Any]:
        out, is_error = run_tool(self.ctx, name, args)
        return (400 if is_error else 200), json.loads(out)


def make_handler(app: App, key: str | None = None) -> type[BaseHTTPRequestHandler]:
    """`key`: when set, every request must carry it (?key=... once, then a cookie)."""
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, fmt: str, *args: Any) -> None:  # quieter console
            pass

        def _send(self, status: int, payload: bytes, ctype: str) -> None:
            self.send_response(status)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(payload)))
            self.send_header("Cache-Control", "no-store")  # always the current page, never a stale copy
            self.end_headers()
            self.wfile.write(payload)

        def _authorized(self) -> bool:
            if key is None:
                return True
            cookies = dict(c.strip().split("=", 1) for c in (self.headers.get("Cookie") or "").split(";") if "=" in c)
            if secrets.compare_digest(cookies.get("caddie_key", ""), key):
                return True
            query = parse_qs(self.path.split("?", 1)[1]) if "?" in self.path else {}
            if secrets.compare_digest((query.get("key") or [""])[0], key):  # first visit: set the cookie, drop the key from the URL
                self.send_response(303)
                self.send_header("Set-Cookie", f"caddie_key={key}; Path=/; Max-Age=31536000; HttpOnly; SameSite=Strict")
                self.send_header("Location", self.path.split("?", 1)[0])
                self.send_header("Content-Length", "0")
                self.end_headers()
                return False
            self._send(403, b"Forbidden: open the link with ?key=... that the caddie server printed.", "text/plain")
            return False

        def _route(self, method: str) -> None:
            if not self._authorized():
                return
            path = self.path.split("?", 1)[0]
            if method == "GET" and not path.startswith("/api/"):
                f = STATIC / ("index.html" if path == "/" else path.lstrip("/"))
                if f.resolve().parent != STATIC.resolve() or not f.is_file():
                    return self._send(404, b"not found", "text/plain")
                ctype = {".html": "text/html", ".js": "text/javascript", ".css": "text/css"}.get(f.suffix, "text/plain")
                return self._send(200, f.read_bytes(), f"{ctype}; charset=utf-8")
            body: dict[str, Any] = {}
            if method == "POST":
                n = int(self.headers.get("Content-Length") or 0)
                try:
                    body = json.loads(self.rfile.read(n) or b"{}")
                except json.JSONDecodeError:
                    return self._send(400, b'{"error": "bad JSON"}', "application/json")
            try:
                status, data = app.handle(method, path, body)
            except Exception as err:  # noqa: BLE001 - last-resort 500 for the browser
                status, data = HTTPStatus.INTERNAL_SERVER_ERROR, {"error": f"{type(err).__name__}: {err}"}
            self._send(int(status), json.dumps(data, default=str).encode(), "application/json")

        def do_GET(self) -> None:
            self._route("GET")

        def do_POST(self) -> None:
            self._route("POST")

    return Handler


def main(argv: list[str] | None = None) -> None:
    from ..agent.cli import load_context

    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--config", default="data/caddie.yaml")
    ap.add_argument("--port", type=int, default=8765)
    ap.add_argument("--chat", choices=["claude-code", "api", "pipeline", "agent", "none"], default="claude-code",
                    help="pipeline: the sequential caddie; agent: the single tool-using agent (both take --model)")
    ap.add_argument("--model", default="ollama:qwen3:8b", help="for --chat pipeline/agent: ollama:NAME or anthropic:NAME")
    ap.add_argument("--merged", action="store_true", help="--chat pipeline: one advisor instead of strategist + writer")
    ap.add_argument("--no-think", action="store_true", help="turn off a local thinking model's reasoning")
    ap.add_argument("--approve-plans", action="store_true",
                    help="--chat pipeline: show the strategist's plan for approval before the caddie answers")
    ap.add_argument("--competition", action="store_true",
                    help="Rule 4.3 mode: distances, forecast and bag only (no plays-like, club or aim); a toggle in the UI too")
    ap.add_argument("--rules-model", default="auto",
                    help="the Rules of Golf assistant: auto (API key -> config/models.yaml, else Claude Code, else "
                         "Ollama), config, claude-code, ollama:NAME, anthropic:NAME, or none")
    ap.add_argument("--fixed-weather", metavar="YAML", nargs="?", const="data/eval/caddie_compare.yaml",
                    help="use the `weather:` block of this file instead of live Open-Meteo (for demos and offline use; "
                         "default file: the comparison scenarios)")
    ap.add_argument("--phone", action="store_true", help="listen on the local network (with a secret key) so a phone can connect")
    ap.add_argument("--cert", help="TLS certificate (PEM) for HTTPS; phone GPS needs HTTPS")
    ap.add_argument("--key", dest="keyfile", help="TLS private key (PEM) for --cert")
    args = ap.parse_args(argv)
    if bool(args.cert) != bool(args.keyfile):
        ap.error("--cert and --key go together")

    os.chdir(REPO)  # config and data paths are relative to the repo
    ctx = load_context(args.config)
    if args.fixed_weather:
        import yaml

        from ..compare.harness import frozen_weather

        frozen_weather(ctx, yaml.safe_load(Path(args.fixed_weather).read_text())["weather"])
        # The Claude Code chat runs the tools as separate `agent.cli` commands: give them the same weather.
        os.environ["CADDIE_FIXED_WEATHER"] = str(Path(args.fixed_weather).resolve())
        print(f"Weather: fixed, from {args.fixed_weather} (not live)", flush=True)
    chat = None
    if args.chat == "claude-code":
        binary = find_claude()
        chat = ClaudeCodeChat(binary) if binary else None
        if not binary:
            print("Claude Code CLI not found (set CLAUDE_BIN); chat disabled.")
    elif args.chat == "api":
        chat = ApiChat(ctx)
    elif args.chat in {"pipeline", "agent"}:
        from ..llm import make_model

        model = make_model(args.model, think=False if args.no_think else None)
        chat = (PipelineChat(ctx, model, split=not args.merged, approve_plan=args.approve_plans)
                if args.chat == "pipeline" else LocalAgentChat(ctx, model))
    if args.approve_plans and args.chat != "pipeline":
        ap.error("--approve-plans needs --chat pipeline")
    rules = None
    if args.rules_model != "none":
        from ..rules_chat import make_rules_chat

        rules = make_rules_chat(args.rules_model, think=False if args.no_think else None)
        st = rules.status()
        print(f"Rules: {rules.name}" + (f", {st['edition']} edition ({st['chunks']} chunks)" if st["ready"]
                                        else f" - not ready: {st['error']}"), flush=True)
    host = "0.0.0.0" if args.phone else "127.0.0.1"
    access_key = secrets.token_urlsafe(16) if args.phone else None
    try:
        server = ThreadingHTTPServer((host, args.port), make_handler(App(ctx, chat, args.config, competition=args.competition,
                                                                        rules=rules), access_key))
    except OSError as err:
        if err.errno != errno.EADDRINUSE:
            raise
        raise SystemExit(
            f"Port {args.port} is already in use, probably by another copy of the caddie UI "
            f"(open http://127.0.0.1:{args.port}, or find it with `lsof -nP -iTCP:{args.port} -sTCP:LISTEN`). "
            f"Or start this one on another port: --port {args.port + 1}"
        ) from None
    scheme = "http"
    if args.cert:
        tls = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        tls.load_cert_chain(args.cert, args.keyfile)
        server.socket = tls.wrap_socket(server.socket, server_side=True)
        scheme = "https"
    print(f"{ctx.course.name}: {scheme}://127.0.0.1:{args.port}  (chat: {chat.name if chat else 'off'})  Ctrl+C to stop", flush=True)
    if args.phone:
        print(f"On your phone (same Wi-Fi): {scheme}://{lan_ip()}:{args.port}/?key={access_key}\n"
              "  Anyone with this link can use the caddie (and your Claude subscription) while the server runs.", flush=True)
        if scheme == "http":
            print("  'Use my location' needs HTTPS on a phone; see --cert/--key.", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass


def lan_ip() -> str:
    """This machine's address on the local network (no packets are sent)."""
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        try:
            s.connect(("10.255.255.255", 1))
            return s.getsockname()[0]
        except OSError:
            return "127.0.0.1"


if __name__ == "__main__":
    main()
