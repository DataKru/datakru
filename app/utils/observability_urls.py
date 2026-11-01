"""Resolve public vs in-cluster URLs for Metabase and Marquez."""

from __future__ import annotations

import os


def _clean(value: str | None) -> str:
    return (value or "").strip().rstrip("/")


def metabase_public_url() -> str:
    return _clean(os.getenv("METABASE_URL")) or "https://metabase.datakru.com"


def metabase_api_url() -> str:
    return _clean(os.getenv("METABASE_INTERNAL_URL")) or metabase_public_url()


def marquez_ui_url() -> str:
    return _clean(os.getenv("MARQUEZ_UI_URL")) or "https://marquez.datakru.com"


def marquez_api_url() -> str:
    return _clean(os.getenv("MARQUEZ_INTERNAL_URL")) or _clean(
        os.getenv("MARQUEZ_API_URL")
    ) or "https://api.marquez.datakru.com"


def lineage_storage_path() -> str:
    return os.getenv("LINEAGE_STORAGE_PATH", "").strip() or "lineage_data"
