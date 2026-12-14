"""
SEO: sitemap.xml and robots.txt
"""
from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import List, Optional, Tuple

from fastapi import APIRouter, Response

from app.routers.blogs import _escape_xml, _get_blog_base_url, get_public_posts_sorted

router = APIRouter(tags=["SEO"])

_PROJECT_ROOT = Path(__file__).resolve().parents[2]

# (path, changefreq, priority, content sources for lastmod)
# Login-walled /tools/* pages stay out of the sitemap; /tools index is public.
STATIC_SITEMAP_ENTRIES: List[Tuple[str, str, str, Tuple[str, ...]]] = [
    ("/", "weekly", "1.0", ("templates/marketing_home.html",)),
    ("/blogs", "daily", "0.95", ("blogs", "templates/blogs")),
    ("/platform", "monthly", "0.7", ("templates/pages/how_it_works.html",)),
    ("/tools", "monthly", "0.75", ("templates/pages/tools.html",)),
    ("/atlas", "weekly", "0.7", ("templates/pages/atlas.html",)),
    ("/docs", "monthly", "0.7", ("templates/pages/docs.html",)),
    ("/docs/shift", "monthly", "0.6", ("templates/pages/shift_guide.html",)),
    ("/about", "monthly", "0.65", ("templates/pages/about.html",)),
    ("/pricing", "monthly", "0.65", ("templates/pages/pricing.html",)),
    ("/changelog", "weekly", "0.6", ("changelog", "templates/pages/changelog.html")),
    ("/privacy", "yearly", "0.4", ("templates/pages/privacy.html",)),
    ("/terms", "yearly", "0.4", ("templates/pages/terms.html",)),
    ("/cookies", "yearly", "0.4", ("templates/pages/cookies.html",)),
    ("/support", "monthly", "0.5", ("templates/pages/support.html",)),
    ("/security", "monthly", "0.5", ("templates/pages/security.html",)),
    ("/api/reference", "monthly", "0.55", ("app/main.py",)),
]


def _w3c_date(dt: datetime) -> str:
    if dt.tzinfo:
        dt = dt.replace(tzinfo=None)
    return dt.strftime("%Y-%m-%d")


def _mtime_datetime(path: Path) -> Optional[datetime]:
    try:
        return datetime.utcfromtimestamp(path.stat().st_mtime)
    except OSError:
        return None


def _sources_lastmod(sources: Tuple[str, ...]) -> Optional[str]:
    """Return the latest file mtime among sources. Never use request/build time."""
    latest: Optional[datetime] = None
    for rel in sources:
        path = _PROJECT_ROOT / rel
        if path.is_file():
            stamp = _mtime_datetime(path)
            if stamp and (latest is None or stamp > latest):
                latest = stamp
        elif path.is_dir():
            for child in path.rglob("*"):
                if not child.is_file() or child.name.startswith("."):
                    continue
                stamp = _mtime_datetime(child)
                if stamp and (latest is None or stamp > latest):
                    latest = stamp
    if latest is None:
        return None
    return _w3c_date(latest)


@router.get("/sitemap.xml", response_class=Response)
async def sitemap_xml():
    base = _get_blog_base_url()
    lines = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">',
    ]

    for path, changefreq, priority, sources in STATIC_SITEMAP_ENTRIES:
        loc = f"{base}{path}"
        lastmod = _sources_lastmod(sources)
        lines.append("  <url>")
        lines.append(f"    <loc>{_escape_xml(loc)}</loc>")
        if lastmod:
            lines.append(f"    <lastmod>{lastmod}</lastmod>")
        lines.append(f"    <changefreq>{changefreq}</changefreq>")
        lines.append(f"    <priority>{priority}</priority>")
        lines.append("  </url>")

    from app.utils.site_flags import shift_public

    if shift_public():
        # Launch page: fixed lastmod (the launch date), not a file mtime.
        lines.append("  <url>")
        lines.append(f"    <loc>{_escape_xml(base + '/shift')}</loc>")
        lines.append("    <lastmod>2026-12-15</lastmod>")
        lines.append("    <changefreq>weekly</changefreq>")
        lines.append("    <priority>0.9</priority>")
        lines.append("  </url>")

    from app.routers.changelog import load_changelog_entries

    for entry in load_changelog_entries():
        loc = f"{base}/changelog/{entry.slug}"
        lines.append("  <url>")
        lines.append(f"    <loc>{_escape_xml(loc)}</loc>")
        lines.append(f"    <lastmod>{_w3c_date(entry.date)}</lastmod>")
        lines.append("    <changefreq>yearly</changefreq>")
        lines.append("    <priority>0.4</priority>")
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
            "Disallow: /auth/",
            "Disallow: /health",
            "",
            f"Sitemap: {base}/sitemap.xml",
            "",
        ]
    )
    return Response(content=body, media_type="text/plain; charset=utf-8")
