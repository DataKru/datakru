"""
Shared templates instance with GA4 support.
All routers should import ``templates`` from here instead of creating their own.
"""
import hashlib
import json
import re
from pathlib import Path

from fastapi.templating import Jinja2Templates
from markupsafe import Markup
from typing import Any


# ── Jinja2 templates ────────────────────────────────────────────
templates = Jinja2Templates(directory="templates")
_REPO_ROOT = Path(__file__).resolve().parents[2]


def _static_fingerprint(rel_path: str) -> str:
    """SHA1 prefix of a static file for cache-busting query params.

    Includes mtime in the digest so long-lived processes pick up edits without
    requiring a hard restart of the fingerprint cache.
    """
    path = _REPO_ROOT / "static" / rel_path.lstrip("/")
    try:
        st = path.stat()
        payload = f"{st.st_mtime_ns}:{st.st_size}:".encode() + path.read_bytes()
        return hashlib.sha1(payload).hexdigest()[:12]
    except OSError:
        return "1"


# ── Custom filters ──────────────────────────────────────────────
def _tojson_filter(value: Any) -> Markup:
    """Serialize to JSON for ``<script type="application/ld+json">`` blocks."""
    return Markup(json.dumps(value, ensure_ascii=False, separators=(",", ":")))


def _striptags(value: Any) -> str:
    """Strip HTML tags for plain-text excerpts (blog cards, meta)."""
    if value is None:
        return ""
    s = re.sub(r"<[^>]+>", " ", str(value))
    return re.sub(r"\s+", " ", s).strip()


templates.env.filters["striptags"] = _striptags
templates.env.filters["tojson"] = _tojson_filter


# ── GA4 measurement ID (available in every template as a global) ─
# Using a lazy object avoids circular-import issues at module load
# and avoids monkey-patching TemplateResponse (which breaks across
# Starlette versions).
class _LazyGA4:
    """Resolves GA4 measurement ID on first access."""
    _value: str | None = None

    def _resolve(self) -> str:
        if self._value is None:
            try:
                from app.utils.analytics import GA_MEASUREMENT_ID
                self._value = GA_MEASUREMENT_ID or ""
            except Exception:
                self._value = ""
        return self._value

    def __str__(self) -> str:
        return self._resolve()

    def __bool__(self) -> bool:
        return bool(self._resolve())

    def __repr__(self) -> str:
        return self._resolve()

    def __eq__(self, other: object) -> bool:
        return str(self) == str(other)

    def __hash__(self) -> int:
        return hash(str(self))


templates.env.globals["ga_measurement_id"] = _LazyGA4()
templates.env.globals["static_v"] = _static_fingerprint


def _fair_use_limits_for_template() -> dict[str, int | float]:
    from app.utils.fair_use import site_display_limits

    return site_display_limits()


templates.env.globals["fair_use_limits"] = _fair_use_limits_for_template


# ── Starlette TemplateResponse compatibility shim ───────────────
# Newer Starlette expects: TemplateResponse(request, name, context, ...)
# This codebase still uses the classic style in many routes:
#   TemplateResponse(name, {"request": request, ...})
# Reorder arguments safely so the existing app keeps working.
_original_template_response = templates.TemplateResponse


def _template_response_compat(*args, **kwargs):
    if (
        len(args) >= 2
        and isinstance(args[0], str)
        and isinstance(args[1], dict)
        and "request" in args[1]
    ):
        name = args[0]
        context = args[1]
        request = context["request"]
        rest = args[2:]
        return _original_template_response(request, name, context, *rest, **kwargs)
    return _original_template_response(*args, **kwargs)


templates.TemplateResponse = _template_response_compat
