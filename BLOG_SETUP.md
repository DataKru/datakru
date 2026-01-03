# DataKru Blog Setup

## Overview

The blog is set up at **`datakru.com/blogs`** (subdirectory approach) for better SEO and easier maintenance.

## What's Included

### 1. Blog Router (`app/routers/blogs.py`)
- `/blogs` - Blog listing page
- `/blogs/{slug}` - Individual blog post
- `/blogs/tag/{tag}` - Posts filtered by tag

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

The blog currently uses **in-memory sample data** (defined in `blogs.py`). For production, you'll want to:

1. **Add Database Support**
   - Create a `blog_posts` table
   - Store posts in MySQL/PostgreSQL
   - Add admin interface for creating/editing posts

2. **Add Content Management**
   - Markdown support for blog content
   - Image uploads
   - Draft/publish workflow
   - SEO metadata

3. **Enhance Features**
   - Comments system
   - Search functionality
   - RSS feed
   - Newsletter integration

## URLs

- **Blog List**: `https://datakru.com/blogs`
- **Blog Post**: `https://datakru.com/blogs/{slug}`
- **Tag Filter**: `https://datakru.com/blogs/tag/{tag}`

## Adding New Blog Posts

Currently, add posts to the `SAMPLE_BLOG_POSTS` list in `app/routers/blogs.py`:

```python
BlogPost(
    slug="your-post-slug",
    title="Your Post Title",
    content="<h2>Your HTML content</h2><p>...</p>",
    author="Author Name",
    published_date=datetime(2025, 1, 15),
    tags=["Tag1", "Tag2"],
    excerpt="Short description",
    featured=False
)
```

## Next Steps

1. ✅ Blog structure created
2. ⏳ Add database support for posts
3. ⏳ Create admin interface for blog management
4. ⏳ Add markdown support
5. ⏳ Add image uploads
6. ⏳ Add search functionality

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
