"""RQ worker process for DataKru jobs.

Usage (local):
  REDIS_URL=redis://127.0.0.1:6379/0 python -m app.workers.job_worker

Usage (k8s): same image as app, command:
  python -m app.workers.job_worker
"""

from __future__ import annotations

import logging
import os
import sys

logging.basicConfig(
    level=os.getenv("LOG_LEVEL", "INFO"),
    format="%(asctime)s %(levelname)s [%(name)s] %(message)s",
)
logger = logging.getLogger("datakru.worker")


def main() -> int:
    # Load .env for local runs
    try:
        from dotenv import load_dotenv

        load_dotenv()
    except ImportError:
        pass

    from app.services.job_queue import QUEUE_NAME, get_redis_connection, redis_url
    from app.services.mlflow_config import apply_local_defaults

    apply_local_defaults()

    if not redis_url():
        logger.error("REDIS_URL is required for the job worker")
        return 1

    from rq import Queue, Worker

    conn = get_redis_connection()
    queues = [Queue(QUEUE_NAME, connection=conn)]
    logger.info("Starting RQ worker on queue=%s redis=%s", QUEUE_NAME, redis_url())
    worker = Worker(queues, connection=conn, name=os.getenv("RQ_WORKER_NAME", "datakru-worker"))
    worker.work(with_scheduler=False)
    return 0


if __name__ == "__main__":
    sys.exit(main())
