"""Small in-process sliding-window rate limiter for sensitive auth endpoints.

This protects sign-in, registration and password-reset endpoints against
brute-force and enumeration bursts. Counters live in process memory, so in a
multi-instance deployment each instance enforces its own window; put a shared
limiter (for example at the reverse proxy) in front for a global limit.
"""
from __future__ import annotations

import threading
import time
from collections import defaultdict, deque

from fastapi import HTTPException, Request, status

_lock = threading.Lock()
_hits: dict[str, deque[float]] = defaultdict(deque)
_MAX_TRACKED_KEYS = 50_000


def reset_rate_limits() -> None:
    with _lock:
        _hits.clear()


def client_ip(request: Request) -> str:
    return request.client.host if request.client else "unknown"


def enforce_rate_limit(key: str, *, limit: int, window_seconds: int) -> None:
    """Raise HTTP 429 when ``key`` has exceeded ``limit`` hits in the window."""
    now = time.monotonic()
    cutoff = now - window_seconds
    with _lock:
        if len(_hits) > _MAX_TRACKED_KEYS:
            # Drop stale keys so memory stays bounded under key-spraying.
            for stale_key in [k for k, q in _hits.items() if not q or q[-1] < cutoff]:
                del _hits[stale_key]
        bucket = _hits[key]
        while bucket and bucket[0] < cutoff:
            bucket.popleft()
        if len(bucket) >= limit:
            retry_after = max(1, int(bucket[0] + window_seconds - now))
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Too many attempts. Please wait and try again.",
                headers={"Retry-After": str(retry_after)},
            )
        bucket.append(now)
