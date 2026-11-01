"""Health / readiness endpoints."""

from __future__ import annotations

import os
import sys
import unittest
from pathlib import Path
from unittest import mock

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT))

_TEST_DB = REPO_ROOT / "tests" / "_health.sqlite"
os.environ["DATABASE_URL"] = f"sqlite:///{_TEST_DB}"
if _TEST_DB.exists():
    _TEST_DB.unlink()

from fastapi.testclient import TestClient  # noqa: E402

from app.database import Base, engine, get_db  # noqa: E402
from app.main import app  # noqa: E402


class HealthEndpointTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        Base.metadata.create_all(bind=engine)
        cls.client = TestClient(app)

    def test_liveness_health(self):
        r = self.client.get("/health")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json().get("status"), "healthy")

    def test_liveness_health_html_for_browsers(self):
        r = self.client.get("/health", headers={"Accept": "text/html"})
        self.assertEqual(r.status_code, 200)
        self.assertIn("text/html", r.headers.get("content-type", ""))
        self.assertIn("Healthy", r.text)
        self.assertIn("datakru", r.text)

    def test_db_health_ok(self):
        r = self.client.get("/health/db")
        self.assertEqual(r.status_code, 200)
        body = r.json()
        self.assertEqual(body.get("status"), "healthy")
        self.assertEqual(body.get("database"), "connected")

    def test_db_health_unhealthy_when_query_fails(self):
        mock_session = mock.MagicMock()
        mock_session.execute.side_effect = RuntimeError("db down")

        def override():
            yield mock_session

        app.dependency_overrides[get_db] = override
        try:
            r = self.client.get("/health/db")
        finally:
            app.dependency_overrides.pop(get_db, None)
        self.assertEqual(r.status_code, 503)


if __name__ == "__main__":
    unittest.main()
