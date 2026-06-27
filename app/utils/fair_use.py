"""Beta fair-use limits for free tier (env-configurable). See roadmap/03-pricing-and-packaging.md."""

from __future__ import annotations

import os
from datetime import datetime, timedelta, timezone
from typing import Optional

from sqlalchemy.orm import Session

from app.models.job import Job

_DEFAULT_MAX_UPLOAD = 100 * 1024 * 1024
_DEFAULT_MAX_STORAGE = 2 * 1024 * 1024 * 1024
_DEFAULT_MAX_CONCURRENT = 2
_DEFAULT_MAX_JOBS_PER_DAY = 50


def _int_env(name: str, default: int) -> int:
    raw = os.environ.get(name)
    if raw is None or raw.strip() == "":
        return default
    return int(raw)


def max_upload_bytes() -> int:
    return _int_env("FAIR_USE_MAX_UPLOAD_BYTES", _DEFAULT_MAX_UPLOAD)


def max_storage_bytes_per_user() -> int:
    return _int_env("FAIR_USE_MAX_STORAGE_BYTES_PER_USER", _DEFAULT_MAX_STORAGE)


def max_concurrent_jobs() -> int:
    return _int_env("FAIR_USE_MAX_CONCURRENT_JOBS", _DEFAULT_MAX_CONCURRENT)


def max_jobs_per_day() -> int:
    return _int_env("FAIR_USE_MAX_JOBS_PER_DAY", _DEFAULT_MAX_JOBS_PER_DAY)


def site_display_limits() -> dict[str, int | float]:
    """Human-readable limits for pricing/docs templates (matches enforced defaults)."""
    storage_b = max_storage_bytes_per_user()
    storage_gb = storage_b / (1024**3)
    return {
        "upload_mb": max_upload_bytes() // (1024 * 1024),
        "storage_gb": int(storage_gb) if storage_gb == int(storage_gb) else round(storage_gb, 1),
        "max_concurrent_jobs": max_concurrent_jobs(),
        "max_jobs_per_day": max_jobs_per_day(),
    }


def user_upload_dir_bytes(user_id: int, uploads_root: str = "uploads") -> int:
    user_dir = os.path.join(uploads_root, f"user_{user_id}")
    if not os.path.isdir(user_dir):
        return 0
    total = 0
    for dirpath, _dirnames, filenames in os.walk(user_dir):
        for name in filenames:
            try:
                total += os.path.getsize(os.path.join(dirpath, name))
            except OSError:
                continue
    return total


def count_running_jobs(db: Session, user_id: int) -> int:
    return (
        db.query(Job)
        .filter(Job.user_id == user_id, Job.status.in_(("pending", "running")))
        .count()
    )


def count_jobs_created_since(db: Session, user_id: int, since: datetime) -> int:
    return (
        db.query(Job)
        .filter(Job.user_id == user_id, Job.created_at >= since)
        .count()
    )


class FairUseViolation(Exception):
    def __init__(self, message: str, status_code: int = 429):
        self.message = message
        self.status_code = status_code
        super().__init__(message)


def check_upload_allowed(
    *,
    user_id: int,
    new_file_bytes: int,
    uploads_root: str = "uploads",
) -> None:
    if new_file_bytes > max_upload_bytes():
        raise FairUseViolation(
            f"File exceeds {max_upload_bytes() // (1024 * 1024)}MB upload limit.",
            status_code=413,
        )
    current = user_upload_dir_bytes(user_id, uploads_root)
    if current + new_file_bytes > max_storage_bytes_per_user():
        cap_gb = max_storage_bytes_per_user() / (1024**3)
        raise FairUseViolation(
            f"Storage limit reached ({cap_gb:.1f} GB per account on the free tier). "
            "Contact us for higher limits.",
            status_code=413,
        )


def check_job_create_allowed(db: Session, user_id: int) -> None:
    running = count_running_jobs(db, user_id)
    if running >= max_concurrent_jobs():
        raise FairUseViolation(
            f"Too many jobs running (limit {max_concurrent_jobs()}). "
            "Wait for a job to finish or contact us for higher limits.",
        )
    since = datetime.now(timezone.utc) - timedelta(days=1)
    created = count_jobs_created_since(db, user_id, since)
    if created >= max_jobs_per_day():
        raise FairUseViolation(
            f"Daily job limit reached ({max_jobs_per_day()} per day on the free tier).",
        )
