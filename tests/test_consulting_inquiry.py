"""Tests for consulting inquiry API."""

from __future__ import annotations

import os
import sys
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT))

_TEST_DB = REPO_ROOT / "tests" / "_consulting_inquiry.sqlite"
os.environ["DATABASE_URL"] = f"sqlite:///{_TEST_DB}"
if _TEST_DB.exists():
    _TEST_DB.unlink()

from fastapi.testclient import TestClient  # noqa: E402

from app.database import Base, SessionLocal, engine  # noqa: E402
from app.main import app  # noqa: E402
from app.models.consulting_inquiry import ConsultingInquiry  # noqa: E402


class ConsultingInquiryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        Base.metadata.create_all(bind=engine)
        cls.client = TestClient(app)

    def test_submit_saves_to_db(self):
        payload = {
            "name": "Jane Doe",
            "email": "jane@example.com",
            "company": "Acme",
            "message": "We need an architecture review for our warehouse.",
        }
        res = self.client.post("/api/consulting-inquiry", json=payload)
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.json()["status"], "success")

        db = SessionLocal()
        try:
            row = db.query(ConsultingInquiry).filter(ConsultingInquiry.email == "jane@example.com").one()
            self.assertEqual(row.name, "Jane Doe")
            self.assertEqual(row.company, "Acme")
        finally:
            db.close()

    def test_honeypot_returns_success_without_save(self):
        before = SessionLocal().query(ConsultingInquiry).count()
        SessionLocal().close()
        payload = {
            "name": "Bot",
            "email": "bot@example.com",
            "message": "spam message here ok",
            "website": "http://spam.example",
        }
        res = self.client.post("/api/consulting-inquiry", json=payload)
        self.assertEqual(res.status_code, 200)
        after = SessionLocal().query(ConsultingInquiry).count()
        SessionLocal().close()
        self.assertEqual(before, after)

    def test_short_message_rejected(self):
        res = self.client.post(
            "/api/consulting-inquiry",
            json={"name": "A", "email": "a@b.com", "message": "short"},
        )
        self.assertEqual(res.status_code, 422)


if __name__ == "__main__":
    unittest.main()
