"""WGS84 <-> local UTM metres, plus true (geodesic) bearings.

Geometry is done in UTM because polygon operations in degrees are distorted.
Bearings for wind maths use the geodesic, because UTM grid north differs from
true north by the grid convergence (about 1 degree in central Utah).
"""
from __future__ import annotations

from collections.abc import Sequence

import shapely
from pyproj import Geod, Transformer
from shapely.geometry import LineString, Point
from shapely.geometry.base import BaseGeometry

_GEOD = Geod(ellps="WGS84")


class LocalProjector:
    def __init__(self, lat: float, lon: float) -> None:
        zone = int((lon + 180) // 6) + 1
        self.epsg = (32600 if lat >= 0 else 32700) + zone
        self._fwd = Transformer.from_crs(4326, self.epsg, always_xy=True)
        self._inv = Transformer.from_crs(self.epsg, 4326, always_xy=True)

    def to_local(self, lat: float, lon: float) -> tuple[float, float]:
        x, y = self._fwd.transform(lon, lat)
        return float(x), float(y)

    def to_latlon(self, x: float, y: float) -> tuple[float, float]:
        lon, lat = self._inv.transform(x, y)
        return float(lat), float(lon)

    def geom_to_local(self, geom_lonlat: BaseGeometry) -> BaseGeometry:
        return shapely.transform(geom_lonlat, self._fwd.transform, interleaved=False)

    def line_to_local(self, latlons: Sequence[tuple[float, float]]) -> LineString:
        return LineString([self.to_local(lat, lon) for lat, lon in latlons])

    def true_bearing(self, a: Point, b: Point) -> float:
        """Degrees clockwise from true north, from local point a to local point b."""
        lat1, lon1 = self.to_latlon(a.x, a.y)
        lat2, lon2 = self.to_latlon(b.x, b.y)
        az, _, _ = _GEOD.inv(lon1, lat1, lon2, lat2)
        return az % 360.0
