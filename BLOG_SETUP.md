# DataKru Blog Setup

## Overview

The blog is set up at **`datakru.com/blogs`** (subdirectory approach) for better SEO and easier maintenance. It supports **file-based posts** (Markdown with frontmatter), **RSS feed** for automation, and **tweet export** for Buffer/Hypefury/Typefully.

## What's Included

### 1. Blog Router (`app/routers/blogs.py`)
- `/blogs` - Blog listing page
- `/blogs/{slug}` - Individual blog post
- `/blogs/tag/{tag}` - Posts filtered by tag
- `/blogs/feed` - **RSS 2.0 feed** (for Zapier/Make → Twitter, etc.)

### 2. Blog Templates
- `templates/blogs/list.html` - Blog listing with featured posts
- `templates/blogs/post.html` - Individual blog post with sidebar

### 3. Navigation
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

✅ **Sample Posts Included**
- Getting Started with DataKru
- Data Quality Best Practices
- Introduction to Data Visualization

## Current Implementation

The blog loads posts from **`blogs/*.md`** (Markdown with frontmatter) and merges with **in-memory sample posts** in `blogs.py`. Only posts with `published_date` ≤ now are shown (scheduled publish). An **RSS feed** at `/blogs/feed` is available for Zapier/Make and other automation. Optional **tweet export** from frontmatter `tweets` via `export_tweets_from_blogs.py`.

Optional enhancements:

1. **Database support** — `blog_posts` table, admin UI for create/edit
2. **Content** — Image uploads, SEO metadata
3. **Features** — Comments, search, newsletter signup

## URLs

- **Blog List**: `https://datakru.com/blogs`
- **Blog Post**: `https://datakru.com/blogs/{slug}`
- **Tag Filter**: `https://datakru.com/blogs/tag/{tag}`
- **RSS Feed**: `https://datakru.com/blogs/feed` — use with Zapier/Make for RSS → Twitter

## Adding New Blog Posts

### Option A: Markdown files (`blogs/*.md`) — recommended

Create a file in `blogs/` with YAML frontmatter and Markdown body. Only posts with `published_date` ≤ now are shown (scheduled publish).

```yaml
---
slug: my-post-slug
title: "My Post Title"
author: Aditya Padhi
published_date: "2026-01-15"
tags: [Data, AI, Product]
excerpt: "Short description for listing and RSS."
featured: false
# Optional: tweet copy for Buffer/Hypefury (see Tweet export below)
tweets:
  - "Teaser: New post on X – [link in comments]"
  - "Quote: 'Data tools are gatekept by enterprise budgets.'"
---
# Body in Markdown
Your content here...
```

Required frontmatter: `title`, `published_date`. Optional: `slug`, `author`, `tags`, `excerpt`, `featured`, `tweets`.

### Option B: In-code sample posts

Add to `SAMPLE_BLOG_POSTS` in `app/routers/blogs.py` (same `BlogPost(...)` structure as before). File-based posts and sample posts are merged; same slug in a file overrides the sample.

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
6. ⏳ Admin interface for blog management
7. ⏳ Search functionality

## Deployment

The blog is ready to use! Just deploy the updated code:

```bash
# Copy files to server
scp app/routers/blogs.py root@206.189.130.253:/opt/datakru/app/routers/
scp -r templates/blogs root@206.189.130.253:/opt/datakru/templates/
scp app/main.py root@206.189.130.253:/opt/datakru/app/
scp templates/base.html root@206.189.130.253:/opt/datakru/templates/

# Restart DataKru
ssh root@206.189.130.253
systemctl restart datakru
```

Then visit: `https://datakru.com/blogs`
