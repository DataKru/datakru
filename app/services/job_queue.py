"""Job queue: Redis+RQ when configured, else FastAPI BackgroundTasks fallback.

Production should set REDIS_URL (and run `python -m app.workers.job_worker`).
Local/CI leave REDIS_URL unset so existing BackgroundTasks behavior remains.
"""

from __future__ import annotations

import logging
import os
from typing import Any, Callable, Optional

logger = logging.getLogger(__name__)

QUEUE_NAME = "datakru-jobs"
DEFAULT_JOB_TIMEOUT = "1h"


def redis_url() -> str:
    return (os.getenv("REDIS_URL") or "").strip()


def queue_backend() -> str:
    """Return 'rq' or 'background'."""
    forced = (os.getenv("JOB_QUEUE_BACKEND") or "").strip().lower()
    if forced in ("rq", "background"):
        if forced == "rq" and not redis_url():
            logger.warning("JOB_QUEUE_BACKEND=rq but REDIS_URL is empty; using background")
            return "background"
        return forced
    return "rq" if redis_url() else "background"


def is_rq_enabled() -> bool:
    return queue_backend() == "rq"


def get_redis_connection():
    from redis import Redis

    url = redis_url()
    if not url:
        raise RuntimeError("REDIS_URL is not set")
    return Redis.from_url(url)


def get_queue():
    from rq import Queue

    return Queue(QUEUE_NAME, connection=get_redis_connection())


def enqueue_job(job_id: str, *, job_timeout: Optional[str] = None) -> Any:
    """Enqueue run_job_by_id on the RQ queue. Raises if Redis is unavailable."""
    timeout = job_timeout or os.getenv("JOB_QUEUE_TIMEOUT", DEFAULT_JOB_TIMEOUT)
    queue = get_queue()
    rq_job = queue.enqueue(
        "app.services.job_runner.run_job_by_id",
        job_id,
        job_timeout=timeout,
        result_ttl=86400,
        failure_ttl=86400,
        description=f"datakru job {job_id}",
    )
    logger.info(
        "Enqueued job_id=%s rq_id=%s backend=rq timeout=%s",
        job_id,
        getattr(rq_job, "id", None),
        timeout,
    )
    return rq_job


def schedule_job(
    job_id: str,
    *,
    background_tasks: Any = None,
    run_fn: Optional[Callable[[str], None]] = None,
) -> str:
    """
    Schedule async execution.

    Returns the backend used: 'rq' or 'background'.
    Falls back to BackgroundTasks if RQ enqueue fails or is disabled.
    """
    from app.services.job_runner import run_job_by_id

    runner = run_fn or run_job_by_id

    if is_rq_enabled():
        try:
            enqueue_job(job_id)
            return "rq"
        except Exception:
            logger.exception(
                "RQ enqueue failed for job_id=%s; falling back to BackgroundTasks",
                job_id,
            )

    if background_tasks is None:
        raise RuntimeError(
            "Job queue unavailable (REDIS_URL unset or enqueue failed) "
            "and no BackgroundTasks provided"
        )

    background_tasks.add_task(runner, job_id)
    logger.info("Scheduled job_id=%s backend=background", job_id)
    return "background"
