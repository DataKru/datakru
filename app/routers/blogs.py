"""
Blog Router
Handles blog listing, individual blog posts, and blog management
"""
from fastapi import APIRouter, Request, Depends, HTTPException
from fastapi.responses import HTMLResponse, RedirectResponse, Response
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session
from typing import List, Optional, Any, Dict
from datetime import datetime
import os
import re
import struct
from urllib.parse import quote, urljoin

from app.database import get_db
from app.routers.auth import get_current_user_from_cookie
from app.utils.analytics import get_ga4_context
from app.utils.templates import templates  # Use shared templates with GA4 support

router = APIRouter(prefix="/blogs", tags=["blogs"])

LIST_PAGE_TITLE = "DataKru Blog: Fix Messy CSVs, Data Quality and Pipeline Guides"
LIST_SEO_DESCRIPTION = (
    "Short, practical answers for cleaning CSVs, finding duplicates, missing values and bad dates, "
    "and building your first data pipeline. From the DataKru team."
)
BLOG_SCHEMA_AUTHOR = "Aditya Narayan Padhi"
SITE_OG_IMAGE_PATH = "web-assets/og-image.png"
SIGNUP_PATH = "/auth/register"

# Filter only shows these, and only when at least one published post uses them.
ALLOWED_CATEGORIES = (
    "Data Quality",
    "Getting Started",
    "Pipelines",
    "Product Updates",
)
_ALLOWED_BY_KEY = {name.lower(): name for name in ALLOWED_CATEGORIES}

# Existing posts keep their slugs and body. The listing category is remapped here.
_CATEGORY_BY_SLUG = {
    "first-data-pipeline-15-minutes-free-beta": "Getting Started",
    "what-is-data-engineering-why-business-needs-it": "Pipelines",
    "introducing-datakru": "Product Updates",
}
_CATEGORY_BY_TITLE_PREFIX = (
    ("your first data pipeline in 15 minutes", "Getting Started"),
    ("what is data engineering", "Pipelines"),
    ("introducing datakru", "Product Updates"),
)


async def get_user_or_none(request: Request, db: Session = Depends(get_db)):
    """Get user from cookie or return None (for public pages)"""
    session_token = request.cookies.get("session_token")
    if not session_token:
        return None
    try:
        return await get_current_user_from_cookie(session_token=session_token, db=db)
    except Exception:
        return None


# Blog post model (can be moved to models.py later)
class BlogPost:
    def __init__(
        self,
        slug: str,
        title: str,
        content: str,
        author: str,
        published_date: datetime,
        tags: List[str] = None,
        excerpt: str = None,
        featured: bool = False,
        featured_image: Optional[str] = None,
        date_modified: Optional[datetime] = None,
        category: Optional[str] = None,
        quick_answer: str = "",
        faqs: Optional[List[Dict[str, str]]] = None,
        seo_title: Optional[str] = None,
        meta_description: Optional[str] = None,
        featured_image_alt: Optional[str] = None,
        cta_url: Optional[str] = None,
        cta_label: Optional[str] = None,
        author_title: Optional[str] = None,
    ):
        self.slug = slug
        self.title = title
        self.content = content
        self.author = author
        self.published_date = published_date
        self.tags = tags or []
        self.excerpt = excerpt or content[:200] + "..." if len(content) > 200 else content
        self.featured = featured
        self.featured_image = featured_image
        self.date_modified = date_modified or published_date
        self.category = category
        self.quick_answer = (quick_answer or "").strip()
        self.faqs = faqs or []
        self.seo_title = (seo_title or "").strip() or None
        # Optional per-post overrides (frontmatter). Unset keeps the default behaviour.
        self.meta_description = (meta_description or "").strip() or None
        self.featured_image_alt = (featured_image_alt or "").strip() or None
        self.cta_url = (cta_url or "").strip() or None
        self.cta_label = (cta_label or "").strip() or None
        self.author_title = (author_title or "").strip() or None


def _reading_minutes(html: str) -> int:
    """Approximate reading time from HTML content (~200 wpm)."""
    text = re.sub(r"<[^>]+>", " ", html or "")
    text = re.sub(r"\s+", " ", text).strip()
    n = len(text.split()) if text else 0
    return max(1, round(n / 200))


def _enrich_posts(posts_list: List[BlogPost]) -> List[BlogPost]:
    for p in posts_list:
        setattr(p, "reading_minutes", _reading_minutes(p.content))
    return posts_list


def _slugify_tag_label(s: str) -> str:
    """Match URL segment to tag (e.g. data-democratization ↔ 'Data Democratization')."""
    return re.sub(r"[^a-z0-9]+", "-", (s or "").lower()).strip("-")


def _canonical_category(label: Any) -> Optional[str]:
    key = _to_safe_text(label).lower()
    return _ALLOWED_BY_KEY.get(key)


def _resolve_category(slug: str, title: str, raw_category: Any, tags: List[str]) -> Optional[str]:
    """One listing category per post. Explicit remaps win over leftover tags."""
    mapped = _CATEGORY_BY_SLUG.get(slug)
    if mapped:
        return mapped
    title_l = (title or "").strip().lower()
    for prefix, category in _CATEGORY_BY_TITLE_PREFIX:
        if title_l.startswith(prefix):
            return category
    explicit = _canonical_category(raw_category)
    if explicit:
        return explicit
    for tag in tags:
        canon = _canonical_category(tag)
        if canon:
            return canon
    return None


def categories_with_posts(posts_list: List[BlogPost]) -> List[str]:
    """Allowed categories that have at least one published post, in display order."""
    present = {p.category for p in posts_list if getattr(p, "category", None)}
    return [name for name in ALLOWED_CATEGORIES if name in present]


def _category_for_slug(tag: str) -> Optional[str]:
    slug = _slugify_tag_label(tag)
    for name in ALLOWED_CATEGORIES:
        if _slugify_tag_label(name) == slug:
            return name
    return None


def _filter_posts_by_tag(tag: str, posts_list: List[BlogPost]) -> List[BlogPost]:
    """Canonical category URLs use the remapped category. Older tag URLs still resolve."""
    canonical = _category_for_slug(tag)
    if canonical:
        return [p for p in posts_list if p.category == canonical]
    slug = _slugify_tag_label(tag)
    return [p for p in posts_list if any(_slugify_tag_label(t) == slug for t in (p.tags or []))]


def _parse_faqs(raw: Any) -> List[Dict[str, str]]:
    if not isinstance(raw, list):
        return []
    faqs: List[Dict[str, str]] = []
    for item in raw:
        if not isinstance(item, dict):
            continue
        question = _to_safe_text(item.get("question") or item.get("q") or item.get("name"))
        answer = _to_safe_text(item.get("answer") or item.get("a") or item.get("text"))
        if question and answer:
            faqs.append({"question": question, "answer": answer})
    return faqs


def _to_safe_text(value: Any) -> str:
    """Normalize frontmatter values that may arrive as dict/list via CMS."""
    if value is None:
        return ""
    if isinstance(value, str):
        return value.strip()
    if isinstance(value, dict):
        for k in ("src", "url", "path", "title", "label", "name", "value"):
            v = value.get(k)
            if isinstance(v, str) and v.strip():
                return v.strip()
        return ""
    if isinstance(value, list):
        parts = [_to_safe_text(v) for v in value]
        return ", ".join([p for p in parts if p])
    return str(value).strip()


def _normalize_tags(raw_tags: Any) -> List[str]:
    if not raw_tags:
        return []
    if isinstance(raw_tags, str):
        raw_items = [x.strip() for x in raw_tags.split(",")]
    elif isinstance(raw_tags, list):
        raw_items = [_to_safe_text(x) for x in raw_tags]
    else:
        raw_items = [_to_safe_text(raw_tags)]
    # dedupe while preserving order
    out: List[str] = []
    seen = set()
    for t in raw_items:
        if not t:
            continue
        key = t.lower()
        if key in seen:
            continue
        seen.add(key)
        out.append(t)
    return out


def _get_blog_base_url() -> str:
    """Base URL for blog links (e.g. in RSS). Set BLOG_BASE_URL in env or use default."""
    return os.getenv("BLOG_BASE_URL", "https://datakru.com").rstrip("/")


def _default_og_image_url() -> str:
    return urljoin(_get_blog_base_url() + "/", SITE_OG_IMAGE_PATH)


def _og_image_dimensions(url: str) -> Dict[str, Optional[int]]:
    """Width and height only for the 1200×630 site card. Cover art may differ."""
    path = (url or "").split("?", 1)[0].rstrip("/")
    if path.endswith("/web-assets/og-image.png") or path.endswith("/og-image.png"):
        return {"og_image_width": 1200, "og_image_height": 630}
    return {"og_image_width": None, "og_image_height": None}


def _local_image_size(path_or_url: str) -> tuple:
    """(width, height) of a PNG served from /static/, so the cover figure reserves the right space.
    Falls back to the legacy 1200×675 box for anything else (SVG, remote, missing)."""
    default = (1200, 675)
    p = (path_or_url or "").split("?", 1)[0]
    if not (p.startswith("/static/") and p.lower().endswith(".png")):
        return default
    _root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    try:
        with open(os.path.join(_root, p.lstrip("/")), "rb") as f:
            head = f.read(24)
        if head[:8] != b"\x89PNG\r\n\x1a\n":
            return default
        w, h = struct.unpack(">II", head[16:24])
        return (w, h) if w and h else default
    except (OSError, struct.error):
        return default


def _iso_utc(dt: datetime) -> str:
    if dt.tzinfo:
        dt = dt.replace(tzinfo=None)
    return dt.strftime("%Y-%m-%dT%H:%M:%SZ")


def _absolute_image_url(path_or_url: str) -> str:
    if not path_or_url:
        return _default_og_image_url()
    p = path_or_url.strip()
    if p.startswith("http://") or p.startswith("https://"):
        return p
    if not p.startswith("/"):
        p = "/" + p
    return urljoin(_get_blog_base_url() + "/", p.lstrip("/"))


def get_public_posts_sorted() -> List[BlogPost]:
    """Published posts, newest first (for sitemap, feeds)."""
    return _enrich_posts(sorted(_get_posts(), key=lambda x: x.published_date, reverse=True))


def _meta_description(text: str, max_len: int = 160) -> str:
    plain = re.sub(r"<[^>]+>", " ", text or "")
    plain = re.sub(r"\s+", " ", plain).strip()
    if len(plain) <= max_len:
        return plain
    return plain[: max_len - 1].rsplit(" ", 1)[0] + "…"


def _article_json_ld(post: BlogPost, canonical_url: str, og_image: str) -> Dict[str, Any]:
    base = _get_blog_base_url()
    published = post.published_date
    modified = post.date_modified or published
    desc = _meta_description(post.excerpt or "", 300)
    author: Dict[str, Any] = {"@type": "Person", "name": BLOG_SCHEMA_AUTHOR}
    if post.author_title:
        author["jobTitle"] = post.author_title
    return {
        "@context": "https://schema.org",
        "@type": "BlogPosting",
        "headline": post.title,
        "description": desc,
        "image": [og_image],
        "datePublished": _iso_utc(published),
        "dateModified": _iso_utc(modified),
        "author": author,
        "publisher": {
            "@type": "Organization",
            "name": "DataKru",
            "url": base,
            "logo": {
                "@type": "ImageObject",
                "url": urljoin(base + "/", "static/android-chrome-512x512.png"),
            },
        },
        "mainEntityOfPage": {"@type": "WebPage", "@id": canonical_url},
        "url": canonical_url,
    }


def _faq_json_ld(faqs: List[Dict[str, str]]) -> Optional[Dict[str, Any]]:
    if not faqs:
        return None
    return {
        "@context": "https://schema.org",
        "@type": "FAQPage",
        "mainEntity": [
            {
                "@type": "Question",
                "name": item["question"],
                "acceptedAnswer": {"@type": "Answer", "text": item["answer"]},
            }
            for item in faqs
        ],
    }


def _breadcrumb_json_ld(post: BlogPost, canonical_url: str) -> Dict[str, Any]:
    base = _get_blog_base_url()
    return {
        "@context": "https://schema.org",
        "@type": "BreadcrumbList",
        "itemListElement": [
            {
                "@type": "ListItem",
                "position": 1,
                "name": "Home",
                "item": base,
            },
            {
                "@type": "ListItem",
                "position": 2,
                "name": "Blog",
                "item": f"{base}/blogs",
            },
            {
                "@type": "ListItem",
                "position": 3,
                "name": post.title,
                "item": canonical_url,
            },
        ],
    }


def _blog_index_json_ld() -> Dict[str, Any]:
    base = _get_blog_base_url()
    posts = get_public_posts_sorted()[:20]
    blog_posts = []
    for p in posts:
        blog_posts.append(
            {
                "@type": "BlogPosting",
                "headline": p.title,
                "url": f"{base}/blogs/{p.slug}",
                "datePublished": p.published_date.strftime("%Y-%m-%d"),
            }
        )
    return {
        "@context": "https://schema.org",
        "@type": "Blog",
        "name": "DataKru Blog",
        "description": LIST_SEO_DESCRIPTION,
        "url": f"{base}/blogs",
        "publisher": {"@type": "Organization", "name": "DataKru", "url": base},
        "blogPost": blog_posts,
    }


def _rss_date(dt: datetime) -> str:
    """Format datetime for RSS pubDate (RFC 2822)."""
    return dt.strftime("%a, %d %b %Y %H:%M:%S GMT")


def _escape_xml(text: str) -> str:
    """Escape text for use in XML content."""
    if not text:
        return ""
    return (
        text.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
        .replace("'", "&apos;")
    )


def _parse_meta_datetime(raw) -> Optional[datetime]:
    if raw is None:
        return None
    if isinstance(raw, datetime):
        dt = raw
    elif isinstance(raw, str):
        try:
            dt = datetime.fromisoformat(raw.replace("Z", "+00:00"))
        except ValueError:
            try:
                dt = datetime.strptime(raw[:10], "%Y-%m-%d")
            except ValueError:
                return None
        if dt.tzinfo:
            dt = dt.replace(tzinfo=None)
        return dt
    return None


def _load_posts_from_markdown() -> List[BlogPost]:
    """Load blog posts from blogs/*.md (frontmatter + body). Only includes posts with published_at <= now."""
    try:
        import frontmatter
        import markdown
    except ImportError:
        return []

    # Project root: app/routers/blogs.py -> app/routers -> app -> project root
    _root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    blogs_dir = os.path.join(_root, "blogs")
    if not os.path.isdir(blogs_dir):
        return []

    now = datetime.utcnow()
    posts = []
    for name in sorted(os.listdir(blogs_dir)):
        if not name.endswith(".md"):
            continue
        path = os.path.join(blogs_dir, name)
        try:
            with open(path, "r", encoding="utf-8") as f:
                doc = frontmatter.load(f)
        except Exception:
            continue
        meta = doc.metadata
        slug = meta.get("slug") or re.sub(r"[^a-z0-9]+", "-", name[:-3].lower()).strip("-")
        title = meta.get("title") or name[:-3].replace("-", " ").title()
        author = meta.get("author", "DataKru Team")
        raw_date = meta.get("published_date") or meta.get("date")
        if not raw_date:
            continue
        if isinstance(raw_date, datetime):
            published_date = raw_date
        elif isinstance(raw_date, str):
            try:
                published_date = datetime.fromisoformat(raw_date.replace("Z", "+00:00"))
                if published_date.tzinfo:
                    published_date = published_date.replace(tzinfo=None)
            except ValueError:
                try:
                    published_date = datetime.strptime(raw_date[:10], "%Y-%m-%d")
                except ValueError:
                    continue
        else:
            continue
        if published_date > now:
            continue
        tags = _normalize_tags(meta.get("tags") or [])
        excerpt = _to_safe_text(meta.get("excerpt") or "")
        category = _resolve_category(slug, title, meta.get("category"), tags)
        quick_answer = _to_safe_text(meta.get("quick_answer") or meta.get("quickAnswer") or "")
        faqs = _parse_faqs(meta.get("faq") or meta.get("faqs"))
        seo_title = _to_safe_text(meta.get("seo_title") or meta.get("seoTitle") or "") or None
        meta_description = _to_safe_text(meta.get("meta_description") or meta.get("metaDescription") or "") or None
        featured_image_alt = _to_safe_text(meta.get("featured_image_alt") or meta.get("image_alt") or "") or None
        cta_url = _to_safe_text(meta.get("cta_url") or "") or None
        cta_label = _to_safe_text(meta.get("cta_label") or "") or None
        author_title = _to_safe_text(meta.get("author_title") or "") or None
        featured = bool(meta.get("featured", False))
        featured_image = _to_safe_text(meta.get("featured_image") or meta.get("image") or meta.get("hero_image") or "")
        if not featured_image:
            featured_image = None
        raw_mod = meta.get("date_modified") or meta.get("updated_at")
        date_modified = _parse_meta_datetime(raw_mod) or published_date
        body = doc.content or ""
        content = markdown.markdown(body, extensions=["extra", "nl2br"])
        if not excerpt and content:
            plain = re.sub(r"<[^>]+>", "", content)[:200]
            excerpt = plain + "..." if len(plain) >= 200 else plain
        posts.append(
            BlogPost(
                slug=slug,
                title=title,
                content=content,
                author=author,
                published_date=published_date,
                tags=tags,
                excerpt=excerpt,
                featured=featured,
                featured_image=featured_image,
                date_modified=date_modified,
                category=category,
                quick_answer=quick_answer,
                faqs=faqs,
                seo_title=seo_title,
                meta_description=meta_description,
                featured_image_alt=featured_image_alt,
                cta_url=cta_url,
                cta_label=cta_label,
                author_title=author_title,
            )
        )
    return posts


def _get_posts() -> List[BlogPost]:
    """Return all published blog posts from ``blogs/*.md`` (``published_date`` ≤ now)."""
    return _load_posts_from_markdown()


@router.get("/feed", response_class=Response)
async def blog_rss_feed():
    """RSS 2.0 feed for blog posts. Use with Zapier/Make for RSS → Twitter automation."""
    base = _get_blog_base_url()
    posts = sorted(_get_posts(), key=lambda x: x.published_date, reverse=True)
    items = []
    for p in posts:
        link = f"{base}/blogs/{p.slug}"
        desc = _escape_xml((p.excerpt or p.content[:200] or "")[:500])
        pub = _rss_date(p.published_date)
        items.append(
            f"    <item>\n"
            f"      <title>{_escape_xml(p.title)}</title>\n"
            f"      <link>{_escape_xml(link)}</link>\n"
            f"      <description>{desc}</description>\n"
            f"      <pubDate>{pub}</pubDate>\n"
            f"      <guid isPermaLink=\"true\">{_escape_xml(link)}</guid>\n"
            f"    </item>"
        )
    channel_items = "\n".join(items)
    rss = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom">\n'
        "  <channel>\n"
        "    <title>DataKru Blog</title>\n"
        f"    <link>{_escape_xml(base)}/blogs</link>\n"
        "    <description>DataKru blog – data engineering, democratization, and building in public.</description>\n"
        f"    <atom:link href=\"{_escape_xml(base)}/blogs/feed\" rel=\"self\" type=\"application/rss+xml\"/>\n"
        f"{channel_items}\n"
        "  </channel>\n"
        "</rss>"
    )
    return Response(content=rss, media_type="application/rss+xml")


@router.get("", response_class=HTMLResponse)
async def blog_list(request: Request, db: Session = Depends(get_db)):
    """Display list of all blog posts"""
    # Get user if logged in (optional for blog)
    user = None
    try:
        user = await get_user_or_none(request, db)
    except Exception:
        pass  # Blog is public, user not required
    
    # Sort posts by date (newest first)
    posts = _enrich_posts(sorted(_get_posts(), key=lambda x: x.published_date, reverse=True))
    categories = categories_with_posts(posts)
    # Only an explicitly featured post becomes the hero. Otherwise Latest posts shows all.
    hero_post = next((p for p in posts if p.featured), None)
    # Latest posts is the only list under the feature. The featured post is not repeated.
    grid_posts = [p for p in posts if hero_post is None or p.slug != hero_post.slug]

    base = _get_blog_base_url()
    og_image = _default_og_image_url()
    return templates.TemplateResponse(
        "blogs/list.html",
        {
            "request": request,
            "posts": posts,
            "hero_post": hero_post,
            "grid_posts": grid_posts,
            "user": user,
            "title": "Blog",
            "page_title": LIST_PAGE_TITLE,
            "meta_description": LIST_SEO_DESCRIPTION,
            "site_base": base,
            "canonical_url": f"{base}/blogs",
            "og_image": og_image,
            "blog_json_ld": _blog_index_json_ld(),
            "categories": categories,
            "current_tag": None,
            "current_tag_label": None,
            **_og_image_dimensions(og_image),
        },
    )


@router.get("/tag/{tag}", response_class=HTMLResponse)
async def blog_by_tag(tag: str, request: Request, db: Session = Depends(get_db)):
    """Display blog posts filtered by tag (must be before /{slug})."""
    user = None
    try:
        user = await get_user_or_none(request, db)
    except Exception:
        pass

    all_posts = _enrich_posts(sorted(_get_posts(), key=lambda x: x.published_date, reverse=True))
    posts = _enrich_posts(
        sorted(_filter_posts_by_tag(tag, all_posts), key=lambda x: x.published_date, reverse=True)
    )
    categories = categories_with_posts(all_posts)
    canonical = _category_for_slug(tag)
    tag_label = canonical or tag.replace("-", " ").title()

    base = _get_blog_base_url()
    page_title = f"{tag_label} | DataKru Blog"
    meta_description = f"Articles in {tag_label} on the DataKru blog."
    og_image = _default_og_image_url()

    return templates.TemplateResponse(
        "blogs/list.html",
        {
            "request": request,
            "posts": posts,
            "hero_post": None,
            "grid_posts": posts,
            "user": user,
            "title": f"Blog — {tag_label}",
            "page_title": page_title,
            "meta_description": meta_description,
            "site_base": base,
            "canonical_url": f"{base}/blogs/tag/{tag}",
            "og_image": og_image,
            "blog_json_ld": _blog_index_json_ld(),
            "current_tag": tag,
            "current_tag_label": tag_label,
            "categories": categories,
            **_og_image_dimensions(og_image),
        },
    )


@router.get("/{slug}", response_class=HTMLResponse)
async def blog_post(slug: str, request: Request, db: Session = Depends(get_db)):
    """Display individual blog post"""
    # Find the blog post
    post = next((p for p in _get_posts() if p.slug == slug), None)
    
    if not post:
        raise HTTPException(status_code=404, detail="Blog post not found")

    _enrich_posts([post])
    
    # Get user if logged in (optional)
    user = None
    try:
        user = await get_user_or_none(request, db)
    except Exception:
        pass
    
    # Get related posts (same tags, or recent posts if no tag matches)
    all_posts = _get_posts()
    post_tags = set(_normalize_tags(post.tags))
    related_posts = []
    for p in all_posts:
        if p.slug == slug:
            continue
        if set(_normalize_tags(p.tags)) & post_tags:
            related_posts.append(p)
    # If no related posts by tags, show recent posts
    if not related_posts:
        related_posts = [p for p in all_posts if p.slug != slug]
    related_posts = related_posts[:3]
    _enrich_posts(related_posts)

    base = _get_blog_base_url()
    canonical_url = f"{base}/blogs/{slug}"
    share_url_q = quote(canonical_url, safe="")
    share_title_q = quote(post.title, safe="")
    og_image = _absolute_image_url(getattr(post, "featured_image", None) or "")
    meta_description = post.meta_description or _meta_description(post.excerpt or "", 160)
    article_json_ld = _article_json_ld(post, canonical_url, og_image)
    breadcrumb_json_ld = _breadcrumb_json_ld(post, canonical_url)
    faq_json_ld = _faq_json_ld(post.faqs)

    image_w, image_h = _local_image_size(getattr(post, "featured_image", None) or "")
    return templates.TemplateResponse(
        "blogs/post.html",
        {
            "request": request,
            "post": post,
            "figure_width": image_w,
            "figure_height": image_h,
            "related_posts": related_posts,
            "user": user,
            "title": post.title,
            "canonical_url": canonical_url,
            "site_base": base,
            "meta_description": meta_description,
            "og_image": og_image,
            "article_json_ld": article_json_ld,
            "breadcrumb_json_ld": breadcrumb_json_ld,
            "faq_json_ld": faq_json_ld,
            "share_url_q": share_url_q,
            "share_title_q": share_title_q,
            "signup_url": SIGNUP_PATH,
            "published_iso": _iso_utc(post.published_date),
            "page_title": post.seo_title or f"{post.title} | DataKru Blog",
            **_og_image_dimensions(og_image),
        },
    )
