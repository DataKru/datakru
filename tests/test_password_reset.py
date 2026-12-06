"""Password reset flow (H4)."""

from __future__ import annotations

import os
import tempfile
import unittest
from unittest import mock

# Isolate DB before app import side effects in other modules.
_fd, _db_path = tempfile.mkstemp(suffix="_password_reset.sqlite")
os.close(_fd)
os.environ["DATABASE_URL"] = f"sqlite:///{_db_path}"
os.environ["RATE_LIMIT_DISABLED"] = "true"
os.environ.pop("SMTP_HOST", None)

from fastapi.testclient import TestClient  # noqa: E402

from app.database import Base, SessionLocal, engine  # noqa: E402
from app.main import app  # noqa: E402
from app.models.password_reset import PasswordResetToken  # noqa: E402
from app.services.auth import authenticate_user, create_user  # noqa: E402
from app.services.password_reset import (  # noqa: E402
    create_reset_token,
    lookup_valid_token,
    request_password_reset,
)


class PasswordResetTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        Base.metadata.create_all(bind=engine)
        cls.client = TestClient(app)

    def setUp(self):
        self.db = SessionLocal()
        self.db.query(PasswordResetToken).delete()
        # Unique email/username per test
        self.username = f"reset_user_{id(self)}"
        self.email = f"reset_{id(self)}@example.com"
        self.user = create_user(
            self.db,
            username=self.username,
            email=self.email,
            password="OldPass123!",
            full_name="Reset User",
        )

    def tearDown(self):
        self.db.query(PasswordResetToken).delete()
        from app.models.user import User

        self.db.query(User).filter(User.id == self.user.id).delete()
        self.db.commit()
        self.db.close()

    def test_forgot_page_renders(self):
        r = self.client.get("/auth/forgot-password")
        self.assertEqual(r.status_code, 200)
        self.assertIn("Forgot password", r.text)
        self.assertIn('name="email"', r.text)

    def test_forgot_submit_same_message_for_unknown_email(self):
        r = self.client.post(
            "/auth/forgot-password",
            data={"email": "nobody@example.com"},
            follow_redirects=False,
        )
        self.assertEqual(r.status_code, 200)
        self.assertIn("If an account exists", r.text)

    def test_forgot_submit_known_email_without_smtp_still_ok(self):
        with mock.patch(
            "app.services.password_reset.send_plain_email"
        ) as send_mail:
            r = self.client.post(
                "/auth/forgot-password",
                data={"email": self.email},
            )
        self.assertEqual(r.status_code, 200)
        self.assertIn("If an account exists", r.text)
        send_mail.assert_not_called()  # SMTP unset

    def test_reset_with_valid_token_changes_password(self):
        raw = create_reset_token(self.db, self.user)
        self.assertTrue(lookup_valid_token(self.db, raw))

        r = self.client.get(f"/auth/reset-password?token={raw}")
        self.assertEqual(r.status_code, 200)
        self.assertIn('name="password"', r.text)
        self.assertNotIn("invalid or has expired", r.text)

        r2 = self.client.post(
            "/auth/reset-password",
            data={
                "token": raw,
                "password": "NewPass456!",
                "confirm_password": "NewPass456!",
            },
        )
        self.assertEqual(r2.status_code, 200)
        self.assertIn("Password saved", r2.text)

        self.db.expire_all()
        self.assertIsNone(authenticate_user(self.db, self.username, "OldPass123!"))
        self.assertIsNotNone(authenticate_user(self.db, self.username, "NewPass456!"))
        # Token single-use
        self.assertIsNone(lookup_valid_token(self.db, raw))

    def test_reset_rejects_mismatched_passwords(self):
        raw = create_reset_token(self.db, self.user)
        r = self.client.post(
            "/auth/reset-password",
            data={
                "token": raw,
                "password": "NewPass456!",
                "confirm_password": "OtherPass789!",
            },
        )
        self.assertEqual(r.status_code, 200)
        self.assertIn("Passwords do not match", r.text)
        self.assertIsNotNone(authenticate_user(self.db, self.username, "OldPass123!"))

    def test_login_links_to_forgot_password(self):
        r = self.client.get("/auth/login")
        self.assertEqual(r.status_code, 200)
        self.assertIn('href="/auth/forgot-password"', r.text)
        self.assertNotIn("mailto:hello@datakru.com?subject=Password%20reset", r.text)

    def test_request_password_reset_sends_when_smtp_configured(self):
        with mock.patch(
            "app.services.password_reset.smtp_configured", return_value=True
        ), mock.patch(
            "app.services.password_reset.send_plain_email", return_value=True
        ) as send_mail:
            request_password_reset(self.db, self.email)
        self.assertTrue(send_mail.called)
        kwargs = send_mail.call_args.kwargs
        self.assertEqual(kwargs["to_addr"], self.email)
        self.assertIn("/auth/reset-password?token=", kwargs["body"])


if __name__ == "__main__":
    unittest.main()
