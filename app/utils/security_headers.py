"""Baseline security response headers (app-level). Edge/nginx may also set these."""
from __future__ import annotations

import os

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response

# Sensible default CSP for DataKru public + app pages (GA4, Google Fonts, Metabase embeds).
# Tighten further at Cloudflare/ingress if needed — see docs/ops/SECURITY_HEADERS.md
DEFAULT_CSP = (
    "default-src 'self'; "
    "script-src 'self' 'unsafe-inline' https://www.googletagmanager.com https://www.google-analytics.com "
    "https://challenges.cloudflare.com https://cdn.jsdelivr.net https://cdnjs.cloudflare.com; "
    "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com "
    "https://cdn.jsdelivr.net https://cdnjs.cloudflare.com; "
    "font-src 'self' https://fonts.gstatic.com https://cdn.jsdelivr.net https://cdnjs.cloudflare.com data:; "
    "img-src 'self' data: https: blob:; "
    "media-src 'self' blob: data:; "
    "connect-src 'self' https://www.google-analytics.com https://www.googletagmanager.com "
    "https://api.sarvam.ai https://challenges.cloudflare.com; "
    "frame-src 'self' https://challenges.cloudflare.com; "
    "frame-ancestors 'none'; "
    "base-uri 'self'; "
    "form-action 'self'"
)


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next) -> Response:
        response = await call_next(request)
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        response.headers.setdefault("Permissions-Policy", "camera=(), geolocation=()")
        # HSTS only when request is HTTPS (or behind TLS-terminating proxy).
        # Always set (do not setdefault) so a weaker edge default cannot win via omission.
        forwarded_proto = (request.headers.get("x-forwarded-proto") or "").split(",")[0].strip().lower()
        if request.url.scheme == "https" or forwarded_proto == "https":
            response.headers["Strict-Transport-Security"] = (
                "max-age=63072000; includeSubDomains; preload"
            )
        csp = os.getenv("CONTENT_SECURITY_POLICY", DEFAULT_CSP)
        if csp and csp.lower() not in ("off", "false", "0"):
            response.headers.setdefault("Content-Security-Policy", csp)
        return response
