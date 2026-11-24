"""Filesystem layout for a user's Atlas workspace."""

from __future__ import annotations

import os
from pathlib import Path


def atlas_root(user_id: int, base: str | None = None) -> Path:
    root = Path(base or os.getcwd()) / "output" / f"user_{user_id}" / "atlas"
    return root


def synthetic_dir(user_id: int, pack_id: str = "auto_v0", base: str | None = None) -> Path:
    return atlas_root(user_id, base) / "synthetic" / pack_id


def duckdb_path(user_id: int, pack_id: str = "auto_v0", base: str | None = None) -> Path:
    return atlas_root(user_id, base) / f"{pack_id}.duckdb"


def ensure_dirs(user_id: int, pack_id: str = "auto_v0", base: str | None = None) -> Path:
    path = synthetic_dir(user_id, pack_id, base)
    path.mkdir(parents=True, exist_ok=True)
    return path
