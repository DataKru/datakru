"""Public Shift surface: tools list, guide, changelog, and sign-in context. The launching-soon badge stays."""

import os
import unittest

from fastapi.testclient import TestClient

from app.main import app


class ShiftPublicPages(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        os.environ.pop("SHIFT_PUBLIC_ACCESS", None)
        cls.client = TestClient(app)

    def test_tools_lists_shift_with_launching_soon_badge(self):
        body = self.client.get("/tools").text
        self.assertIn("Shift", body)
        self.assertIn("Launching soon", body)
        self.assertIn('href="/docs/shift"', body)
        self.assertNotIn('href="/tools/shift"', body)  # not open to everyone yet

    def test_tools_links_into_the_tool_once_public(self):
        os.environ["SHIFT_PUBLIC_ACCESS"] = "1"
        try:
            body = self.client.get("/tools").text
        finally:
            os.environ.pop("SHIFT_PUBLIC_ACCESS", None)
        self.assertNotIn("Launching soon", body)
        self.assertIn('href="/tools/shift"', body)

    def test_guide_covers_the_required_topics(self):
        resp = self.client.get("/docs/shift")
        self.assertEqual(resp.status_code, 200)
        body = resp.text
        for needle in (
            "Getting started",
            "What to deliver",
            "Sample data and your data",
            "Scheduled Shift checks and manual pipelines",
            "Ask Shift",
            "Approvals",
            "Recovery watches",
            "What Shift supports, and what it does not",
            "Launching soon",
            "/auth/register?next=/tools/shift",
        ):
            self.assertIn(needle, body)

    def test_docs_hub_and_changelog_mention_shift(self):
        self.assertIn("/docs/shift", self.client.get("/docs").text)
        log = self.client.get("/changelog/2026-12-14-shift-reliability-and-workspace")
        self.assertEqual(log.status_code, 200)
        self.assertIn("Recovery watches", log.text)

    def test_shift_context_survives_register_and_login(self):
        self.assertIn('value="/tools/shift"', self.client.get("/auth/register?next=/tools/shift").text)
        self.assertIn('value="/tools/shift"', self.client.get("/auth/login?next=/tools/shift").text)
        redirect = self.client.get("/tools/shift", follow_redirects=False)
        self.assertEqual(redirect.status_code, 302)
        self.assertIn("next=%2Ftools%2Fshift", redirect.headers["location"])

    def test_open_redirects_are_still_refused(self):
        body = self.client.get("/auth/login?next=https://evil.example/").text
        self.assertNotIn("evil.example", body)

    def test_home_keeps_its_launching_soon_badge(self):
        self.assertIn("Launching soon", self.client.get("/").text)


if __name__ == "__main__":
    unittest.main()
