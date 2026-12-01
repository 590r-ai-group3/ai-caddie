"""Pick a provider, cache results, and keep every difference single-source."""
from __future__ import annotations

import json
import os
import threading
from pathlib import Path
from typing import Protocol

import httpx

from .models import ElevationSample, ElevationSource
from .providers import OpenMeteo, RawElevation, Usgs3dep


class Provider(Protocol):
    source: ElevationSource

    def fetch(self, points: list[tuple[float, float]]) -> list[RawElevation | None]: ...


class ElevationUnavailable(RuntimeError):
    pass


class _Cache:
    """One JSON file per source: "lat,lon" (6 dp, ~0.1 m) -> [m, res, date] or null
    for "this source has no data here". Terrain doesn't change, so no expiry."""

    def __init__(self, root: Path, source: str) -> None:
        self.path = root / f"{source}.json"
        self.data: dict[str, list[object] | None] = (
            json.loads(self.path.read_text()) if self.path.exists() else {}
        )

    @staticmethod
    def key(lat: float, lon: float) -> str:
        return f"{lat:.6f},{lon:.6f}"

    def save(self) -> None:
        """Atomic write: a reader (or a crash) never sees a half-written file."""
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_name(f"{self.path.name}.{os.getpid()}.{threading.get_ident()}.tmp")
        tmp.write_text(json.dumps(self.data))
        os.replace(tmp, self.path)


class ElevationService:
    """Elevations from the first provider that covers ALL requested points.

    Providers use different DEMs and vertical datums, so mixing them inside
    one request would corrupt any difference computed from it.
    """

    def __init__(
        self,
        providers: list[Provider] | None = None,
        cache_dir: str | Path | None = "data/processed/elevation",
    ) -> None:
        self.providers = providers if providers is not None else [Usgs3dep(), OpenMeteo()]
        self.cache_dir = Path(cache_dir) if cache_dir is not None else None
        self._caches: dict[str, _Cache] = {}
        self._lock = threading.Lock()  # cache reads/writes; network fetches happen outside it
        self.errors: list[str] = []  # provider failures seen by the last call

    def _cache(self, source: str) -> _Cache | None:
        if self.cache_dir is None:
            return None
        if source not in self._caches:
            self._caches[source] = _Cache(self.cache_dir, source)
        return self._caches[source]

    def _from(self, provider: Provider, points: list[tuple[float, float]]) -> list[RawElevation | None]:
        keys = [_Cache.key(*p) for p in points]
        with self._lock:
            cache = self._cache(provider.source) if getattr(provider, "cacheable", True) else None
            cached = {i: cache.data[k] for i, k in enumerate(keys) if cache is not None and k in cache.data}
        missing = [i for i in range(len(keys)) if i not in cached]
        fetched = provider.fetch([points[i] for i in missing]) if missing else []  # slow: not under the lock
        if cache is not None and missing:
            with self._lock:
                for i, r in zip(missing, fetched, strict=True):
                    cache.data[keys[i]] = list(r) if r is not None else None
                cache.save()
        got = dict(zip(missing, fetched, strict=True))
        out: list[RawElevation | None] = []
        for i in range(len(keys)):
            if i in got:
                out.append(got[i])
            else:
                v = cached[i]
                out.append(RawElevation(float(v[0]), v[1], v[2]) if v is not None else None)  # type: ignore[arg-type, index]
        return out

    def samples(self, points: list[tuple[float, float]]) -> list[ElevationSample]:
        """Elevations for (lat, lon) points, all from one source."""
        self.errors = []
        for provider in self.providers:
            try:
                raw = self._from(provider, points)
            except (httpx.HTTPError, ValueError) as e:
                self.errors.append(f"{provider.source}: {type(e).__name__}: {e}")
                continue
            if all(r is not None for r in raw):
                return [
                    ElevationSample(lat=lat, lon=lon, elevation_m=r.elevation_m, source=provider.source,
                                    resolution_m=r.resolution_m, acquired=r.acquired)
                    for (lat, lon), r in zip(points, raw, strict=True) if r is not None
                ]
            self.errors.append(f"{provider.source}: no data for {sum(r is None for r in raw)} of {len(raw)} points")
        raise ElevationUnavailable("no elevation provider covered every point: " + "; ".join(self.errors))

    def sample(self, lat: float, lon: float) -> ElevationSample:
        return self.samples([(lat, lon)])[0]
