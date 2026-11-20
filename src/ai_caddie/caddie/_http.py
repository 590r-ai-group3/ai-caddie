"""Shared HTTP helpers for the caddie's data clients."""
from __future__ import annotations

import time
from collections.abc import Callable

import httpx

USER_AGENT = "ai-caddie/0.1 (personal golf project)"


MAX_RETRY_AFTER_S = 10.0


def with_retries(call: Callable[[], httpx.Response], attempts: int = 3, backoff_s: float = 1.0) -> httpx.Response:
    """Retry transport errors, 429 (rate limited) and 5xx responses with linear backoff.

    A 429's Retry-After header is honoured, capped at MAX_RETRY_AFTER_S.
    """
    resp: httpx.Response | None = None
    for i in range(attempts):
        try:
            resp = call()
            if resp.status_code < 500 and resp.status_code != 429:
                return resp
        except httpx.TransportError:
            if i == attempts - 1:
                raise
        if i < attempts - 1:
            wait = backoff_s * (i + 1)
            if resp is not None and resp.status_code == 429:
                try:
                    wait = min(float(resp.headers.get("Retry-After", wait)), MAX_RETRY_AFTER_S)
                except ValueError:
                    pass
            time.sleep(wait)
    assert resp is not None
    resp.raise_for_status()  # last attempt was a 429 or 5xx
    return resp
