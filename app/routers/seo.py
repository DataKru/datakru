"""
SEO: sitemap.xml and robots.txt
"""
from __future__ import annotations

from datetime import datetime
from typing import List, Tuple

from fastapi import APIRouter, Response

from app.routers.blogs import _escape_xml, _get_blog_base_url, get_public_posts_sorted

router = APIRouter(tags=["SEO"])

# (path, changefreq, priority) — main site URLs to index
STATIC_SITEMAP_ENTRIES: List[Tuple[str, str, str]] = [
    ("/", "weekly", "1.0"),
    ("/blogs", "daily", "0.95"),
    ("/platform", "monthly", "0.7"),
    ("/tools", "monthly", "0.75"),
    ("/docs", "monthly", "0.7"),
    ("/about", "monthly", "0.65"),
    ("/pricing", "monthly", "0.65"),
    ("/tools/ingestion", "weekly", "0.55"),
    ("/tools/quality", "weekly", "0.55"),
    ("/tools/standardization", "weekly", "0.55"),
    ("/tools/mapping", "weekly", "0.55"),
    ("/tools/transformation", "weekly", "0.55"),
    ("/tools/eda", "weekly", "0.55"),
    ("/tools/pipeline", "weekly", "0.55"),
    ("/tools/ml", "weekly", "0.45"),
    ("/tools/lineage", "weekly", "0.55"),
]


def _w3c_date(dt: datetime) -> str:
    if dt.tzinfo:
        dt = dt.replace(tzinfo=None)
    return dt.strftime("%Y-%m-%d")


@router.get("/sitemap.xml", response_class=Response)
async def sitemap_xml():
    base = _get_blog_base_url()
    lines = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">',
    ]
    now = datetime.utcnow()
    today = _w3c_date(now)

    for path, changefreq, priority in STATIC_SITEMAP_ENTRIES:
        loc = f"{base}{path}"
        lines.append("  <url>")
        lines.append(f"    <loc>{_escape_xml(loc)}</loc>")
        lines.append(f"    <lastmod>{today}</lastmod>")
        lines.append(f"    <changefreq>{changefreq}</changefreq>")
        lines.append(f"    <priority>{priority}</priority>")
        lines.append("  </url>")

    for post in get_public_posts_sorted():
        loc = f"{base}/blogs/{post.slug}"
        last = getattr(post, "date_modified", None) or post.published_date
        lines.append("  <url>")
        lines.append(f"    <loc>{_escape_xml(loc)}</loc>")
        lines.append(f"    <lastmod>{_w3c_date(last)}</lastmod>")
        lines.append("    <changefreq>monthly</changefreq>")
        lines.append("    <priority>0.8</priority>")
        lines.append("  </url>")

    lines.append("</urlset>")
    xml = "\n".join(lines) + "\n"
    return Response(content=xml, media_type="application/xml")


@router.get("/robots.txt", response_class=Response)
async def robots_txt():
    base = _get_blog_base_url()
    body = "\n".join(
        [
            "User-agent: *",
            "Allow: /",
            "",
            f"Sitemap: {base}/sitemap.xml",
            "",
        ]
    )
    return Response(content=body, media_type="text/plain; charset=utf-8")
