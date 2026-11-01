"""RQ enqueue → SimpleWorker → job succeeded (fakeredis; no Redis daemon)."""

from __future__ import annotations

import os
import sys
import unittest
from pathlib import Path
from unittest import mock

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT))

_TEST_DB = REPO_ROOT / "tests" / "_job_queue_rq_smoke.sqlite"
os.environ["DATABASE_URL"] = f"sqlite:///{_TEST_DB}"
os.environ["REDIS_URL"] = "redis://localhost:6379/0"
os.environ["JOB_QUEUE_BACKEND"] = "rq"
if _TEST_DB.exists():
    _TEST_DB.unlink()

import fakeredis  # noqa: E402
from rq import Queue, SimpleWorker  # noqa: E402

import app.models.consulting_inquiry  # noqa: E402,F401
import app.models.job  # noqa: E402,F401
import app.models.testing  # noqa: E402,F401
from app.database import Base, SessionLocal, engine  # noqa: E402
from app.models.job import Job  # noqa: E402
from app.models.user import User  # noqa: E402
from app.services import job_queue as jq  # noqa: E402
from app.services.auth import get_password_hash  # noqa: E402
from app.services.job_service import JobService  # noqa: E402


class JobQueueRQSmokeTests(unittest.TestCase):
    def test_enqueue_and_worker_completes_quality_job(self):
        fake = fakeredis.FakeStrictRedis()
        with mock.patch.object(jq, "get_redis_connection", return_value=fake):
            Base.metadata.create_all(bind=engine)
            db = SessionLocal()
            try:
                user = User(
                    username="rq_smoke_user",
                    email="rq_smoke_user@example.com",
                    hashed_password=get_password_hash("testpass"),
                    full_name="RQ Smoke",
                    is_active=True,
                    is_admin=False,
                )
                db.add(user)
                db.commit()
                db.refresh(user)

                fixture = REPO_ROOT / "tests" / "fixtures" / "rq_smoke.csv"
                fixture.parent.mkdir(parents=True, exist_ok=True)
                fixture.write_text(
                    "id,name,score\n1,a,10\n2,b,\n3,c,30\n",
                    encoding="utf-8",
                )

                service = JobService(db)
                job = service.create_job(
                    user_id=user.id,
                    job_type="quality",
                    parameters={"file_path": str(fixture)},
                    triggered_by="test",
                )
                job_id = job.job_id
            finally:
                db.close()

            rq_job = jq.enqueue_job(job_id)
            self.assertIsNotNone(rq_job.id)

            queue = Queue(jq.QUEUE_NAME, connection=fake)
            worker = SimpleWorker([queue], connection=fake)
            worker.work(burst=True)

            db = SessionLocal()
            try:
                done = db.query(Job).filter(Job.job_id == job_id).first()
                self.assertIsNotNone(done)
                self.assertEqual(done.status, "succeeded")
                self.assertIn("results_file", done.result_summary or {})
            finally:
                db.close()


if __name__ == "__main__":
    unittest.main()
