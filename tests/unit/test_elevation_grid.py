"""Pre-fetched elevation grid: download, bilinear lookups, fall-through, failure handling. No network."""
import io

import httpx
import numpy as np
import pytest
import tifffile
from pyproj import Transformer

from ai_caddie.caddie.elevation import ElevationService
from ai_caddie.caddie.elevation.grid import NO_DATA, Usgs3depGrid
from ai_caddie.caddie.elevation.providers import RawElevation

EPSG = 32612  # UTM 12N (Utah)
X0, Y0 = 440000.0, 4475000.0
BBOX = (X0, Y0, X0 + 100, Y0 + 50)  # 100 x 50 m at 1 m
TO_LL = Transformer.from_crs(EPSG, 4326, always_xy=True)


def _plane():
    # Pixel centre (r, c) is at x = X0 + c + 0.5, y = Y0 + 50 - r - 0.5; height = 1500 + 0.1 x' + 0.2 y'.
    c = np.arange(100) + 0.5
    r = 50 - (np.arange(50) + 0.5)
    z = 1500 + 0.1 * c[None, :] + 0.2 * r[:, None]
    z[0, 0] = NO_DATA
    return z.astype(np.float32)


def _client(calls):
    def handler(req):
        calls.append(req)
        buf = io.BytesIO()
        tifffile.imwrite(buf, _plane())
        return httpx.Response(200, content=buf.getvalue())
    return httpx.Client(transport=httpx.MockTransport(handler))


def _ll(dx, dy):
    lon, lat = TO_LL.transform(X0 + dx, Y0 + dy)
    return lat, lon


def test_download_once_and_interpolate(tmp_path):
    calls = []
    g = Usgs3depGrid(tmp_path / "g.tif", EPSG, BBOX, client=_client(calls))
    (r,) = g.fetch([_ll(30.25, 20.75)])
    assert r.elevation_m == pytest.approx(1500 + 0.1 * 30.25 + 0.2 * 20.75, abs=1e-3) and r.resolution_m == 1.0
    q = dict(calls[0].url.params)
    assert q["bboxSR"] == q["imageSR"] == str(EPSG) and q["size"] == "100,50" and q["format"] == "tiff"
    # A second instance reuses the file on disk: no new request.
    g2 = Usgs3depGrid(tmp_path / "g.tif", EPSG, BBOX, client=_client(calls))
    g2.fetch([_ll(10, 10)])
    assert len(calls) == 1


def test_outside_and_no_data_fall_through(tmp_path):
    g = Usgs3depGrid(tmp_path / "g.tif", EPSG, BBOX, client=_client([]))
    outside, corner = g.fetch([_ll(150, 10), _ll(0.6, 49.6)])  # past the edge; next to the no-data pixel
    assert outside is None and corner is None

    class Point:
        source = "usgs_3dep"

        def fetch(self, points):
            return [RawElevation(1234.0, 1.0, None) for _ in points]

    svc = ElevationService([g, Point()], cache_dir=tmp_path / "cache")
    inside = svc.samples([_ll(50, 25), _ll(60, 25)])
    assert {s.source for s in inside} == {"usgs_3dep_grid"}
    mixed = svc.samples([_ll(50, 25), _ll(150, 25)])  # one point off the grid: one source for both
    assert {s.source for s in mixed} == {"usgs_3dep"}
    assert not (tmp_path / "cache" / "usgs_3dep_grid.json").exists()  # grid lookups aren't copied to the point cache


def test_failed_download_backs_off(tmp_path):
    calls = []

    def boom(req):
        calls.append(req)
        return httpx.Response(200, text="<html>error</html>")

    g = Usgs3depGrid(tmp_path / "g.tif", EPSG, BBOX, client=httpx.Client(transport=httpx.MockTransport(boom)))
    with pytest.raises(ValueError, match="did not return a TIFF"):
        g.fetch([_ll(10, 10)])
    with pytest.raises(httpx.TransportError, match="failed recently"):
        g.fetch([_ll(10, 10)])
    assert len(calls) == 1
