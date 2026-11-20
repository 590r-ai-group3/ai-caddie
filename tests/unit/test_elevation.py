import json

import httpx
import pytest

from ai_caddie.caddie.course.elevation import hole_elevation
from ai_caddie.caddie.course.hole_builder import build_course
from ai_caddie.caddie.course.overpass import parse_elements
from ai_caddie.caddie.elevation import ElevationService, ElevationUnavailable
from ai_caddie.caddie.elevation.providers import OpenMeteo, Usgs3dep

from .osm_fixture import OX, OY, PROJ, local, overpass_json


# Elevation field for fakes: falls 0.1 m per metre north of the fixture origin.
def _elev(lat: float, lon: float) -> float:
    _x, y = PROJ.to_local(lat, lon)
    return 1500.0 - 0.1 * (y - OY)


def _usgs_handler(calls, no_data_north_of=None, text_reply=False):
    def handle(req: httpx.Request) -> httpx.Response:
        calls.append(req)
        lat, lon = float(req.url.params["y"]), float(req.url.params["x"])
        if text_reply:
            return httpx.Response(200, text="Call failed.  [Failed cloud operation]")
        if no_data_north_of is not None and PROJ.to_local(lat, lon)[1] - OY > no_data_north_of:
            return httpx.Response(200, json={"value": -1000000, "resolution": None})
        return httpx.Response(200, json={"value": f"{_elev(lat, lon):.3f}", "resolution": 1,
                                         "attributes": {"AcquisitionDate": "4/6/2014"}})
    return handle


def _meteo_handler(calls):
    def handle(req: httpx.Request) -> httpx.Response:
        calls.append(req)
        lats = [float(v) for v in req.url.params["latitude"].split(",")]
        lons = [float(v) for v in req.url.params["longitude"].split(",")]
        return httpx.Response(200, json={"elevation": [round(_elev(a, b)) for a, b in zip(lats, lons)]})
    return handle


def _service(tmp_path, usgs_calls, meteo_calls, **usgs_kw):
    usgs = Usgs3dep(httpx.Client(transport=httpx.MockTransport(_usgs_handler(usgs_calls, **usgs_kw))), workers=1)
    meteo = OpenMeteo(httpx.Client(transport=httpx.MockTransport(_meteo_handler(meteo_calls))))
    return ElevationService([usgs, meteo], cache_dir=tmp_path)


def _ll(x, y):
    return PROJ.to_latlon(OX + x, OY + y)


def test_usgs_used_when_it_covers_everything(tmp_path):
    u, m = [], []
    svc = _service(tmp_path, u, m)
    a, b = svc.samples([_ll(0, 0), _ll(0, 100)])
    assert (a.source, a.resolution_m, a.acquired) == ("usgs_3dep", 1.0, "4/6/2014")
    assert a.elevation_m - b.elevation_m == pytest.approx(10.0, abs=0.01)
    assert len(u) == 2 and m == []


def test_cache_avoids_repeat_requests(tmp_path):
    u, m = [], []
    _service(tmp_path, u, m).samples([_ll(0, 0)])
    u2: list = []
    again = _service(tmp_path, u2, m).sample(*_ll(0, 0))  # fresh service, same cache dir
    assert again.source == "usgs_3dep" and u2 == []
    assert json.loads((tmp_path / "usgs_3dep.json").read_text())


def test_partial_usgs_coverage_falls_back_for_all_points(tmp_path):
    # USGS covers the tee but not the green: mixing sources would corrupt the
    # difference, so both come from Open-Meteo.
    u, m = [], []
    svc = _service(tmp_path, u, m, no_data_north_of=50)
    a, b = svc.samples([_ll(0, 0), _ll(0, 100)])
    assert a.source == b.source == "open_meteo" and a.resolution_m == 90.0
    assert any("no data for 1 of 2" in e for e in svc.errors)


def test_plain_text_reply_outside_coverage_is_no_data(tmp_path):
    u, m = [], []
    svc = _service(tmp_path, u, m, text_reply=True)
    assert svc.sample(*_ll(0, 0)).source == "open_meteo"
    # "No data" is cached, so the slow USGS call isn't repeated.
    u2: list = []
    _service(tmp_path, u2, m, text_reply=True).sample(*_ll(0, 0))
    assert u2 == []


def test_network_failure_falls_back_and_is_not_cached(tmp_path):
    def boom(req):
        raise httpx.ConnectTimeout("handshake timed out")
    m: list = []
    usgs = Usgs3dep(httpx.Client(transport=httpx.MockTransport(boom)), workers=1)
    meteo = OpenMeteo(httpx.Client(transport=httpx.MockTransport(_meteo_handler(m))))
    import ai_caddie.caddie._http as prov
    orig, prov.time.sleep = prov.time.sleep, lambda s: None
    try:
        svc = ElevationService([usgs, meteo], cache_dir=tmp_path)
        assert svc.sample(*_ll(0, 0)).source == "open_meteo"
    finally:
        prov.time.sleep = orig
    assert any("ConnectTimeout" in e for e in svc.errors)
    assert not (tmp_path / "usgs_3dep.json").exists()


def test_open_meteo_batches_100_points(tmp_path):
    m: list = []
    meteo = OpenMeteo(httpx.Client(transport=httpx.MockTransport(_meteo_handler(m))))
    out = ElevationService([meteo], cache_dir=None).samples([_ll(0, i) for i in range(250)])
    assert len(out) == 250 and len(m) == 3


def test_unavailable_when_nothing_covers(tmp_path):
    u: list = []
    usgs = Usgs3dep(httpx.Client(transport=httpx.MockTransport(_usgs_handler(u, text_reply=True))), workers=1)
    with pytest.raises(ElevationUnavailable):
        ElevationService([usgs], cache_dir=tmp_path).sample(*_ll(0, 0))


def test_hole_elevation_signs_and_reliability(tmp_path):
    course = build_course(parse_elements(overpass_json()))
    u, m = [], []
    e = hole_elevation(course, course.hole(1), _service(tmp_path, u, m))
    # Hole 1 runs 345 m north to the green centre: 34.5 m (113.2 ft) downhill.
    assert e.start == "tee" and e.source == "usgs_3dep" and e.reliable
    assert e.to_green_center_ft == pytest.approx(-34.5 / 0.3048, abs=0.2)
    assert e.to_pin_ft == pytest.approx(-35.0 / 0.3048, abs=0.2)  # pin at y=350
    ball = hole_elevation(course, course.hole(1), _service(tmp_path, u, m), ball=local(0, 245))
    assert ball.start == "ball" and ball.to_green_center_ft == pytest.approx(-10.0 / 0.3048, abs=0.2)
    coarse = hole_elevation(course, course.hole(1), _service(tmp_path / "c", [], [], text_reply=True))
    assert coarse.source == "open_meteo" and not coarse.reliable and "unreliable" in coarse.note
