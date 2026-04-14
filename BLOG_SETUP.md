# DataKru Blog Setup

## Overview

The blog is set up at **`datakru.com/blogs`** (subdirectory approach) for better SEO and easier maintenance. It supports **file-based posts** (Markdown with frontmatter) and **RSS** at `/blogs/feed`.

**Production:** The listing uses **`templates/blogs/list.html`** (Tailwind, dark grey nav chrome, featured images from `featured_image` in frontmatter). If the live site still looks like an old blue card layout, deploy a **new `datakru-app` image** built from this repo. **`blogs/*.md` must be in the image** (`.dockerignore` keeps `blogs/**/*.md` included).

---

## Where blog content is stored

| What | Where |
|------|--------|
| **Live posts (Markdown)** | **`blogs/*.md`** — YAML frontmatter (`slug`, `title`, `author`, `published_date`, `tags`, `excerpt`, `featured`, optional `featured_image`, `date_modified`) + Markdown/HTML body. Only `published_date` ≤ now are shown. |
| **Visual editor** | **Decap CMS** — static admin at `/admin/` with config in `admin/config.yml` (see `docs/DECAP_CMS.md`). |
| **SEO** | **`/sitemap.xml`**, **`/robots.txt`** — `app/routers/seo.py`. Canonical URLs use **`BLOG_BASE_URL`** (default `https://datakru.com`). |
| **Blog images** | **`static/blog/`** — e.g. `static/blog/data-pipeline-flow.png`. Referenced in Markdown as `/static/blog/filename.png`. |
| **Templates** | **`templates/blogs/list.html`**, **`templates/blogs/post.html`** — Listing and single-post layout. |
| **Router & RSS** | **`app/routers/blogs.py`** — `/blogs`, `/blogs/{slug}`, `/blogs/tag/{tag}`, `/blogs/feed`. |

**Confidential / draft content:** `.marketing/blogs/` holds drafts and archived posts; it is in `.gitignore` and is not deployed.

## What's Included

### 1. Blog Router (`app/routers/blogs.py`)
- `/blogs` — listing
- `/blogs/{slug}` — post
- `/blogs/tag/{tag}` — tag filter
- `/blogs/feed` — RSS 2.0

### 2. SEO (`app/routers/seo.py`)
- `/sitemap.xml` — static URLs + all published posts (`lastmod`, `changefreq`, `priority`)
- `/robots.txt` — `Allow: /` + `Sitemap:` line

### 3. Decap admin (`admin/`)
- `/admin/` — browser CMS for blog markdown + image upload

### 4. Blog templates
- `templates/blogs/list.html` - Blog listing with featured posts
- `templates/blogs/post.html` - Individual blog post with sidebar

### 5. Navigation
- Blog link added to main navigation bar

## Features

✅ **Blog Listing Page**
- Featured post section
- Grid layout for all posts
- Tag filtering
- Responsive design

✅ **Individual Blog Posts**
- Full content display
- Related posts sidebar
- Social sharing buttons
- Tag navigation
- Breadcrumb navigation

## Current implementation

Posts load **only** from **`blogs/*.md`**. List/post templates include **meta description**, **Open Graph**, **Twitter cards**, **canonical** + **RSS alternate**, **JSON-LD** (`Blog` on listing, `Article` + `BreadcrumbList` on posts). Optional **`featured_image`** / **`date_modified`** in frontmatter feed OG image and sitemap `lastmod`.

Optional **tweet export** from frontmatter `tweets` via `export_tweets_from_blogs.py`.

Optional enhancements: database-backed posts, comments, server-side search.

## URLs

- **Blog List**: `https://datakru.com/blogs`
- **Blog Post**: `https://datakru.com/blogs/{slug}`
- **Tag Filter**: `https://datakru.com/blogs/tag/{tag}`
- **RSS Feed**: `https://datakru.com/blogs/feed` — use with Zapier/Make for RSS → Twitter
- **Sitemap**: `https://datakru.com/sitemap.xml`
- **Robots**: `https://datakru.com/robots.txt`

## Adding new posts

### Option A: Markdown files (`blogs/*.md`) — recommended

Create a file in `blogs/` with YAML frontmatter and Markdown body. Only posts with `published_date` ≤ now are shown (scheduled publish).

```yaml
---
slug: my-post-slug
title: "My Post Title"
author: DataKru Team
published_date: "2026-01-15"
tags: [Data, AI, Product]
excerpt: "Short description for listing and RSS."
featured: false
featured_image: "/static/blog/hero.png"
date_modified: "2026-01-20"
# Optional: tweet copy for Buffer/Hypefury (see Tweet export below)
tweets:
  - "Teaser: New post on X – [link in comments]"
  - "Quote: 'Data tools are gatekept by enterprise budgets.'"
---
# Body in Markdown
Your content here...
```

Required: `title`, `published_date`. Optional: `slug`, `author` (default **DataKru Team**), `tags`, `excerpt`, `featured`, `featured_image`, `date_modified`, `tweets`.

### Option B: Decap CMS (visual editor)

See **`docs/DECAP_CMS.md`** and open **`/admin/`**.

## RSS and automation

- **RSS feed**: `https://datakru.com/blogs/feed` (or set `BLOG_BASE_URL` in env for a different domain).
- **RSS → Twitter**: Use Zapier or Make: trigger “New item in RSS feed” with URL `https://datakru.com/blogs/feed`, action “Post to Twitter” (title + link). One tweet per new blog post.
- **Scheduling**: Use Buffer, Hypefury, or Typefully to schedule 1–2 tweets per day; add blog promo tweets when you publish.

## Tweet export (Buffer / Hypefury / Typefully)

If you add a `tweets` list to blog frontmatter (see Option A), run:

```bash
python export_tweets_from_blogs.py
```

This writes `tweets_for_buffer.json` (and `tweets_for_buffer.yaml` if PyYAML is installed). Copy the tweet text into your scheduler. The script prints each tweet to stdout with its source post.

## Next Steps

1. ✅ Blog structure created
2. ✅ RSS feed (`/blogs/feed`)
3. ✅ File-based posts from `blogs/*.md` with frontmatter and `published_date`
4. ✅ Tweet export script for frontmatter `tweets`
5. ⏳ Add database support for posts (optional)
6. ✅ Decap CMS + `/admin/` (self-hosted; see `docs/DECAP_CMS.md`)
7. ⏳ Search functionality

## Deployment

Deploy the blog (and app) by pushing code to the server and restarting the service. **`.marketing/` is in `.gitignore`** — it stays local and is not pushed.

---

### Option 1: Deploy to Dev first (recommended)

**1. Local — commit and push**

```bash
cd /Users/iamaditya010/Documents/Code/dataengineeringapp

git status                    # .marketing/ should not appear (ignored)
git checkout dev              # or: git checkout -b dev

git add .
git commit -m "Blog: RSS, file-based posts, first post + images"
git push origin dev
```

**2. Server — pull and restart (dev)**

```bash
ssh root@206.189.130.253

cd /opt/datakru/datakru_dev
git pull origin dev
source venv/bin/activate
pip install -r requirements.txt
rm -rf app/__pycache__ app/routers/__pycache__
sudo systemctl restart datakru-dev
sleep 5
sudo systemctl status datakru-dev
```

**3. Verify**

- Blog list: `https://dev.datakru.com/blogs` or `http://206.189.130.253:8001/blogs`
- First post: `https://dev.datakru.com/blogs/what-is-data-engineering-why-business-needs-it`
- RSS: `https://dev.datakru.com/blogs/feed`

---

### Option 2: Deploy to Production (datakru.com)

After checking dev, deploy to production:

**1. Local — push to main**

```bash
cd /Users/iamaditya010/Documents/Code/dataengineeringapp
git checkout main
git merge dev                  # or commit on main
git push origin main
```

**2. Server — pull and restart (production)**

```bash
ssh root@206.189.130.253

cd /opt/datakru/datakru        # or /opt/datakru if that is your app root
git pull origin main
source venv/bin/activate
pip install -r requirements.txt
rm -rf app/__pycache__ app/routers/__pycache__
sudo systemctl restart datakru
sleep 5
sudo systemctl status datakru
```

**3. Verify**

- `https://datakru.com/blogs`
- `https://datakru.com/blogs/what-is-data-engineering-why-business-needs-it`
- `https://datakru.com/blogs/feed`

---

### If you don’t use git on the server (copy files only)

Use your **production** app root (e.g. `/opt/datakru` or `/opt/datakru/datakru`):

```bash
cd /Users/iamaditya010/Documents/Code/dataengineeringapp
APP_ROOT=root@206.189.130.253:/opt/datakru   # change path if different

scp app/routers/blogs.py $APP_ROOT/app/routers/
scp -r templates/blogs $APP_ROOT/templates/
scp app/main.py $APP_ROOT/app/
scp -r blogs $APP_ROOT/
scp -r static/blog $APP_ROOT/static/
scp requirements.txt $APP_ROOT/

ssh root@206.189.130.253 "cd /opt/datakru && source venv/bin/activate && pip install -r requirements.txt && sudo systemctl restart datakru"
```

Then visit: `https://datakru.com/blogs`

**Optional:** On the server, set `BLOG_BASE_URL=https://datakru.com` in your app’s environment (e.g. in `.env` or systemd) so RSS feed links use the correct domain.
