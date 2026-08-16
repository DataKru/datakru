"""Welcome email: no-op without SMTP; sends when configured."""

from __future__ import annotations

import os
import sys
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT))

from app.services import welcome_email  # noqa: E402
from app.services import smtp_mail  # noqa: E402


class WelcomeEmailTests(unittest.TestCase):
    def test_skipped_without_smtp_host(self):
        with patch.dict(os.environ, {"SMTP_HOST": ""}, clear=False):
            os.environ.pop("SMTP_HOST", None)
            ok = welcome_email.send_welcome_email("alice", "alice@example.com", "Alice")
        self.assertFalse(ok)

    def test_sends_when_smtp_configured(self):
        env = {
            "SMTP_HOST": "smtp.example.com",
            "SMTP_PORT": "587",
            "SMTP_USER": "u",
            "SMTP_PASSWORD": "p",
            "SMTP_FROM": "hello@datakru.com",
            "SMTP_USE_TLS": "true",
            "PUBLIC_SITE_URL": "https://datakru.com",
        }
        mock_smtp = MagicMock()
        mock_ctx = MagicMock()
        mock_ctx.__enter__.return_value = mock_smtp
        mock_ctx.__exit__.return_value = False

        with patch.dict(os.environ, env, clear=False):
            with patch("app.services.smtp_mail.smtplib.SMTP", return_value=mock_ctx) as smtp_cls:
                ok = welcome_email.send_welcome_email("alice", "alice@example.com", "Alice")

        self.assertTrue(ok)
        smtp_cls.assert_called_once_with("smtp.example.com", 587, timeout=15)
        mock_smtp.starttls.assert_called_once()
        mock_smtp.login.assert_called_once_with("u", "p")
        mock_smtp.send_message.assert_called_once()
        msg = mock_smtp.send_message.call_args[0][0]
        self.assertEqual(msg["To"], "alice@example.com")
        self.assertIn("DataKru Team", msg["From"])
        self.assertIn("docs#get-started", msg.get_body(preferencelist=("plain",)).get_content())
        self.assertIn("docs#faq", msg.get_body(preferencelist=("plain",)).get_content())
        html_part = msg.get_body(preferencelist=("html",))
        self.assertIsNotNone(html_part)
        html_content = html_part.get_content()
        self.assertIn("Open your workspace", html_content)
        self.assertIn("Meet DataKru's Disha", html_content)
        self.assertIn("/static/brand/datakru-avatar-square.png", html_content)

    def test_smtp_configured_helper(self):
        with patch.dict(os.environ, {"SMTP_HOST": "smtp.example.com"}, clear=False):
            self.assertTrue(smtp_mail.smtp_configured())
        with patch.dict(os.environ, {"SMTP_HOST": ""}, clear=False):
            self.assertFalse(smtp_mail.smtp_configured())


if __name__ == "__main__":
    unittest.main()
