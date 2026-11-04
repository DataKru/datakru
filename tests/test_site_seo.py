"""Public-site SEO and honesty checks. No product-behavior changes."""

from __future__ import annotations

import json
import os
import re
import sys
import unittest
from datetime import datetime
from pathlib import Path
from unittest import mock
from xml.etree import ElementTree as ET

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT))

_TEST_DB = REPO_ROOT / "tests" / "_site_seo.sqlite"
os.environ["DATABASE_URL"] = f"sqlite:///{_TEST_DB}"
if _TEST_DB.exists():
    _TEST_DB.unlink()

from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402
from app.routers import seo as seo_mod  # noqa: E402

SITEMAP_NS = {"sm": "http://www.sitemaps.org/schemas/sitemap/0.9"}
HOME_DESCRIPTION = (
    "Upload a messy CSV and Disha, DataKru's data agent, flags duplicates, "
    "nulls and format issues in about a minute. Free beta for solo builders."
)
TOOL_PATHS = (
    "/tools/ingestion",
    "/tools/quality",
    "/tools/standardization",
    "/tools/mapping",
    "/tools/transformation",
    "/tools/models",
    "/tools/eda",
    "/tools/pipeline",
    "/tools/ml",
    "/tools/lineage",
)


class SiteSeoTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client = TestClient(app)

    def test_platform_drops_live_connector_claim(self):
        r = self.client.get("/platform")
        self.assertEqual(r.status_code, 200)
        self.assertIn("Upload CSV, Excel, or JSON. Warehouse and API connectors are on the roadmap.", r.text)
        self.assertNotIn("Upload CSV, Excel, JSON, or connect APIs.", r.text)

    def test_og_image_urls_are_png(self):
        for path in ("/web-assets/og-image.png", "/og-image.png"):
            r = self.client.get(path)
            self.assertEqual(r.status_code, 200, path)
            self.assertIn("image/png", r.headers.get("content-type", ""), path)
            self.assertTrue(r.content.startswith(b"\x89PNG\r\n\x1a\n"), path)
            import struct

            width, height = struct.unpack(">II", r.content[16:24])
            self.assertEqual((width, height), (1200, 630), path)

    def test_sitemap_omits_login_walled_tools(self):
        r = self.client.get("/sitemap.xml")
        self.assertEqual(r.status_code, 200)
        xml = r.text
        for path in TOOL_PATHS:
            self.assertNotIn(f"https://datakru.com{path}", xml)
        self.assertIn("https://datakru.com/tools</loc>", xml.replace(" ", ""))
        self.assertIn("/changelog", xml)
        self.assertIn("Allow: /", self.client.get("/robots.txt").text)
        self.assertNotIn("Disallow: /tools", self.client.get("/robots.txt").text)

    def test_sitemap_lastmod_is_content_mtime_not_now(self):
        fake_now = datetime(2099, 6, 15, 12, 0, 0)
        with mock.patch.object(seo_mod, "datetime") as dt:
            dt.utcnow.return_value = fake_now
            dt.utcfromtimestamp = datetime.utcfromtimestamp
            dt.side_effect = lambda *a, **k: datetime(*a, **k)
            xml = self.client.get("/sitemap.xml").text
        self.assertNotIn("2099-06-15", xml)
        platform_mtime = datetime.utcfromtimestamp(
            (REPO_ROOT / "templates/pages/how_it_works.html").stat().st_mtime
        ).strftime("%Y-%m-%d")
        tree = ET.fromstring(xml)
        locs = {el.findtext("sm:loc", namespaces=SITEMAP_NS): el.findtext("sm:lastmod", namespaces=SITEMAP_NS) for el in tree.findall("sm:url", SITEMAP_NS)}
        self.assertEqual(locs.get("https://datakru.com/platform"), platform_mtime)

    def test_short_url_redirects(self):
        cases = {
            "/blog": "/blogs",
            "/signup": "/auth/register",
            "/login": "/auth/login",
        }
        for src, dest in cases.items():
            r = self.client.get(src, follow_redirects=False)
            self.assertEqual(r.status_code, 301, src)
            self.assertEqual(r.headers.get("location"), dest, src)

    def test_homepage_meta_and_json_ld(self):
        r = self.client.get("/")
        self.assertEqual(r.status_code, 200)
        self.assertIn(f'<meta name="description" content="{HOME_DESCRIPTION}">', r.text)
        self.assertIn(f'<meta property="og:description" content="{HOME_DESCRIPTION}">', r.text)
        self.assertIn(f'<meta name="twitter:description" content="{HOME_DESCRIPTION}">', r.text)
        self.assertIn("Give every builder the power to ship with data.", r.text)
        self.assertIn("Explore your data with built-in dashboards.", r.text)
        self.assertIn("Map columns across the files you uploaded.", r.text)
        self.assertNotIn("Ask questions. Get charts. No SQL required.", r.text)
        self.assertNotIn("Connect what was never meant to talk.", r.text)
        self.assertIn("<video", r.text)
        self.assertIn("autoplay", r.text)
        self.assertIn("playsinline", r.text)
        self.assertIn('preload="metadata"', r.text)
        self.assertIn("/static/demo/disha-demo.mp4", r.text)
        self.assertIn("/static/demo/disha-demo.webm", r.text)
        demo_dir = REPO_ROOT / "static" / "demo"
        for name, minimum in (
            ("disha-demo.mp4", 200_000),
            ("disha-demo.webm", 200_000),
            ("disha-demo-poster.png", 20_000),
        ):
            path = demo_dir / name
            self.assertTrue(path.is_file(), name)
            self.assertGreater(path.stat().st_size, minimum, name)
        blocks = re.findall(
            r'<script type="application/ld\+json">\s*(.*?)\s*</script>',
            r.text,
            flags=re.S,
        )
        self.assertTrue(blocks, "homepage JSON-LD missing")
        payload = json.loads(blocks[0])
        types = {node["@type"]: node for node in payload["@graph"]}
        org = types["Organization"]
        app_node = types["SoftwareApplication"]
        self.assertEqual(org["name"], "DataKru")
        self.assertEqual(org["url"], "https://datakru.com")
        self.assertIn("https://x.com/datakruHQ", org["sameAs"])
        self.assertIn("https://www.linkedin.com/company/datakruhq", org["sameAs"])
        self.assertEqual(app_node["applicationCategory"], "BusinessApplication")
        self.assertEqual(app_node["offers"]["price"], 0)
        self.assertEqual(app_node["offers"]["description"], "Free beta")

    def test_changelog_lists_todays_entry(self):
        r = self.client.get("/changelog")
        self.assertEqual(r.status_code, 200)
        self.assertIn("Honest platform copy", r.text)
        self.assertIn("Homepage Explore and Mapping copy matches what is live", r.text)
        self.assertIn("Homepage hero now plays a real product demo", r.text)
        self.assertIn("Disha chat now has a Show analytics option", r.text)
        self.assertIn("Analytics and lineage now reach Metabase and Marquez", r.text)
        self.assertIn("DataKru login now opens Metabase already signed in", r.text)
        self.assertIn("Models brings company-grade dbt to the workspace", r.text)
        self.assertIn("/changelog", self.client.get("/").text)

    def test_head_is_allowed_on_public_urls(self):
        for path in ("/", "/sitemap.xml", "/robots.txt", "/platform", "/changelog", "/web-assets/og-image.png", "/og-image.png"):
            r = self.client.head(path)
            self.assertNotEqual(r.status_code, 405, path)
            self.assertIn(r.status_code, {200, 301, 302}, path)
            self.assertEqual(r.content, b"", path)


if __name__ == "__main__":
    unittest.main()
