"""Production security: secret validation, session cookies, CORS origins."""

from __future__ import annotations

import os

_INSECURE_SECRET_DEFAULT = "your-secret-key-change-this-in-production"


def is_production() -> bool:
    env = os.getenv("ENVIRONMENT", "").strip().lower()
    return env in ("production", "prod")


def cookie_secure() -> bool:
    raw = os.getenv("COOKIE_SECURE")
    if raw is not None and raw.strip() != "":
        return raw.strip().lower() in ("1", "true", "yes")
    return is_production()


def session_cookie_params(*, max_age_seconds: int) -> dict:
    """HttpOnly session cookie defaults (Secure in production)."""
    params: dict = {
        "httponly": True,
        "secure": cookie_secure(),
        "samesite": "lax",
        "max_age": max_age_seconds,
    }
    return params


def metabase_session_cookie_params(*, max_age_seconds: int = 86400 * 14) -> dict:
    params = session_cookie_params(max_age_seconds=max_age_seconds)
    if cookie_secure():
        params["domain"] = os.getenv("METABASE_COOKIE_DOMAIN", ".datakru.com")
    return params


def attach_metabase_session_cookie(response, session_token: str) -> None:
    response.set_cookie(
        key="metabase.SESSION",
        value=session_token,
        **metabase_session_cookie_params(),
    )


def clear_metabase_session_cookie(response) -> None:
    params = metabase_session_cookie_params()
    kwargs = {}
    if params.get("domain"):
        kwargs["domain"] = params["domain"]
    response.delete_cookie(key="metabase.SESSION", **kwargs)


def cors_allow_origins() -> list[str]:
    raw = os.getenv("CORS_ALLOW_ORIGINS", "").strip()
    if raw:
        return [o.strip() for o in raw.split(",") if o.strip()]
    if is_production():
        return [
            "https://datakru.com",
            "https://www.datakru.com",
        ]
    return ["*"]


def validate_production_config() -> None:
    """Fail fast at startup if prod is misconfigured."""
    if not is_production():
        return

    secret = os.getenv("SECRET_KEY", "")
    if not secret or secret == _INSECURE_SECRET_DEFAULT:
        raise RuntimeError(
            "SECRET_KEY must be set from Kubernetes secret app-secret (not default) when ENVIRONMENT=production"
        )

    for name in ("MYSQL_USER", "MYSQL_PASSWORD", "MYSQL_DATABASE"):
        if not os.getenv(name, "").strip():
            raise RuntimeError(f"{name} must be set from mysql-secret in production")

    if os.getenv("SECRET_KEY", "").startswith("your-secret"):
        raise RuntimeError("SECRET_KEY looks like a placeholder; use app-secret in production")
