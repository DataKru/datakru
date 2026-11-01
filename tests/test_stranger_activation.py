"""Stranger activation: docs hub + authenticated tool pages load."""

from __future__ import annotations

import os
import sys
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT))

_TEST_DB = REPO_ROOT / "tests" / "_stranger_activation.sqlite"
os.environ["DATABASE_URL"] = f"sqlite:///{_TEST_DB}"
if _TEST_DB.exists():
    _TEST_DB.unlink()

from fastapi.testclient import TestClient  # noqa: E402

from app.database import Base, SessionLocal, engine  # noqa: E402
from app.main import app  # noqa: E402
from app.models.user import User  # noqa: E402
from app.services.auth import create_access_token, get_password_hash  # noqa: E402


def _fresh_user() -> User:
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        user = User(
            username="stranger_fresh",
            email="stranger_fresh@example.com",
            hashed_password=get_password_hash("testpass"),
            full_name="Stranger Fresh",
            is_active=True,
            is_admin=False,
        )
        db.add(user)
        db.commit()
        db.refresh(user)
        return user
    finally:
        db.close()


class StrangerActivationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.user = _fresh_user()
        token = create_access_token(data={"sub": cls.user.username})
        cls.cookies = {"session_token": token}
        cls.client = TestClient(app)

    def test_docs_hub_not_swagger(self):
        r = self.client.get("/docs")
        self.assertEqual(r.status_code, 200)
        self.assertIn("text/html", r.headers.get("content-type", ""))
        self.assertIn("get-started", r.text)
        self.assertIn("First 15 minutes", r.text)
        self.assertIn('id="faq"', r.text)
        self.assertIn("What file types work", r.text)
        self.assertIn("What’s not shipped yet", r.text)

    def test_openapi_moved(self):
        r = self.client.get("/api/reference")
        self.assertEqual(r.status_code, 200)

    def test_support_links_getting_started(self):
        r = self.client.get("/support")
        self.assertEqual(r.status_code, 200)
        self.assertIn("/docs#get-started", r.text)
        self.assertIn("/docs#faq", r.text)

    def test_tool_pages_load_for_fresh_user(self):
        paths = [
            "/tools/ingestion",
            "/tools/pipeline",
            "/tools/jobs",
            "/tools/ml",
            "/tools/quality",
        ]
        for path in paths:
            with self.subTest(path=path):
                r = self.client.get(path, cookies=self.cookies)
                self.assertEqual(r.status_code, 200, r.text[:200])

    def test_disha_has_show_analytics_option(self):
        r = self.client.get("/auth/dashboard", cookies=self.cookies)
        self.assertEqual(r.status_code, 200, r.text[:200])
        self.assertIn("Show analytics", r.text)
        self.assertIn('data-disha-prompt="run eda on my latest file"', r.text)
        self.assertIn("Open dashboards", r.text)
        self.assertIn('data-disha-prompt="show my dashboards"', r.text)
        widget = (REPO_ROOT / "static" / "js" / "voice_widget.js").read_text()
        self.assertIn("[data-disha-prompt]", widget)
        self.assertIn("sendTranscript(false)", widget)

    def test_unauthenticated_tools_redirect_or_block(self):
        r = self.client.get("/tools/ingestion", follow_redirects=False)
        self.assertIn(r.status_code, (302, 303, 401, 307))


if __name__ == "__main__":
    unittest.main()
