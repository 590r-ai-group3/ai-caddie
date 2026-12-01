"""Disk cache for raw Overpass responses. OSM changes slowly; default TTL 30 days."""
from __future__ import annotations

import hashlib
import json
import time
from pathlib import Path
from typing import Any


class OsmCache:
    def __init__(self, root: str | Path = "data/processed/osm", ttl_s: float = 30 * 86400) -> None:
        self.root = Path(root)
        self.ttl_s = ttl_s

    def _path(self, query: str) -> Path:
        return self.root / f"overpass_{hashlib.sha1(query.encode()).hexdigest()[:16]}.json"

    def get(self, query: str) -> dict[str, Any] | None:
        path = self._path(query)
        if not path.exists():
            return None
        blob = json.loads(path.read_text())
        if time.time() - blob["fetched_at"] > self.ttl_s:
            return None
        data: dict[str, Any] = blob["data"]
        return data

    def put(self, query: str, data: dict[str, Any]) -> None:
        self.root.mkdir(parents=True, exist_ok=True)
        blob = {"fetched_at": time.time(), "query": query, "data": data}
        self._path(query).write_text(json.dumps(blob))
