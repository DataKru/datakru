"""HTTP integration tests for DataKru Atlas (/api/atlas/*)."""

from __future__ import annotations

import os
import shutil
import sys
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT))

_TEST_DB = REPO_ROOT / "tests" / "_atlas_api.sqlite"
os.environ["DATABASE_URL"] = f"sqlite:///{_TEST_DB}"
if _TEST_DB.exists():
    _TEST_DB.unlink()

from fastapi.testclient import TestClient  # noqa: E402

from app.database import Base, SessionLocal, engine  # noqa: E402
from app.main import app  # noqa: E402
from app.models.user import User  # noqa: E402
from app.services.auth import create_access_token, get_password_hash  # noqa: E402

STARTERS = [
    "Who owns an aging bike and recently looked at a newer model?",
    "Who keeps viewing a model we have in stock nearby?",
    "Who asked about a loan and still has no closed deal?",
]


def _bootstrap() -> User:
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        existing = db.query(User).filter(User.username == "atlas_api_user").first()
        if existing:
            return existing
        user = User(
            username="atlas_api_user",
            email="atlas_api@example.com",
            hashed_password=get_password_hash("testpass"),
            full_name="Atlas API",
            is_active=True,
            is_admin=False,
        )
        db.add(user)
        db.commit()
        db.refresh(user)
        return user
    finally:
        db.close()


class AtlasApiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.user = _bootstrap()
        cls.cookies = {"session_token": create_access_token(data={"sub": cls.user.username})}
        cls.client = TestClient(app)
        out = REPO_ROOT / "output" / f"user_{cls.user.id}" / "atlas"
        if out.exists():
            shutil.rmtree(out)

    def test_01_pack_requires_auth(self):
        r = self.client.get("/api/atlas/pack")
        self.assertEqual(r.status_code, 401)

    def test_02_pack_lists_starters(self):
        r = self.client.get("/api/atlas/pack", cookies=self.cookies)
        self.assertEqual(r.status_code, 200, r.text)
        body = r.json()
        self.assertEqual(body["pack_id"], "auto_v0")
        self.assertEqual(len(body["starters"]), 3)
        self.assertIn("Person", body["entities"])
        self.assertIn("MATCH only", body["schema_prompt"])

    def test_03_status_not_ready_before_refresh(self):
        r = self.client.get("/api/atlas/status", cookies=self.cookies)
        self.assertEqual(r.status_code, 200)
        self.assertFalse(r.json()["ready"])

    def test_04_ask_before_refresh_is_400(self):
        r = self.client.post(
            "/api/atlas/ask",
            cookies=self.cookies,
            json={"question": STARTERS[0]},
        )
        self.assertEqual(r.status_code, 400)

    def test_05_refresh_synthetic(self):
        r = self.client.post(
            "/api/atlas/refresh",
            cookies=self.cookies,
            json={"use_synthetic": True, "run_async": False},
        )
        self.assertEqual(r.status_code, 200, r.text)
        body = r.json()
        self.assertEqual(body["status"], "succeeded", body)
        summary = body["result_summary"]
        self.assertGreater(summary["node_count"], 0)
        self.assertGreater(summary["edge_count"], 0)
        self.assertGreater(summary["lead_count"], 0)

    def test_06_status_ready_after_refresh(self):
        r = self.client.get("/api/atlas/status", cookies=self.cookies)
        self.assertEqual(r.status_code, 200)
        body = r.json()
        self.assertTrue(body["ready"])
        self.assertIn("atlas_nodes", body["tables"])
        self.assertIn("atlas_leads", body["tables"])

    def test_07_each_starter_returns_path_four_of_five(self):
        """Locked bar: each starter succeeds at least 4/5 times."""
        for starter in STARTERS:
            passes = 0
            last = None
            for _ in range(5):
                r = self.client.post(
                    "/api/atlas/ask",
                    cookies=self.cookies,
                    json={"question": starter},
                )
                last = r
                if r.status_code != 200:
                    continue
                body = r.json()
                if (
                    body.get("status") == "ok"
                    and body.get("lead_count", 0) > 0
                    and body["leads"][0].get("evidence_path")
                    and body["leads"][0].get("why_sentence")
                ):
                    passes += 1
            self.assertGreaterEqual(
                passes,
                4,
                f"Starter failed reliability bar ({passes}/5): {starter} last={getattr(last, 'text', None)}",
            )

    def test_08_consent_never_in_leads(self):
        for motif_id in ("replacement_cycle", "stock_match", "finance_ready"):
            r = self.client.get(f"/api/atlas/motifs/{motif_id}", cookies=self.cookies)
            self.assertEqual(r.status_code, 200, r.text)
            people = {lead["person_id"] for lead in r.json()["leads"]}
            self.assertNotIn("person_no_consent", people)

    def test_09_job_type_atlas_refresh(self):
        r = self.client.post(
            "/api/jobs",
            cookies=self.cookies,
            json={
                "job_type": "atlas_refresh",
                "parameters": {"use_synthetic": True},
                "run_async": False,
            },
        )
        self.assertEqual(r.status_code, 201, r.text)
        self.assertEqual(r.json()["status"], "succeeded")

    def test_10_unknown_question_rephrases(self):
        r = self.client.post(
            "/api/atlas/ask",
            cookies=self.cookies,
            json={"question": "Find money laundering rings in the graph"},
        )
        self.assertEqual(r.status_code, 200)
        body = r.json()
        self.assertEqual(body["status"], "rephrase")
        self.assertEqual(len(body["starters"]), 3)


if __name__ == "__main__":
    unittest.main()
