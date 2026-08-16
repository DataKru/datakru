"""Unit tests for job queue backend selection and enqueue."""

from __future__ import annotations

import os
import sys
import unittest
from pathlib import Path
from unittest import mock

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT))


class JobQueueTests(unittest.TestCase):
    def tearDown(self):
        for key in ("REDIS_URL", "JOB_QUEUE_BACKEND", "JOB_QUEUE_TIMEOUT"):
            os.environ.pop(key, None)

    def test_backend_background_without_redis(self):
        os.environ.pop("REDIS_URL", None)
        os.environ.pop("JOB_QUEUE_BACKEND", None)
        from importlib import reload
        import app.services.job_queue as jq

        reload(jq)
        self.assertEqual(jq.queue_backend(), "background")
        self.assertFalse(jq.is_rq_enabled())

    def test_backend_rq_when_redis_set(self):
        os.environ["REDIS_URL"] = "redis://localhost:6379/0"
        os.environ.pop("JOB_QUEUE_BACKEND", None)
        from importlib import reload
        import app.services.job_queue as jq

        reload(jq)
        self.assertEqual(jq.queue_backend(), "rq")
        self.assertTrue(jq.is_rq_enabled())

    def test_schedule_job_uses_background_tasks(self):
        os.environ.pop("REDIS_URL", None)
        os.environ["JOB_QUEUE_BACKEND"] = "background"
        from importlib import reload
        import app.services.job_queue as jq

        reload(jq)

        bg = mock.MagicMock()
        runner = mock.MagicMock()
        used = jq.schedule_job("job-123", background_tasks=bg, run_fn=runner)
        self.assertEqual(used, "background")
        bg.add_task.assert_called_once_with(runner, "job-123")

    def test_schedule_job_enqueues_rq(self):
        os.environ["REDIS_URL"] = "redis://localhost:6379/0"
        os.environ["JOB_QUEUE_BACKEND"] = "rq"
        from importlib import reload
        import app.services.job_queue as jq

        reload(jq)

        bg = mock.MagicMock()
        with mock.patch.object(jq, "enqueue_job") as enq:
            used = jq.schedule_job("job-456", background_tasks=bg)
        self.assertEqual(used, "rq")
        enq.assert_called_once_with("job-456")
        bg.add_task.assert_not_called()

    def test_schedule_job_falls_back_when_enqueue_fails(self):
        os.environ["REDIS_URL"] = "redis://localhost:6379/0"
        os.environ["JOB_QUEUE_BACKEND"] = "rq"
        from importlib import reload
        import app.services.job_queue as jq

        reload(jq)

        bg = mock.MagicMock()
        runner = mock.MagicMock()
        with mock.patch.object(jq, "enqueue_job", side_effect=ConnectionError("no redis")):
            used = jq.schedule_job("job-789", background_tasks=bg, run_fn=runner)
        self.assertEqual(used, "background")
        bg.add_task.assert_called_once_with(runner, "job-789")


if __name__ == "__main__":
    unittest.main()
