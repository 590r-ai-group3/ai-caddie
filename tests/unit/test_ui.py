"""UI server: map export and API routing (no network, no chat backend)."""
import pytest

from ai_caddie.caddie.ui.server import App, course_geojson

from .test_agent import ctx  # noqa: F401  (fixture)


class EchoChat:
    name = "echo"

    def __init__(self):
        self.seen = []

    def reset(self):
        self.seen.clear()

    def ask(self, text):
        self.seen.append(text)
        return "ok"


def test_geojson_is_lonlat_and_deduplicated(ctx):  # noqa: F811
    gj = course_geojson(ctx.course)
    ids = [f["properties"]["osm_id"] for f in gj["features"] if "osm_id" in f["properties"]]
    assert len(ids) == len(set(ids))
    hole1 = next(f for f in gj["features"] if f["properties"]["kind"] == "hole" and f["properties"]["ref"] == "1")
    lon, lat = hole1["geometry"]["coordinates"][0]
    assert lat == pytest.approx(40.416, abs=0.01) and lon == pytest.approx(-111.752, abs=0.01)


def test_api_routes(ctx):  # noqa: F811
    chat = EchoChat()
    app = App(ctx, chat)
    status, course = app.handle("GET", "/api/course", {})
    assert status == 200 and [h["ref"] for h in course["holes"]][:2] == ["1", "2"] and course["chat"] == "echo"
    assert app.handle("GET", "/api/hole/1", {})[1]["par"] == 4
    assert app.handle("GET", "/api/hole/99", {})[0] == 400
    status, s = app.handle("POST", "/api/shot", {"hole": "1"})
    assert status == 200 and s["position"] == "tee"
    status, r = app.handle("POST", "/api/chat", {"message": "play?", "hole": "1", "ball": {"lat": 40.417, "lon": -111.752}})
    assert status == 200 and r["reply"] == "ok" and "GPS 40.417000, -111.752000" in chat.seen[0]
    assert app.handle("POST", "/api/chat", {"message": " "})[0] == 400
    assert app.handle("POST", "/api/chat", {"reset": True}) == (200, {"reply": None}) and chat.seen == []
    assert App(ctx, None).handle("POST", "/api/chat", {"message": "hi"})[0] == 503
    assert app.handle("GET", "/api/nope", {})[0] == 404


def test_course_switching(ctx, tmp_path, monkeypatch):  # noqa: F811
    (tmp_path / "data").mkdir()
    (tmp_path / "data" / "caddie.yaml").write_text("course: {name: 'Home GC, Utah'}\n")
    (tmp_path / "data" / "caddie-away.yaml").write_text("course: {name: 'Away National, Georgia'}\n")
    monkeypatch.chdir(tmp_path)
    loaded = []

    def loader(path):
        loaded.append(path)
        return ctx

    chat = EchoChat()
    app = App(ctx, chat, "data/caddie.yaml", loader=loader)
    _, course = app.handle("GET", "/api/course", {})
    assert [(c["name"], c["place"]) for c in course["courses"]] == [("Away National", "Georgia"), ("Home GC", "Utah")]
    assert course["config"] == "data/caddie.yaml"
    assert app.handle("POST", "/api/select", {"config": "/etc/passwd"})[0] == 400  # only listed configs
    chat.seen.append("old conversation")
    assert app.handle("POST", "/api/select", {"config": "data/caddie-away.yaml"})[0] == 200
    assert loaded == ["data/caddie-away.yaml"] and chat.seen == []  # loaded once; chat restarted
    app.handle("POST", "/api/chat", {"message": "play on 12?"})
    assert "--config data/caddie-away.yaml" in chat.seen[0]
    app.handle("POST", "/api/select", {"config": "data/caddie.yaml"})
    app.handle("POST", "/api/chat", {"message": "play on 3?"})
    assert "--config" not in chat.seen[-1] and loaded == ["data/caddie-away.yaml"]  # home was already loaded


def test_phone_mode_needs_the_key(ctx):  # noqa: F811
    """With a key (--phone), requests need ?key= once (which sets a cookie) and are refused otherwise."""
    import http.client
    import threading
    from http.server import ThreadingHTTPServer

    from ai_caddie.caddie.ui.server import make_handler

    server = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(App(ctx, None), "s3cret"))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    port = server.server_address[1]

    def get(path, cookie=None):
        conn = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
        conn.request("GET", path, headers={"Cookie": cookie} if cookie else {})
        r = conn.getresponse()
        r.read()
        return r

    try:
        assert get("/api/course").status == 403
        assert get("/?key=wrong").status == 403
        r = get("/?key=s3cret")
        assert r.status == 303 and r.getheader("Location") == "/"
        cookie = r.getheader("Set-Cookie").split(";")[0]
        assert get("/", cookie).status == 200
        assert get("/api/course", cookie).status == 200
        assert get("/api/course", "caddie_key=nope").status == 403
    finally:
        server.shutdown()


def test_profile_view_import_preview_and_save(ctx, tmp_path, monkeypatch):  # noqa: F811
    from ai_caddie.caddie.player import PlayerProfile

    from .test_player_import import garmin_csv

    (tmp_path / "data" / "players").mkdir(parents=True)
    (tmp_path / "data" / "players" / "me.yaml").write_text(
        "# hand-written\nname: me\ntee_set: white\nclubs:\n  - {name: 9i, carry_yards: 130}\n")
    (tmp_path / "data" / "caddie.yaml").write_text("course: {name: 'Home GC, Utah'}\nplayer: data/players/me.yaml\n")
    monkeypatch.chdir(tmp_path)
    app = App(ctx, None, "data/caddie.yaml")

    status, r = app.handle("GET", "/api/profile", {})
    assert status == 200 and r["path"] == "data/players/me.yaml" and [c["name"] for c in r["profile"]["clubs"]] == ["9i"]

    assert app.handle("POST", "/api/profile/import", {"csv": garmin_csv()})[0] == 400  # no elevation/temperature
    status, r = app.handle("POST", "/api/profile/import", {"csv": garmin_csv(), "filename": "r10.csv",
                                                             "elevation_m": 1500, "temp_c": 20, "merge": True})
    assert status == 200 and r["imported"]["7i"] == {"shots": 9, "dropped": 1}
    assert [c["name"] for c in r["profile"]["clubs"]] == ["Driver", "7i", "9i"]
    assert "Home GC" not in (tmp_path / "data" / "players" / "me.yaml").read_text()

    bad = {**r["profile"], "clubs": [{"name": "7i", "carry_yards": -5}]}
    status, err = app.handle("POST", "/api/profile", {"profile": bad})
    assert status == 400 and "clubs.0.carry_yards" in err["error"]

    status, saved = app.handle("POST", "/api/profile", {"profile": r["profile"], "from_import": True})
    assert status == 200 and saved["tee_set"] == "white"
    on_disk = PlayerProfile.from_yaml(tmp_path / "data" / "players" / "me.yaml")
    assert on_disk.club("7i").carry_yards == 150 and on_disk.carries_measured.elevation_m == 1500
    assert "# 9 shots, 1 mishit dropped" in (tmp_path / "data" / "players" / "me.yaml").read_text()
    assert (tmp_path / "data" / "players" / "me.yaml.bak").read_text().startswith("# hand-written")
    assert app.ctx.player.club("Driver").carry_yards == 230  # the live caddie uses it straight away


def test_round_tracking_flow(ctx, tmp_path):  # noqa: F811
    from ai_caddie.caddie.shots import ShotLog

    from .test_shots import _along

    app = App(ctx, None)
    app.shotlog = ShotLog(tmp_path)
    assert app.handle("GET", "/api/round", {})[1]["round"] is None
    assert app.handle("POST", "/api/shots/hit", {"hole": "1", "club": "Driver"})[0] == 409  # no round yet
    assert app.handle("POST", "/api/round", {"action": "start"})[0] == 200

    lat, lon = ctx.course.projector.to_latlon(*_along(ctx, "1", 0.5).coords[0])
    status, r = app.handle("POST", "/api/shots/hit", {"hole": "1", "club": "Driver"})
    assert status == 200 and r["round"]["open_shot"] == r["shot"]["id"] and r["measured"] is None
    status, r = app.handle("POST", "/api/shots/hit", {"hole": "1", "club": "7i", "lat": lat, "lon": lon,
                                                       "accuracy_m": 5})
    assert status == 200 and r["measured"]["club"] == "Driver" and r["measured"]["actual_yards"] > 150
    assert app.handle("POST", "/api/shots/hit", {"hole": "1", "club": "9 wood"})[0] == 400

    status, r = app.handle("POST", "/api/shots/finish", {"how": "holed"})
    assert status == 200 and r["measured"]["club"] == "7i" and r["round"]["open_shot"] is None
    status, r = app.handle("POST", "/api/shots/undo", {})  # undo the finish: 7i back in the air
    assert r["round"]["open_shot"] == r["shot"]["id"] and len(r["round"]["shots"]) == 2
    status, r = app.handle("POST", "/api/shots/undo", {})  # undo the 7i: the drive is back in the air
    assert len(r["round"]["shots"]) == 1 and r["round"]["shots"][0]["end_how"] is None

    drive = r["round"]["shots"][0]["id"]
    assert app.handle("POST", "/api/shots/update", {"id": drive, "excluded": True})[1]["shot"]["excluded"]
    assert app.handle("POST", "/api/profile/learn", {})[0] == 400  # nothing usable yet
    assert app.handle("POST", "/api/round", {"action": "end"})[1]["round"] is None
