"""Launch-day marketing surface: Shift demo dates and time, the /shift page, the single launch flag, no festival teaser."""

import json
import os
import re
import unittest
from contextlib import contextmanager
from pathlib import Path

from fastapi.testclient import TestClient

from app.main import app

HOME_LAUNCHED = (
    "DataKru is the data workspace for builders. Upload files, check quality, and run pipelines in one place. "
    "New: Shift, daily stockout checks from your sales and inventory files."
)
SHIFT_TITLE = "DataKru Shift: Daily Stockout Checks for Your Sales and Inventory"
SHIFT_DESC = (
    "Shift checks your sales and inventory files every morning, flags products that could run out in the next "
    "7 days, and alerts you when they recover. Free in beta."
)
BANNED_ON_SHIFT_PAGE = ("ai-powered", "revolutionary", "connectors live", "voice", "festival")
PUBLIC_PAGES = ("/", "/tools", "/pricing", "/docs", "/docs/shift", "/changelog", "/about", "/platform", "/privacy", "/terms", "/support")


@contextmanager
def launched(value):
    previous = os.environ.get("SHIFT_PUBLIC_ACCESS")
    if value:
        os.environ["SHIFT_PUBLIC_ACCESS"] = "1"
    else:
        os.environ.pop("SHIFT_PUBLIC_ACCESS", None)
    try:
        yield
    finally:
        if previous is None:
            os.environ.pop("SHIFT_PUBLIC_ACCESS", None)
        else:
            os.environ["SHIFT_PUBLIC_ACCESS"] = previous


def _meta(html, attr, name):
    m = re.search(rf'<meta {attr}="{re.escape(name)}" content="([^"]*)"', html)
    return m.group(1) if m else None


def _json_ld(html):
    return [json.loads(b) for b in re.findall(r'<script type="application/ld\+json">(.*?)</script>', html, re.S)]


class MarketingLaunch(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client = TestClient(app)

    # -- 1. no festival teaser ------------------------------------------------------------------------

    def test_no_festival_text_on_public_pages(self):
        for flag in (False, True):
            with launched(flag):
                for path in PUBLIC_PAGES:
                    body = self.client.get(path).text.lower()
                    for word in ("dussehra", "diwali", "festival"):
                        self.assertNotIn(word, body, f"{word!r} on {path} (launched={flag})")

    def test_changelog_entry_and_welcome_email_do_not_mention_the_festival(self):
        self.assertNotIn("festival", self.client.get("/changelog/2026-11-01-disha-show-analytics").text.lower())
        from app.services.welcome_email import _plain_body

        self.assertNotIn("festival", _plain_body(display="A", username="a", site="https://datakru.com").lower())

    def test_roadmap_keeps_the_other_three_cards(self):
        body = self.client.get("/").text
        for name in ("Observability", "Governance", "Streaming"):
            self.assertIn(f">{name}</h3>", body)
        self.assertEqual(body.count('class="dk-coming-card"'), 3)

    # -- 2 + 5. demo dates and check time -------------------------------------------------------------

    def test_demo_uses_december_dates_and_the_video_check_time(self):
        for flag in (False, True):
            with launched(flag):
                body = self.client.get("/").text
            for label in ("Dec 13", "Dec 14", "Dec 15"):
                self.assertIn(f">{label}<", body)
            for stale in ("Mar 7", "Mar 8", "Mar 9", "9:00 AM"):
                self.assertNotIn(stale, body)
            self.assertIn("8:30 AM IST check", body)
            for kept in ("Sample data", "Sample only. Nothing is uploaded or saved.", "Dashed line = 7-day threshold",
                         "Healthy", "At risk", "Recovered", ">20d<", ">5d<", ">8.75d<",
                         "Recovery watch is on. Waiting for P2 to climb back above 7 days."):
                self.assertIn(kept, body)

    def test_bundled_sample_data_is_dated_in_december(self):
        from app.services.shift.dates import SAMPLE_AS_OF_DATE

        self.assertEqual(SAMPLE_AS_OF_DATE, "2026-12-13")
        for csv in Path("static/demo/shift").rglob("*.csv"):
            self.assertNotIn("2026-03", csv.read_text(), csv)

    # -- 3. one launch flag ---------------------------------------------------------------------------

    def test_before_launch_everything_says_launching_soon_and_shift_page_is_hidden(self):
        with launched(False):
            home = self.client.get("/")
            self.assertEqual(self.client.get("/shift").status_code, 404)
            sitemap = self.client.get("/sitemap.xml").text
        self.assertIn("Launching soon", home.text)
        self.assertNotIn("New: Shift", home.text)
        self.assertNotIn('href="/shift"', home.text)
        self.assertNotIn("https://datakru.com/shift</loc>", sitemap)

    def test_after_launch_everything_says_new_and_points_to_the_shift_page(self):
        with launched(True):
            html = self.client.get("/").text
        self.assertNotIn("Launching soon", html)
        self.assertRegex(html, r'dk-sample-run-launch">New<')
        for attr, name in (("name", "description"), ("property", "og:description"), ("name", "twitter:description")):
            self.assertEqual(_meta(html, attr, name), HOME_LAUNCHED)
        graph = _json_ld(html)[0]["@graph"]
        self.assertEqual(graph[1]["description"], HOME_LAUNCHED)
        self.assertEqual(graph[2]["url"], "https://datakru.com/shift")
        self.assertIn("What works today is upload → quality → pipeline → jobs → lineage, plus Shift’s daily stockout checks.", html)
        # nav, hero button and footer all go to /shift
        self.assertGreaterEqual(html.count('href="/shift"'), 3)
        self.assertNotIn('href="#sample-run"', html)

    # -- 4. /shift page -------------------------------------------------------------------------------

    def test_shift_page_content_and_metadata(self):
        with launched(True):
            resp = self.client.get("/shift")
        self.assertEqual(resp.status_code, 200)
        html = resp.text
        self.assertIn(f"<title>{SHIFT_TITLE}</title>", html)
        self.assertEqual(_meta(html, "name", "description"), SHIFT_DESC)
        self.assertEqual(_meta(html, "property", "og:description"), SHIFT_DESC)
        self.assertEqual(_meta(html, "name", "twitter:description"), SHIFT_DESC)
        self.assertEqual(_meta(html, "property", "og:title"), SHIFT_TITLE)
        self.assertIn('<link rel="canonical" href="https://datakru.com/shift">', html)
        # the launch cover replaces the generic site card on /shift (OG, Twitter and JSON-LD)
        cover = "https://datakru.com/static/blog/shift-launch-cover.png"
        self.assertEqual(_meta(html, "property", "og:image"), cover)
        self.assertEqual(_meta(html, "name", "twitter:image"), cover)
        self.assertNotIn("https://datakru.com/web-assets/og-image.png", html)
        self.assertIn("Know what could sell out first.", html)
        self.assertIn(
            "Every morning, Shift checks your sales and inventory files and publishes a brief of products with less than 7 days of stock. "
            "Ask how many units you need, see where each answer came from, and get an alert when stock recovers.",
            html,
        )
        self.assertIn('href="/auth/register?next=/tools/shift"', html)
        self.assertIn(">Try Shift free<", html)
        self.assertIn('href="/auth/login?next=/tools/shift"', html)
        self.assertIn("shift_cta_click", html)
        for step in ("Upload sales.csv and inventory.csv", "Shift checks them on a daily schedule",
                     "Get the brief, ask questions, and set recovery watches"):
            self.assertIn(step, html)
        self.assertIn("For anyone who gets a daily sales and inventory export: online stores, D2C brands and small retail teams.", html)
        self.assertIn("Free beta with fair-use limits. Upload-first: warehouse and API connectors are not live yet.", html)
        # the demo component, with the December dates and the same check time as the video
        for needle in ("data-sample-run", "Dec 13", "Dec 14", "Dec 15", "8:30 AM IST check", "Sample data"):
            self.assertIn(needle, html)
        # the launch video slot exists but stays hidden until a file is added
        self.assertRegex(html, r'id="launch-video"[^>]*\bhidden\b')

    def test_shift_page_json_ld(self):
        with launched(True):
            html = self.client.get("/shift").text
        data = _json_ld(html)[0]
        self.assertEqual(data["@type"], "SoftwareApplication")
        self.assertEqual(data["name"], "DataKru Shift")
        self.assertEqual(data["offers"]["price"], 0)
        self.assertEqual(data["url"], "https://datakru.com/shift")
        self.assertEqual(data["description"], SHIFT_DESC)
        self.assertEqual(data["image"], "https://datakru.com/static/blog/shift-launch-cover.png")

    def test_shift_page_has_no_banned_words(self):
        with launched(True):
            text = self.client.get("/shift").text.lower()
        for word in BANNED_ON_SHIFT_PAGE:
            self.assertNotIn(word, text)

    def test_sitemap_lists_shift_with_the_launch_lastmod(self):
        with launched(True):
            xml = self.client.get("/sitemap.xml").text
        self.assertRegex(xml, r"<loc>https://datakru.com/shift</loc>\s*<lastmod>2026-12-15</lastmod>")

    def test_shared_demo_script_is_served(self):
        resp = self.client.get("/static/js/shift_sample_run.js")
        self.assertEqual(resp.status_code, 200)
        self.assertIn("data-sample-run", resp.text)

    # -- 6. http -> https -----------------------------------------------------------------------------

    def test_ingress_controller_config_makes_http_redirects_301(self):
        import yaml

        cfg = yaml.safe_load(Path("k8s/base/ingress-nginx-hsts-configmap-patch.yaml").read_text())
        self.assertEqual(cfg["data"]["http-redirect-code"], "301")
        ingress = Path("k8s/base/ingress.yaml").read_text()
        self.assertIn('ssl-redirect: "true"', ingress)
        www = Path("k8s/base/ingress-www-redirect.yaml").read_text()
        self.assertIn("permanent-redirect", www)


if __name__ == "__main__":
    unittest.main()
