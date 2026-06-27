"""
Integration tests for the unified Jobs API and job runner.

Uses an isolated SQLite database under tests/. Run from repo root:

    python -m unittest tests.test_jobs_integration -v
"""

from __future__ import annotations

import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT))

_TEST_DB = REPO_ROOT / "tests" / "_jobs_integration.sqlite"
os.environ["DATABASE_URL"] = f"sqlite:///{_TEST_DB}"
if _TEST_DB.exists():
    _TEST_DB.unlink()

from fastapi.testclient import TestClient  # noqa: E402

from app.database import Base, SessionLocal, engine  # noqa: E402
from app.main import app  # noqa: E402
from app.models.job import Job  # noqa: E402
from app.models.user import User  # noqa: E402
from app.services.auth import create_access_token, get_password_hash  # noqa: E402
from app.services.job_runner import run_job_by_id  # noqa: E402


def _bootstrap_db() -> User:
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        existing = db.query(User).filter(User.username == "jobs_test_user").first()
        if existing:
            return existing
        user = User(
            username="jobs_test_user",
            email="jobs_test@example.com",
            hashed_password=get_password_hash("testpass"),
            full_name="Jobs Test",
            is_active=True,
            is_admin=False,
        )
        db.add(user)
        db.commit()
        db.refresh(user)
        return user
    finally:
        db.close()


def _session_cookie(user: User) -> dict[str, str]:
    token = create_access_token(data={"sub": user.username})
    return {"session_token": token}


class JobsIntegrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.user = _bootstrap_db()
        cls.cookies = _session_cookie(cls.user)
        cls.fixture_dir = REPO_ROOT / "tests" / "fixtures"
        cls.fixture_dir.mkdir(parents=True, exist_ok=True)
        cls.sample_csv = cls.fixture_dir / "sample_jobs.csv"
        cls.sample_csv.write_text("id,name,score\n1,alpha,10\n2,beta,\n3,gamma,30\n", encoding="utf-8")
        cls.ml_csv = cls.fixture_dir / "ml_classify.csv"
        cls.ml_csv.write_text(
            "feature_a,feature_b,label\n0.1,0.2,0\n0.9,0.8,1\n0.2,0.1,0\n0.8,0.9,1\n0.3,0.4,0\n0.7,0.6,1\n",
            encoding="utf-8",
        )
        cls.client = TestClient(app)

    def test_unauthenticated_create_rejected(self):
        response = self.client.post(
            "/api/jobs",
            json={"job_type": "quality", "parameters": {"file_path": str(self.sample_csv)}, "run_async": False},
        )
        self.assertEqual(response.status_code, 401)

    def test_invalid_job_type_rejected(self):
        response = self.client.post(
            "/api/jobs",
            json={"job_type": "eda", "parameters": {"file_path": str(self.sample_csv)}},
            cookies=self.cookies,
        )
        self.assertEqual(response.status_code, 422)

    def test_missing_file_path_rejected(self):
        response = self.client.post(
            "/api/jobs",
            json={"job_type": "pipeline", "parameters": {}},
            cookies=self.cookies,
        )
        self.assertEqual(response.status_code, 400)

    def test_sync_quality_job_end_to_end(self):
        response = self.client.post(
            "/api/jobs",
            json={
                "job_type": "quality",
                "parameters": {"file_path": str(self.sample_csv)},
                "run_async": False,
            },
            cookies=self.cookies,
        )
        self.assertEqual(response.status_code, 201, response.text)
        body = response.json()
        self.assertEqual(body["status"], "succeeded")
        self.assertEqual(body["job_type"], "quality")
        job_id = body["job_id"]
        self.assertIsNotNone(body.get("result_summary"))
        self.assertGreaterEqual(body["result_summary"]["cleaned_rows"], 1)

        detail = self.client.get(f"/api/jobs/{job_id}", cookies=self.cookies)
        self.assertEqual(detail.status_code, 200)
        self.assertEqual(detail.json()["status"], "succeeded")

        logs = self.client.get(f"/api/jobs/{job_id}/logs", cookies=self.cookies)
        self.assertEqual(logs.status_code, 200)
        log_lines = logs.json()
        self.assertGreaterEqual(len(log_lines), 2)
        self.assertTrue(any("created" in entry["message"].lower() for entry in log_lines))

        artifacts = self.client.get(f"/api/jobs/{job_id}/artifacts", cookies=self.cookies)
        self.assertEqual(artifacts.status_code, 200)
        artifact_list = artifacts.json()
        self.assertEqual(len(artifact_list), 2)
        for item in artifact_list:
            self.assertTrue(os.path.isfile(item["uri"]), msg=item["uri"])

        listing = self.client.get("/api/jobs?job_type=quality", cookies=self.cookies)
        self.assertEqual(listing.status_code, 200)
        self.assertGreaterEqual(listing.json()["total"], 1)

    def test_sync_pipeline_job_end_to_end(self):
        response = self.client.post(
            "/api/jobs",
            json={
                "job_type": "pipeline",
                "parameters": {"file_path": str(self.sample_csv)},
                "run_async": False,
            },
            cookies=self.cookies,
        )
        self.assertEqual(response.status_code, 201, response.text)
        body = response.json()
        self.assertEqual(body["status"], "succeeded")
        summary = body["result_summary"]
        self.assertIn("output_file", summary)
        self.assertTrue(os.path.isfile(summary["output_file"]))
        with open(summary["results_file"], encoding="utf-8") as handle:
            report = json.load(handle)
        self.assertIn("steps", report)
        self.assertGreater(len(report["steps"]), 0)

    def test_async_job_completes_with_test_client(self):
        response = self.client.post(
            "/api/jobs",
            json={
                "job_type": "quality",
                "parameters": {"file_path": str(self.sample_csv)},
                "run_async": True,
            },
            cookies=self.cookies,
        )
        self.assertEqual(response.status_code, 201)
        job_id = response.json()["job_id"]
        self.assertEqual(response.json()["status"], "pending")

        detail = self.client.get(f"/api/jobs/{job_id}", cookies=self.cookies)
        self.assertEqual(detail.status_code, 200)
        self.assertEqual(detail.json()["status"], "succeeded")

    def test_missing_file_marks_job_failed(self):
        missing = str(self.fixture_dir / "does_not_exist.csv")
        db = SessionLocal()
        try:
            from app.services.job_service import JobService

            service = JobService(db)
            job = service.create_job(
                user_id=self.user.id,
                job_type="quality",
                parameters={"file_path": missing},
            )
            job_id = job.job_id
        finally:
            db.close()

        run_job_by_id(job_id)

        detail = self.client.get(f"/api/jobs/{job_id}", cookies=self.cookies)
        self.assertEqual(detail.status_code, 200)
        self.assertEqual(detail.json()["status"], "failed")
        self.assertIn("not found", (detail.json().get("error_message") or "").lower())

    def test_other_user_cannot_read_job(self):
        db = SessionLocal()
        try:
            other = db.query(User).filter(User.username == "jobs_other").first()
            if not other:
                other = User(
                    username="jobs_other",
                    email="jobs_other@example.com",
                    hashed_password=get_password_hash("testpass"),
                    is_active=True,
                    is_admin=False,
                )
                db.add(other)
                db.commit()
                db.refresh(other)
            other_cookies = _session_cookie(other)
        finally:
            db.close()

        create = self.client.post(
            "/api/jobs",
            json={
                "job_type": "quality",
                "parameters": {"file_path": str(self.sample_csv)},
                "run_async": False,
            },
            cookies=self.cookies,
        )
        job_id = create.json()["job_id"]
        forbidden = self.client.get(f"/api/jobs/{job_id}", cookies=other_cookies)
        self.assertEqual(forbidden.status_code, 404)

    def test_sync_ml_train_job(self):
        import tempfile
        from pathlib import Path

        td = tempfile.mkdtemp()
        os.environ["MLFLOW_TRACKING_URI"] = f"file:{td}"
        try:
            response = self.client.post(
                "/api/jobs",
                json={
                    "job_type": "ml_train",
                    "parameters": {
                        "file_path": str(self.ml_csv),
                        "target_column": "label",
                        "recipe": "logistic_regression",
                        "test_size": 0.34,
                    },
                    "run_async": False,
                },
                cookies=self.cookies,
            )
            self.assertEqual(response.status_code, 201, response.text)
            body = response.json()
            self.assertEqual(body["status"], "succeeded")
            summary = body["result_summary"]
            self.assertIn("model_uri", summary)
            self.assertIn("mlflow_run_id", summary)
            self.assertTrue(summary["model_uri"].startswith("runs:/"))
        finally:
            os.environ.pop("MLFLOW_TRACKING_URI", None)


if __name__ == "__main__":
    unittest.main()
