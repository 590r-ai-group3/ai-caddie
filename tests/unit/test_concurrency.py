"""The web UI sends overlapping requests: weather, elevation cache and errors must cope."""
import json
import threading
import time
from concurrent.futures import ThreadPoolExecutor

import httpx
import pytest

from ai_caddie.caddie._http import with_retries
from ai_caddie.caddie.agent import run_tool
from ai_caddie.caddie.agent.tools import WEATHER_MAX_AGE_S, CaddieContext
from ai_caddie.caddie.elevation import ElevationService
from ai_caddie.caddie.elevation.providers import RawElevation

from .test_agent import ctx  # noqa: F401  (fixture)
from .test_plays_like import _weather

NONE = dict.fromkeys(["yards_out", "offset_yards", "lat", "lon", "club"])


def test_simultaneous_requests_fetch_weather_once(ctx):  # noqa: F811
    calls = []

    def slow_source():
        calls.append(1)
        time.sleep(0.05)
        return _weather()

    ctx.weather_source = slow_source
    with ThreadPoolExecutor(8) as ex:
        list(ex.map(lambda _: ctx.weather(), range(8)))
    assert len(calls) == 1


def test_failed_refresh_uses_the_last_reading_then_errors_cleanly(ctx):  # noqa: F811
    now = [0.0]
    ctx.clock = lambda: now[0]
    ctx.weather()  # good reading at t=0

    def rate_limited():
        req = httpx.Request("GET", "https://api.open-meteo.com/")
        raise httpx.HTTPStatusError("429", request=req, response=httpx.Response(429, request=req))

    ctx.weather_source = rate_limited
    now[0] = WEATHER_MAX_AGE_S + 60  # due a refresh, which fails
    r = json.loads(run_tool(ctx, "shot", NONE | {"hole": "1", "yards_out": 150})[0])
    assert any("weather refresh failed" in n for n in r["notes"])
    now[0] = 4 * 3600  # too old to reuse
    out, err = run_tool(ctx, "shot", NONE | {"hole": "1", "yards_out": 150})
    assert err and "weather service unavailable" in json.loads(out)["error"]


def test_429_is_retried_with_retry_after(monkeypatch):
    sleeps = []
    monkeypatch.setattr(time, "sleep", sleeps.append)
    req = httpx.Request("GET", "https://x/")
    responses = iter([httpx.Response(429, headers={"Retry-After": "2"}, request=req), httpx.Response(200, request=req)])
    assert with_retries(lambda: next(responses)).status_code == 200 and sleeps == [2.0]


class _Slow:
    source = "usgs_3dep"

    def fetch(self, points):
        time.sleep(0.01)
        return [RawElevation(lat * 0 + 1500.0, 1.0, None) for lat, _ in points]


def test_concurrent_elevation_writes_keep_the_cache_valid(tmp_path):
    svc = ElevationService([_Slow()], cache_dir=tmp_path)
    pts = [(40.4 + i * 1e-4, -111.76) for i in range(40)]
    errors = []

    def work(p):
        try:
            svc.sample(*p)
        except Exception as e:  # noqa: BLE001
            errors.append(e)

    threads = [threading.Thread(target=work, args=(p,)) for p in pts]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert not errors
    saved = json.loads((tmp_path / "usgs_3dep.json").read_text())
    assert len(saved) == 40 and not list(tmp_path.glob("*.tmp"))


def test_context_fixture_still_works(ctx):  # noqa: F811
    assert isinstance(ctx, CaddieContext) and ctx.weather().temperature_c == pytest.approx(15.0)
