"""Pre-fetched elevation: one USGS 3DEP height map for the whole course, then instant local lookups.

    uv run python -m ai_caddie.caddie.elevation.grid            # download for data/caddie.yaml's course

The same 1 m lidar DEM that the point service (EPQS) reads, fetched once from the
3DEP image service as a GeoTIFF in the course's UTM zone and saved under
data/processed/elevation/. Lookups interpolate bilinearly between the four
nearest 1 m pixels. Points outside the grid return None, so the elevation
service falls through to the point-by-point providers.
"""
from __future__ import annotations

import argparse
import json
import math
import time
from pathlib import Path

import httpx
import numpy as np
import tifffile
from pyproj import Transformer

from .._http import USER_AGENT, with_retries
from .providers import RawElevation

EXPORT_URL = "https://elevation.nationalmap.gov/arcgis/rest/services/3DEPElevation/ImageServer/exportImage"
NO_DATA = -9999.0
MAX_PX = 8000  # the service's maxImageWidth/Height
RETRY_AFTER_S = 600


class Usgs3depGrid:
    source = "usgs_3dep_grid"
    cacheable = False  # already local; don't copy every lookup into the point cache

    def __init__(self, path: str | Path, epsg: int, bbox: tuple[float, float, float, float], res_m: float = 1.0,
                 client: httpx.Client | None = None) -> None:
        self.path = Path(path)
        self.meta_path = self.path.with_suffix(".json")
        self.epsg = epsg
        self.bbox = tuple(round(v, 1) for v in bbox)  # xmin, ymin, xmax, ymax in UTM metres
        self.res_m = res_m
        self.client = client
        self._z: np.ndarray | None = None
        self._failed_at: float | None = None  # don't hammer the service after a failed download
        self._to_utm = Transformer.from_crs(4326, epsg, always_xy=True)

    @classmethod
    def for_course(cls, course, cache_dir: str | Path, name: str, margin_m: float = 150.0) -> Usgs3depGrid:
        """A grid covering every hole plus a margin, in the course's UTM zone."""
        bounds = np.array([h.line.buffer(margin_m).bounds for h in course.holes.values()])
        bbox = (bounds[:, 0].min(), bounds[:, 1].min(), bounds[:, 2].max(), bounds[:, 3].max())
        return cls(Path(cache_dir) / f"grid-{name}.tif", course.projector.epsg, bbox)

    # ---- download ------------------------------------------------------------

    @property
    def size(self) -> tuple[int, int]:
        xmin, ymin, xmax, ymax = self.bbox
        return math.ceil((xmax - xmin) / self.res_m), math.ceil((ymax - ymin) / self.res_m)

    def downloaded(self) -> bool:
        if not (self.path.exists() and self.meta_path.exists()):
            return False
        meta = json.loads(self.meta_path.read_text())
        return meta.get("epsg") == self.epsg and tuple(meta.get("bbox", ())) == self.bbox

    def download(self) -> None:
        w, h = self.size
        if w > MAX_PX or h > MAX_PX:
            raise ValueError(f"grid {w}x{h} px is over the service limit ({MAX_PX}); use a coarser res_m")
        params = {
            "bbox": ",".join(str(v) for v in self.bbox), "bboxSR": self.epsg, "imageSR": self.epsg,
            "size": f"{w},{h}", "format": "tiff", "pixelType": "F32", "noData": NO_DATA,
            "noDataInterpretation": "esriNoDataMatchAny", "interpolation": "RSP_BilinearInterpolation",
            "compression": "None", "f": "image",
        }
        client = self.client or httpx.Client(headers={"User-Agent": USER_AGENT}, timeout=180)
        resp = with_retries(lambda: client.get(EXPORT_URL, params=params))
        resp.raise_for_status()
        if not resp.content.startswith((b"II*\x00", b"MM\x00*")):
            raise ValueError(f"3DEP image service did not return a TIFF: {resp.text[:200]}")
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_bytes(resp.content)
        z = self._load()
        self.meta_path.write_text(json.dumps({
            "epsg": self.epsg, "bbox": list(self.bbox), "res_m": self.res_m, "size": [w, h],
            "source": "USGS 3DEP 1 m DEM via 3DEPElevation ImageServer exportImage",
            "valid_fraction": round(float(np.isfinite(z).mean()), 4),
        }))

    def _load(self) -> np.ndarray:
        z = tifffile.imread(self.path).astype(np.float64)
        if z.ndim == 3:
            z = z[..., 0]
        z[z <= NO_DATA + 1] = np.nan
        self._z = z
        return z

    def grid(self) -> np.ndarray:
        if self._z is None:
            if not self.downloaded():
                if self._failed_at is not None and time.monotonic() - self._failed_at < RETRY_AFTER_S:
                    raise httpx.TransportError("elevation grid download failed recently; using point lookups")
                try:
                    self.download()
                except (httpx.HTTPError, ValueError):
                    self._failed_at = time.monotonic()
                    raise
            else:
                self._load()
        assert self._z is not None
        return self._z

    # ---- lookups ----------------------------------------------------------------

    def fetch(self, points: list[tuple[float, float]]) -> list[RawElevation | None]:
        z = self.grid()
        rows, cols = z.shape
        xmin, _ymin, _xmax, ymax = self.bbox
        out: list[RawElevation | None] = []
        for lat, lon in points:
            x, y = self._to_utm.transform(lon, lat)
            # Pixel centres sit at xmin + (c + 0.5) * res, ymax - (r + 0.5) * res.
            c = (x - xmin) / self.res_m - 0.5
            r = (ymax - y) / self.res_m - 0.5
            c0, r0 = math.floor(c), math.floor(r)
            if c0 < 0 or r0 < 0 or c0 + 1 >= cols or r0 + 1 >= rows:
                out.append(None)
                continue
            fc, fr = c - c0, r - r0
            q = z[r0:r0 + 2, c0:c0 + 2]
            if not np.isfinite(q).all():
                out.append(None)
                continue
            v = (q[0, 0] * (1 - fc) * (1 - fr) + q[0, 1] * fc * (1 - fr)
                 + q[1, 0] * (1 - fc) * fr + q[1, 1] * fc * fr)
            out.append(RawElevation(float(v), self.res_m, None))
        return out


def main(argv: list[str] | None = None) -> None:
    from ..agent.cli import load_context

    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--config", default="data/caddie.yaml")
    ap.add_argument("--force", action="store_true", help="download again even if a grid exists")
    args = ap.parse_args(argv)
    ctx = load_context(args.config, grid=False)
    g = course_grid(ctx.course, args.config)
    if args.force or not g.downloaded():
        w, h = g.size
        print(f"Downloading a {w} x {h} m elevation grid for {ctx.course.name}...")
        g.download()
    meta = json.loads(g.meta_path.read_text())
    print(f"Grid ready: {g.path} ({meta['size'][0]} x {meta['size'][1]} px at {meta['res_m']} m, "
          f"{meta['valid_fraction']:.1%} with data)")


def course_grid(course, config_path: str | Path, cache_dir: str | Path = "data/processed/elevation") -> Usgs3depGrid:
    return Usgs3depGrid.for_course(course, cache_dir, Path(config_path).stem + "-" + _slug(course.name or "course"))


def _slug(s: str) -> str:
    return "".join(ch.lower() if ch.isalnum() else "-" for ch in s).strip("-")[:40]


if __name__ == "__main__":
    main()
