"""Regression tests for public-site QA audit top fixes (C1, H1/H2, H3)."""

from __future__ import annotations

import os
import sys
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT))

_TEST_DB = REPO_ROOT / "tests" / "_public_qa_fixes.sqlite"
os.environ["DATABASE_URL"] = f"sqlite:///{_TEST_DB}"
if _TEST_DB.exists():
    _TEST_DB.unlink()

from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402
from app.utils.security_headers import DEFAULT_CSP  # noqa: E402


class PublicSiteQaFixesTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client = TestClient(app)

    def test_trailing_slash_stays_on_https_with_forwarded_proto(self):
        r = self.client.get(
            "/blogs/",
            headers={
                "host": "datakru.com",
                "x-forwarded-proto": "https",
                "x-forwarded-for": "203.0.113.10",
            },
            follow_redirects=False,
        )
        self.assertEqual(r.status_code, 308)
        self.assertEqual(r.headers.get("location"), "https://datakru.com/blogs")

    def test_csp_allows_swagger_and_highlight_cdns(self):
        self.assertIn("https://cdn.jsdelivr.net", DEFAULT_CSP)
        self.assertIn("https://cdnjs.cloudflare.com", DEFAULT_CSP)
        r = self.client.get("/")
        csp = r.headers.get("content-security-policy", "")
        self.assertIn("https://cdn.jsdelivr.net", csp)
        self.assertIn("https://cdnjs.cloudflare.com", csp)
        self.assertNotIn("interest-cohort", r.headers.get("permissions-policy", ""))

    def test_hsts_includes_preload_behind_https_proxy(self):
        r = self.client.get("/", headers={"X-Forwarded-Proto": "https"})
        hsts = r.headers.get("strict-transport-security", "")
        self.assertIn("max-age=63072000", hsts)
        self.assertIn("includeSubDomains", hsts)
        self.assertIn("preload", hsts)

    def test_careers_is_html_404_not_coming_soon(self):
        r = self.client.get("/careers")
        self.assertEqual(r.status_code, 404)
        self.assertIn("text/html", r.headers.get("content-type", ""))
        self.assertIn("noindex", r.text)
        self.assertNotIn("Coming soon", r.text)
        self.assertNotIn('href="/careers"', self.client.get("/").text)

    def test_contact_and_api_stubs_redirect(self):
        contact = self.client.get("/contact", follow_redirects=False)
        self.assertEqual(contact.status_code, 301)
        self.assertEqual(contact.headers.get("location"), "/support")
        api = self.client.get("/api", follow_redirects=False)
        self.assertEqual(api.status_code, 301)
        self.assertEqual(api.headers.get("location"), "/api/reference")

    def test_cookies_page_is_real(self):
        r = self.client.get("/cookies")
        self.assertEqual(r.status_code, 200)
        self.assertIn("Cookie policy", r.text)
        self.assertNotIn("Coming soon", r.text)

    def test_openapi_title_is_datakru(self):
        r = self.client.get("/api/openapi.json")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json().get("info", {}).get("title"), "DataKru")


    def test_html_404_for_browsers_json_for_api(self):
        html = self.client.get("/no-such-page-qa", headers={"accept": "text/html"})
        self.assertEqual(html.status_code, 404)
        self.assertIn("text/html", html.headers.get("content-type", ""))
        self.assertIn("Page not found", html.text)
        js = self.client.get("/no-such-page-qa", headers={"accept": "application/json"})
        self.assertEqual(js.status_code, 404)
        self.assertEqual(js.json(), {"detail": "Not Found"})

    def test_login_next_is_honoured_and_unsafe_targets_rejected(self):
        from app.routers.auth import _safe_next_path

        self.assertEqual(_safe_next_path("/tools/ingestion?guide=1&step=ingest"), "/tools/ingestion?guide=1&step=ingest")
        self.assertIsNone(_safe_next_path("https://evil.example/x"))
        self.assertIsNone(_safe_next_path("//evil.example"))
        self.assertIsNone(_safe_next_path("/\\evil.example"))
        r = self.client.get("/tools/ingestion", follow_redirects=False)
        self.assertEqual(r.status_code, 302)
        self.assertTrue(r.headers["location"].startswith("/auth/login?next="))
        self.assertIn("%2Ftools%2Fingestion", r.headers["location"])
        login = self.client.get("/auth/login?next=/tools/quality")
        self.assertIn('name="next" value="/tools/quality"', login.text)
        self.assertIn("Forgot password", login.text)

    def test_favicon_and_robots_and_sitemap_changes(self):
        fav = self.client.get("/favicon.ico", follow_redirects=False)
        self.assertEqual(fav.status_code, 301)
        self.assertEqual(fav.headers.get("location"), "/static/favicon.ico")
        touch = self.client.get("/apple-touch-icon.png", follow_redirects=False)
        self.assertEqual(touch.headers.get("location"), "/static/apple-touch-icon.png")
        robots = self.client.get("/robots.txt").text
        self.assertIn("Disallow: /auth/", robots)
        self.assertIn("Disallow: /health", robots)
        self.assertIn("/changelog/", self.client.get("/sitemap.xml").text)

    def test_changelog_entry_is_self_canonical(self):
        from app.routers.changelog import load_changelog_entries

        entries = load_changelog_entries()
        if not entries:
            self.skipTest("no changelog entries")
        slug = entries[0].slug
        r = self.client.get(f"/changelog/{slug}")
        self.assertEqual(r.status_code, 200)
        self.assertIn(f'<link rel="canonical" href="https://datakru.com/changelog/{slug}">', r.text)

    def test_static_assets_get_cache_control(self):
        r = self.client.get("/static/favicon.ico")
        self.assertIn("max-age=3600", r.headers.get("cache-control", ""))

    def test_copy_fixes(self):
        self.assertIn("Seven tools", self.client.get("/auth/register").text)
        self.assertNotIn("six tools", self.client.get("/docs").text.lower())
        self.assertIn("X (Twitter)", self.client.get("/").text)


if __name__ == "__main__":
    unittest.main()
