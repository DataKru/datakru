"""Keep slash-canonicalisation redirects on HTTPS behind TLS-terminating proxies.

Starlette/FastAPI ``redirect_slashes`` builds ``Location`` from the ASGI scheme.
Without trusted proxy headers that is ``http://`` even when the client used HTTPS,
which causes an HTTPS→HTTP downgrade (public-site QA C1).
"""
from __future__ import annotations

import os
from urllib.parse import urlsplit, urlunsplit

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import RedirectResponse, Response
from starlette.types import ASGIApp

_DEFAULT_PUBLIC_HOSTS = frozenset({"datakru.com", "www.datakru.com"})


def _public_https_hosts() -> frozenset[str]:
    raw = (os.getenv("PUBLIC_HTTPS_HOSTS") or "").strip()
    if not raw:
        return _DEFAULT_PUBLIC_HOSTS
    return frozenset(h.strip().lower() for h in raw.split(",") if h.strip())


def _should_upgrade_to_https(request: Request, location: str) -> bool:
    if not location.startswith("http://"):
        return False
    forwarded = (request.headers.get("x-forwarded-proto") or "").split(",")[0].strip().lower()
    if forwarded == "https" or request.url.scheme == "https":
        return True
    host = (urlsplit(location).hostname or "").lower()
    return host in _public_https_hosts()


def upgrade_location_to_https(location: str) -> str:
    parts = urlsplit(location)
    if parts.scheme != "http":
        return location
    return urlunsplit(("https", parts.netloc, parts.path, parts.query, parts.fragment))


def _location_path(location: str) -> str:
    if "://" in location:
        return urlsplit(location).path or "/"
    return location.split("?", 1)[0].split("#", 1)[0] or "/"


def _is_slash_canonicalization(request_path: str, location: str) -> bool:
    loc_path = _location_path(location)
    if request_path.rstrip("/") != loc_path.rstrip("/"):
        return False
    return request_path.endswith("/") != loc_path.endswith("/")


class HttpsLocationMiddleware(BaseHTTPMiddleware):
    """Upgrade absolute ``http://`` Location headers and prefer 308 for slash redirects."""

    def __init__(self, app: ASGIApp) -> None:
        super().__init__(app)

    async def dispatch(self, request: Request, call_next) -> Response:
        response = await call_next(request)
        location = response.headers.get("location")
        if not location:
            return response

        new_location = (
            upgrade_location_to_https(location)
            if _should_upgrade_to_https(request, location)
            else location
        )
        status = response.status_code
        if status == 307 and _is_slash_canonicalization(request.url.path, new_location):
            status = 308

        if new_location == location and status == response.status_code:
            return response

        headers = {
            k: v
            for k, v in response.headers.items()
            if k.lower() not in {"content-length", "location"}
        }
        return RedirectResponse(url=new_location, status_code=status, headers=headers)
