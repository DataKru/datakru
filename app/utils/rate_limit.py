"""In-memory sliding-window rate limiter for auth and signup endpoints."""
from __future__ import annotations

import os
import time
from collections import defaultdict, deque
from typing import Deque, Dict, Optional, Tuple

from fastapi import HTTPException, Request

# path prefix → (max_requests, window_seconds)
DEFAULT_LIMITS: Dict[str, Tuple[int, int]] = {
    "/auth/register": (8, 600),
    "/auth/login": (20, 300),
    "/api/auth/register": (8, 600),
    "/api/auth/login": (20, 300),
    "/auth/token": (20, 300),
    "/api/auth/token": (20, 300),
    "/api/beta-signup": (10, 600),
    "/api/newsletter-subscribe": (10, 600),
    "/api/atlas-waitlist": (10, 600),
    "/auth/forgot-password": (5, 600),
    "/auth/reset-password": (10, 600),
}

_store: Dict[str, Deque[float]] = defaultdict(deque)


def _client_ip(request: Request) -> str:
    forwarded = request.headers.get("x-forwarded-for") or request.headers.get("x-real-ip")
    if forwarded:
        return forwarded.split(",")[0].strip()
    if request.client and request.client.host:
        return request.client.host
    return "unknown"


def _match_limit(path: str) -> Optional[Tuple[str, int, int]]:
    for prefix, (limit, window) in DEFAULT_LIMITS.items():
        if path == prefix or path.startswith(prefix + "/"):
            return prefix, limit, window
    return None


def enforce_rate_limit(request: Request) -> None:
    """Raise 429 if the client exceeds the configured limit for this path."""
    if os.getenv("RATE_LIMIT_DISABLED", "").lower() in ("1", "true", "yes"):
        return
    if request.method not in ("POST", "PUT", "PATCH"):
        return
    matched = _match_limit(request.url.path)
    if not matched:
        return
    prefix, limit, window = matched
    key = f"{prefix}:{_client_ip(request)}"
    now = time.time()
    entries = _store[key]
    while entries and now - entries[0] > window:
        entries.popleft()
    if len(entries) >= limit:
        raise HTTPException(
            status_code=429,
            detail="Too many requests. Please wait a few minutes and try again.",
        )
    entries.append(now)


def turnstile_configured() -> bool:
    return bool(os.getenv("TURNSTILE_SITE_KEY") and os.getenv("TURNSTILE_SECRET_KEY"))


def turnstile_site_key() -> Optional[str]:
    return os.getenv("TURNSTILE_SITE_KEY") or None
