"""Public markdown-driven changelog."""
from __future__ import annotations

import os
import re
from dataclasses import dataclass
from datetime import date, datetime
from typing import List, Optional

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import HTMLResponse

from app.utils.templates import templates

router = APIRouter(tags=["Changelog"])

_PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
_CHANGELOG_DIR = os.path.join(_PROJECT_ROOT, "changelog")


@dataclass
class ChangelogEntry:
    slug: str
    title: str
    date: datetime
    html: str
    excerpt: str


def _parse_date(raw) -> Optional[datetime]:
    if raw is None:
        return None
    if isinstance(raw, datetime):
        dt = raw
    elif isinstance(raw, date):
        dt = datetime(raw.year, raw.month, raw.day)
    elif isinstance(raw, str):
        try:
            dt = datetime.fromisoformat(raw.replace("Z", "+00:00"))
        except ValueError:
            try:
                dt = datetime.strptime(raw[:10], "%Y-%m-%d")
            except ValueError:
                return None
    else:
        return None
    if dt.tzinfo:
        dt = dt.replace(tzinfo=None)
    return dt


def load_changelog_entries() -> List[ChangelogEntry]:
    try:
        import frontmatter
        import markdown
    except ImportError:
        return []

    if not os.path.isdir(_CHANGELOG_DIR):
        return []

    entries: List[ChangelogEntry] = []
    for name in sorted(os.listdir(_CHANGELOG_DIR)):
        if not name.endswith(".md"):
            continue
        path = os.path.join(_CHANGELOG_DIR, name)
        try:
            with open(path, "r", encoding="utf-8") as handle:
                doc = frontmatter.load(handle)
        except Exception:
            continue
        meta = doc.metadata
        date = _parse_date(meta.get("date") or meta.get("published_date"))
        if not date:
            continue
        slug = meta.get("slug") or re.sub(r"[^a-z0-9]+", "-", name[:-3].lower()).strip("-")
        title = meta.get("title") or name[:-3].replace("-", " ").title()
        html = markdown.markdown(doc.content or "", extensions=["extra", "nl2br"])
        plain = re.sub(r"<[^>]+>", " ", html)
        plain = re.sub(r"\s+", " ", plain).strip()
        excerpt = (meta.get("excerpt") or plain)[:220]
        entries.append(ChangelogEntry(slug=slug, title=title, date=date, html=html, excerpt=excerpt))

    entries.sort(key=lambda item: item.date, reverse=True)
    return entries


@router.get("/changelog", response_class=HTMLResponse)
async def changelog_page(request: Request):
    entries = load_changelog_entries()
    return templates.TemplateResponse(
        "pages/changelog.html",
        {
            "request": request,
            "entries": entries,
        },
    )


@router.get("/changelog/{slug}", response_class=HTMLResponse)
async def changelog_entry_page(request: Request, slug: str):
    for entry in load_changelog_entries():
        if entry.slug == slug:
            return templates.TemplateResponse(
                "pages/changelog.html",
                {
                    "request": request,
                    "entries": [entry],
                    "single": True,
                },
            )
    raise HTTPException(status_code=404, detail="Changelog entry not found")
