"""Blog index categories, social cards, newsletter storage, and post template."""

from __future__ import annotations

import json
import os
import re
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock
from xml.etree import ElementTree as ET

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT))

_TEST_DB = REPO_ROOT / "tests" / "_blog_index.sqlite"
os.environ["DATABASE_URL"] = f"sqlite:///{_TEST_DB}"
os.environ["RATE_LIMIT_DISABLED"] = "1"
if _TEST_DB.exists():
    _TEST_DB.unlink()

from fastapi.testclient import TestClient  # noqa: E402

from app import main as main_mod  # noqa: E402
from app.main import app  # noqa: E402

SITEMAP_NS = {"sm": "http://www.sitemaps.org/schemas/sitemap/0.9"}
LIST_TITLE = "DataKru Blog: Fix Messy CSVs, Data Quality and Pipeline Guides"
LIST_DESCRIPTION = (
    "Short, practical answers for cleaning CSVs, finding duplicates, missing values and bad dates, "
    "and building your first data pipeline. From the DataKru team."
)
OG_IMAGE = "https://datakru.com/web-assets/og-image.png"
REMOVED_FILTER_LABELS = (
    "AI",
    "Beta",
    "BI",
    "Data Democratization",
    "Data Science",
    "Open Source",
    "Vision",
    "Data Engineering",
)
QA_SLUG = "zz-test-csv-duplicates-quick-answer"
QA_POST = f"""---
slug: {QA_SLUG}
title: "How do I find duplicate rows in a CSV?"
author: DataKru
published_date: "2026-03-01"
date_modified: "2026-03-02"
category: Data Quality
tags:
  - Data Quality
quick_answer: "Sort the file and flag rows where every column matches the previous row."
faq:
  - question: "Does this catch near-duplicates?"
    answer: "No. Exact matches only."
featured: false
---

This is a template fixture for the question-answer post layout.
"""


def _json_ld_blocks(html: str) -> list:
    raw_blocks = re.findall(
        r'<script type="application/ld\+json">(.*?)</script>',
        html,
        flags=re.S,
    )
    return [json.loads(block) for block in raw_blocks]


def _topic_nav(html: str) -> str:
    match = re.search(r'<nav class="dk-blog-topics".*?</nav>', html, flags=re.S)
    return match.group(0) if match else ""


class BlogIndexTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.client = TestClient(app)

    def test_blogs_index_status_categories_and_single_list(self):
        r = self.client.get("/blogs")
        self.assertEqual(r.status_code, 200)
        html = r.text
        self.assertIn(f"<title>{LIST_TITLE}</title>", html)
        self.assertIn(f'<meta name="description" content="{LIST_DESCRIPTION}">', html)
        self.assertIn(f'<meta property="og:title" content="{LIST_TITLE}">', html)
        self.assertIn(f'<meta property="og:description" content="{LIST_DESCRIPTION}">', html)
        self.assertIn(f'<meta name="twitter:description" content="{LIST_DESCRIPTION}">', html)
        self.assertIn(f'<meta property="og:image" content="{OG_IMAGE}">', html)
        self.assertIn(f'<meta name="twitter:image" content="{OG_IMAGE}">', html)
        self.assertIn('<meta name="twitter:card" content="summary_large_image">', html)
        self.assertIn('<meta property="og:image:width" content="1200">', html)
        self.assertIn('<meta property="og:image:height" content="630">', html)

        nav = _topic_nav(html)
        for label in ("Data Quality", "Getting Started", "Pipelines", "Product Updates"):
            self.assertIn(f">{label}</a>", nav)
        for label in REMOVED_FILTER_LABELS:
            self.assertNotIn(f">{label}</a>", nav)

        self.assertIn("Latest posts", html)
        self.assertNotIn("Recent posts", html)
        self.assertNotIn("What's new", html)
        self.assertNotIn("What&#39;s new", html)

        slugs = re.findall(r'data-slug="([^"]+)"', html)
        self.assertEqual(len(slugs), len(set(slugs)))
        self.assertEqual(
            set(slugs),
            {
                "first-data-pipeline-15-minutes-free-beta",
                "what-is-data-engineering-why-business-needs-it",
                "introducing-datakru",
                "dont-deploy-on-diwali-open-the-sales-csv",
                "how-to-find-duplicates-in-a-csv",
                "introducing-datakru-shift",
            },
        )
        cards = re.findall(r'class="blog-post-card[^"]*"\s+data-slug="([^"]+)"', html)
        self.assertNotIn("first-data-pipeline-15-minutes-free-beta", cards)
        self.assertIn('id="blog-featured-article" data-slug="first-data-pipeline-15-minutes-free-beta"', html)

        image = self.client.get("/web-assets/og-image.png")
        self.assertEqual(image.status_code, 200)
        self.assertIn("image/png", image.headers.get("content-type", ""))
        import struct

        width, height = struct.unpack(">II", image.content[16:24])
        self.assertEqual((width, height), (1200, 630))

    def test_category_pages_follow_the_remap(self):
        def listed(path: str) -> set[str]:
            r = self.client.get(path)
            self.assertEqual(r.status_code, 200, path)
            return set(re.findall(r'class="blog-post-card[^"]*"\s+data-slug="([^"]+)"', r.text))

        self.assertEqual(
            listed("/blogs/tag/getting-started"),
            {"first-data-pipeline-15-minutes-free-beta"},
        )
        self.assertEqual(
            listed("/blogs/tag/pipelines"),
            {"what-is-data-engineering-why-business-needs-it"},
        )
        self.assertEqual(
            listed("/blogs/tag/product-updates"),
            {"introducing-datakru", "introducing-datakru-shift"},
        )
        self.assertEqual(
            listed("/blogs/tag/data-quality"),
            {
                "dont-deploy-on-diwali-open-the-sales-csv",
                "how-to-find-duplicates-in-a-csv",
            },
        )

    def test_post_social_and_blogposting(self):
        r = self.client.get("/blogs/introducing-datakru")
        self.assertEqual(r.status_code, 200)
        html = r.text
        self.assertIn('<meta property="og:type" content="article">', html)
        self.assertIn(
            '<meta property="og:image" content="https://datakru.com/static/blog/hero-introducing.svg">',
            html,
        )
        self.assertIn(
            '<meta name="twitter:image" content="https://datakru.com/static/blog/hero-introducing.svg">',
            html,
        )
        self.assertIn('property="article:published_time" content="2026-01-02T00:00:00Z"', html)
        self.assertIn('href="/auth/register">Try it on your CSV</a>', html)
        self.assertIn("blog_cta_click", html)
        cover = self.client.get("/static/blog/hero-introducing.svg")
        self.assertEqual(cover.status_code, 200)

        blocks = _json_ld_blocks(html)
        posting = next(block for block in blocks if block.get("@type") == "BlogPosting")
        self.assertEqual(posting["headline"], "Introducing DataKru")
        self.assertEqual(posting["datePublished"], "2026-01-02T00:00:00Z")
        self.assertEqual(posting["dateModified"], "2026-01-02T00:00:00Z")
        self.assertEqual(posting["author"]["name"], "Aditya Narayan Padhi")
        self.assertEqual(posting["publisher"]["name"], "DataKru")
        self.assertEqual(posting["image"], ["https://datakru.com/static/blog/hero-introducing.svg"])

    def test_shift_launch_post(self):
        slug = "introducing-datakru-shift"
        url = f"https://datakru.com/blogs/{slug}"
        cover = "https://datakru.com/static/blog/shift-launch-cover.png"
        desc = (
            "Shift is DataKru's AI inventory analyst. It checks your sales and inventory files every morning, "
            "flags products with less than 7 days of stock, and tells you when they recover. Free in beta."
        )
        r = self.client.get(f"/blogs/{slug}")
        self.assertEqual(r.status_code, 200)
        html = r.text
        self.assertIn("<title>Introducing DataKru Shift: Your AI Inventory Analyst | DataKru</title>", html)
        self.assertIn("<h1 class=\"dk-article-h1\">Introducing DataKru Shift: know what could sell out first</h1>", html)
        self.assertIn(f'<link rel="canonical" href="{url}">', html)
        for attr, name in (("name", "description"), ("property", "og:description"), ("name", "twitter:description")):
            self.assertIn(f'<meta {attr}="{name}" content="{desc.replace(chr(39), "&#39;")}">', html)
        self.assertIn(f'<meta property="og:image" content="{cover}">', html)
        self.assertIn(f'<meta name="twitter:image" content="{cover}">', html)
        alt = "DataKru Shift, your AI inventory analyst, with Kru the mascot"
        self.assertIn(f'alt="{alt}"', html)
        self.assertIn('width="1200" height="630"', html)
        self.assertEqual(self.client.get("/static/blog/shift-launch-cover.png").status_code, 200)

        blocks = _json_ld_blocks(html)
        self.assertEqual({b["@type"] for b in blocks}, {"BlogPosting", "BreadcrumbList", "FAQPage"})
        posting = next(b for b in blocks if b["@type"] == "BlogPosting")
        self.assertEqual(posting["datePublished"], "2026-12-15T00:00:00Z")
        self.assertEqual(posting["image"], [cover])
        self.assertEqual(posting["author"]["name"], "Aditya Narayan Padhi")
        self.assertEqual(posting["author"]["jobTitle"], "Founder, DataKru")
        crumbs = next(b for b in blocks if b["@type"] == "BreadcrumbList")["itemListElement"]
        self.assertEqual([c["name"] for c in crumbs], ["Home", "Blog", "Introducing DataKru Shift: know what could sell out first"])
        self.assertEqual(len(next(b for b in blocks if b["@type"] == "FAQPage")["mainEntity"]), 6)

        # CTAs: inline + footer, both to register with next=/tools/shift, both wired to blog_cta_click
        self.assertEqual(html.count('href="/auth/register?next=/tools/shift"'), 2)
        self.assertEqual(html.count("data-blog-cta="), 2)
        self.assertIn("blog_cta_click", html)
        self.assertIn("post: 'introducing-datakru-shift'", html)

        # video: muted, controls, no autoplay, cover as poster, file actually served
        video = re.search(r"<video[^>]*>", html).group(0)
        self.assertRegex(video, r"\bcontrols\b")
        self.assertRegex(video, r"\bmuted\b")
        self.assertNotIn("autoplay", html.lower().split("<video", 1)[1].split("</video>", 1)[0])
        self.assertIn('poster="/static/blog/shift-launch-cover.png"', video)
        self.assertEqual(self.client.get("/static/blog/kru-launch-1080p.mp4").status_code, 200)
        self.assertEqual(self.client.get("/static/blog/kru-launch-captions.vtt").status_code, 200)

        for href in ("/shift", "/docs/shift", "/blogs/how-to-find-duplicates-in-a-csv"):
            self.assertIn(f'href="{href}"', html)

        # first under "Latest posts", newest first
        index = self.client.get("/blogs").text
        cards = re.findall(r'class="blog-post-card[^"]*"\s+data-slug="([^"]+)"', index)
        self.assertEqual(cards[0], slug)

        sitemap = ET.fromstring(self.client.get("/sitemap.xml").text)
        locs = {
            el.findtext("sm:loc", namespaces=SITEMAP_NS): el.findtext("sm:lastmod", namespaces=SITEMAP_NS)
            for el in sitemap.findall("sm:url", SITEMAP_NS)
        }
        self.assertEqual(locs.get(url), "2026-12-15")

    def test_question_answer_template_faq_and_sitemap(self):
        path = REPO_ROOT / "blogs" / f"{QA_SLUG}.md"
        self.assertFalse(path.exists())
        path.write_text(QA_POST, encoding="utf-8")
        try:
            page = self.client.get(f"/blogs/{QA_SLUG}")
            self.assertEqual(page.status_code, 200)
            html = page.text
            self.assertIn("Quick answer", html)
            self.assertIn("Sort the file and flag rows where every column matches the previous row.", html)
            self.assertIn("Does this catch near-duplicates?", html)
            self.assertIn("No. Exact matches only.", html)
            self.assertIn(f'<meta property="og:image" content="{OG_IMAGE}">', html)
            self.assertIn('<meta name="twitter:card" content="summary_large_image">', html)
            self.assertIn('property="article:published_time" content="2026-03-01T00:00:00Z"', html)

            blocks = _json_ld_blocks(html)
            posting = next(block for block in blocks if block.get("@type") == "BlogPosting")
            faq = next(block for block in blocks if block.get("@type") == "FAQPage")
            self.assertEqual(posting["image"], [OG_IMAGE])
            self.assertEqual(posting["dateModified"], "2026-03-02T00:00:00Z")
            self.assertEqual(posting["author"]["name"], "Aditya Narayan Padhi")
            self.assertEqual(faq["mainEntity"][0]["name"], "Does this catch near-duplicates?")
            self.assertEqual(faq["mainEntity"][0]["acceptedAnswer"]["text"], "No. Exact matches only.")

            index = self.client.get("/blogs")
            self.assertIn(">Data Quality</a>", _topic_nav(index.text))

            sitemap = self.client.get("/sitemap.xml")
            self.assertEqual(sitemap.status_code, 200)
            tree = ET.fromstring(sitemap.text)
            locs = {
                el.findtext("sm:loc", namespaces=SITEMAP_NS): el.findtext("sm:lastmod", namespaces=SITEMAP_NS)
                for el in tree.findall("sm:url", SITEMAP_NS)
            }
            self.assertEqual(locs.get(f"https://datakru.com/blogs/{QA_SLUG}"), "2026-03-02")
            for slug in (
                "introducing-datakru",
                "what-is-data-engineering-why-business-needs-it",
                "first-data-pipeline-15-minutes-free-beta",
            ):
                self.assertIn(f"https://datakru.com/blogs/{slug}", locs)
                self.assertRegex(locs[f"https://datakru.com/blogs/{slug}"], r"^\d{4}-\d{2}-\d{2}$")
        finally:
            path.unlink(missing_ok=True)

    def test_newsletter_is_not_a_beta_signup(self):
        with tempfile.TemporaryDirectory() as tmp:
            beta = os.path.join(tmp, "beta.json")
            news = os.path.join(tmp, "news.json")
            with mock.patch.object(main_mod, "BETA_SIGNUPS_FILE", beta), mock.patch.object(
                main_mod, "NEWSLETTER_SUBSCRIBERS_FILE", news
            ):
                subscribed = self.client.post(
                    "/api/newsletter-subscribe",
                    data={"email": "reader@example.com", "source": "blog_newsletter"},
                    headers={"Accept": "application/json", "X-Requested-With": "XMLHttpRequest"},
                )
                self.assertEqual(subscribed.status_code, 200)
                self.assertFalse(os.path.exists(beta))
                rows = json.loads(Path(news).read_text(encoding="utf-8"))
                self.assertEqual(len(rows), 1)
                self.assertEqual(rows[0]["email"], "reader@example.com")
                self.assertEqual(rows[0]["source"], "blog_newsletter")

                again = self.client.post(
                    "/api/beta-signup",
                    data={"email": "reader@example.com", "source": "blog_newsletter"},
                    headers={"Accept": "application/json"},
                )
                self.assertEqual(again.status_code, 200)
                self.assertFalse(os.path.exists(beta))
                rows = json.loads(Path(news).read_text(encoding="utf-8"))
                self.assertEqual(len(rows), 1)

                beta_only = self.client.post(
                    "/api/beta-signup",
                    data={"email": "beta@example.com"},
                    headers={"Accept": "application/json"},
                )
                self.assertEqual(beta_only.status_code, 200)
                beta_rows = json.loads(Path(beta).read_text(encoding="utf-8"))
                self.assertEqual([row["email"] for row in beta_rows], ["beta@example.com"])
                self.assertNotIn("source", beta_rows[0])
                news_rows = json.loads(Path(news).read_text(encoding="utf-8"))
                self.assertEqual([row["email"] for row in news_rows], ["reader@example.com"])


if __name__ == "__main__":
    unittest.main()
