"""Configurable per-endpoint sliding-window rate limiter for auth and public routes.

Note for horizontal scaling / multi-worker deployments:
This in-memory limiter enforces limits per Python worker process. When deploying
across multiple uvicorn workers or multiple application instances behind a load
balancer, configure shared-store rate limiting (e.g. Redis-backed sliding window
or reverse-proxy/API-gateway rate limits) and set TRUST_PROXY_HEADERS=true only
behind trusted reverse proxies.
"""

from __future__ import annotations

import math
import threading
import time
from collections import deque
from typing import Callable, Deque, Dict, Tuple

from fastapi import HTTPException, Request, status

from app.core.config import get_settings


class SlidingWindowRateLimiter:
    """Thread-safe in-memory sliding-window rate limiter keyed by (scope, client_ip)."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._buckets: Dict[Tuple[str, str], Deque[float]] = {}
        self._ops_since_gc = 0

    def reset(self) -> None:
        """Clear all recorded request timestamps (primarily for isolated test runs)."""
        with self._lock:
            self._buckets.clear()
            self._ops_since_gc = 0

    def _prune_stale_buckets(self, cutoff: float) -> None:
        stale_keys = [
            key
            for key, queue in self._buckets.items()
            if not queue or queue[-1] <= cutoff
        ]
        for key in stale_keys:
            self._buckets.pop(key, None)

    def allow(
        self,
        scope: str,
        client_ip: str,
        *,
        limit: int,
        window_seconds: int,
    ) -> tuple[bool, int, int]:
        """Record a request if under limit; return (allowed, remaining, retry_after_seconds)."""
        now = time.monotonic()
        cutoff = now - max(1, window_seconds)
        key = (scope, client_ip or "unknown")

        with self._lock:
            self._ops_since_gc += 1
            if self._ops_since_gc >= 500:
                self._prune_stale_buckets(cutoff)
                self._ops_since_gc = 0

            bucket = self._buckets.get(key)
            if bucket is None:
                bucket = deque()
                self._buckets[key] = bucket

            while bucket and bucket[0] <= cutoff:
                bucket.popleft()

            if len(bucket) >= limit:
                oldest = bucket[0]
                retry_after = max(1, int(math.ceil((oldest + window_seconds) - now)))
                return False, 0, retry_after

            bucket.append(now)
            remaining = max(0, limit - len(bucket))
            return True, remaining, 0


rate_limiter = SlidingWindowRateLimiter()


def extract_client_ip(request: Request, *, trust_proxy_headers: bool) -> str:
    """Resolve caller IP without blindly trusting spoofable proxy headers."""
    if trust_proxy_headers:
        forwarded_for = (request.headers.get("x-forwarded-for") or "").strip()
        if forwarded_for:
            first_hop = forwarded_for.split(",")[0].strip()
            if first_hop:
                return first_hop[:64]
        real_ip = (request.headers.get("x-real-ip") or "").strip()
        if real_ip:
            return real_ip[:64]
    if request.client and request.client.host:
        return request.client.host
    return "unknown"


def rate_limit(scope: str, limit_attr: str) -> Callable[[Request], None]:
    """Return a FastAPI route dependency enforcing configurable sliding-window limits."""

    def _dependency(request: Request) -> None:
        cfg = get_settings()
        if not cfg.rate_limit_enabled:
            return

        limit = max(1, int(getattr(cfg, limit_attr)))
        window_seconds = max(1, int(cfg.rate_limit_window_seconds))
        client_ip = extract_client_ip(
            request, trust_proxy_headers=cfg.trust_proxy_headers
        )

        allowed, _remaining, retry_after = rate_limiter.allow(
            scope,
            client_ip,
            limit=limit,
            window_seconds=window_seconds,
        )
        if not allowed:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Too many requests. Please wait and try again.",
                headers={
                    "Retry-After": str(retry_after),
                    "X-RateLimit-Limit": str(limit),
                    "X-RateLimit-Window": str(window_seconds),
                },
            )

    return _dependency
