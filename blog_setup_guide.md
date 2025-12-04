# DataKru Blog Setup Guide - Hostinger Deployment

## 🎯 Overview
This guide will help you set up `blogs.datakru.com` on Hostinger using a static blog generator (Hugo) for optimal performance and cost-effectiveness.

## 📋 Prerequisites
- Hostinger account with domain access
- Local development environment
- Git installed
- Basic command line knowledge

## 🚀 Step 1: Choose Blog Platform

### Option A: Hugo (Recommended)
- **Pros**: Fast, SEO-friendly, easy to customize
- **Cons**: Learning curve for advanced features
- **Best for**: Technical blogs, documentation

### Option B: WordPress
- **Pros**: User-friendly, lots of plugins
- **Cons**: Requires database, more resources
- **Best for**: Content-heavy blogs

### Option C: Ghost
- **Pros**: Modern, built for blogging
- **Cons**: Requires Node.js hosting
- **Best for**: Professional blogging

## 🛠️ Step 2: Hugo Setup (Recommended)

### Install Hugo
```bash
# macOS
brew install hugo

# Windows (using Chocolatey)
choco install hugo

# Linux
sudo apt-get install hugo
```

### Create New Blog
```bash
# Create new Hugo site
hugo new site datakru-blog
cd datakru-blog

# Add a theme (example: PaperMod)
git init
git submodule add https://github.com/adityatelange/hugo-PaperMod.git themes/PaperMod
echo 'theme = "PaperMod"' >> config.toml

# Create first post
hugo new posts/welcome-to-datakru-blog.md
```

### Basic Configuration (config.toml)
```toml
baseURL = "https://blogs.datakru.com"
languageCode = "en-us"
title = "DataKru Blog"
theme = "PaperMod"

[params]
  description = "DataKru Engineering Blog - Insights on Data Engineering, AI, and Automation"
  author = "DataKru Team"
  
[menu]
  [[menu.main]]
    identifier = "home"
    name = "Home"
    url = "/"
    weight = 10
  
  [[menu.main]]
    identifier = "about"
    name = "About"
    url = "/about"
    weight = 20
```

## 🌐 Step 3: Hostinger Setup

### 3.1 Create Subdomain
1. Login to Hostinger control panel
2. Go to **Domains** → **Subdomains**
3. Create subdomain: `blogs` for `datakru.com`
4. Point to a folder: `/public_html/blogs/`

### 3.2 Upload Blog Files
```bash
# Build the blog
hugo --minify

# Upload to Hostinger
# Method 1: File Manager
# - Zip the 'public' folder
# - Upload via Hostinger File Manager
# - Extract to /public_html/blogs/

# Method 2: FTP/SFTP
# - Use FileZilla or similar
# - Upload 'public' folder contents to /public_html/blogs/
```

### 3.3 SSL Certificate
1. Go to **SSL** in Hostinger panel
2. Enable **Let's Encrypt** for `blogs.datakru.com`
3. Force HTTPS redirect

## 🔧 Step 4: Custom Domain Configuration

### DNS Settings
```
Type: CNAME
Name: blogs
Value: datakru.com
TTL: 3600
```

### Hostinger Configuration
1. Go to **Domains** → **DNS Zone Editor**
2. Add CNAME record:
   - **Name**: `blogs`
   - **Value**: `datakru.com`
   - **TTL**: `3600`

## 📝 Step 5: Content Management

### Writing Posts
```bash
# Create new post
hugo new posts/your-post-title.md

# Edit the post
# File location: content/posts/your-post-title.md
```

### Post Front Matter
```yaml
---
title: "Your Post Title"
date: 2024-01-15T10:00:00Z
draft: false
tags: ["data-engineering", "ai", "automation"]
categories: ["Technical"]
author: "DataKru Team"
description: "Brief description of your post"
---
```

## 🎨 Step 6: Customization

### Branding
1. **Logo**: Add to `static/images/logo.png`
2. **Favicon**: Add to `static/favicon.ico`
3. **Colors**: Modify theme CSS

### Integration with Main Site
```html
<!-- Add to theme footer -->
<div class="footer-links">
  <a href="https://datakru.com">← Back to DataKru</a>
  <a href="https://datakru.com/tools">DataKru Tools</a>
</div>
```

## 🚀 Step 7: Deployment Automation

### GitHub Actions (Optional)
```yaml
# .github/workflows/deploy.yml
name: Deploy Blog
on:
  push:
    branches: [ main ]
jobs:
  deploy:
    runs-on: ubuntu-latest
    steps:
    - uses: actions/checkout@v2
    - uses: peaceiris/actions-hugo@v2
      with:
        hugo-version: '0.110.0'
    - name: Deploy to Hostinger
      run: |
        # Add your deployment script here
```

## 📊 Step 8: SEO & Analytics

### SEO Configuration
```toml
[params]
  description = "DataKru Engineering Blog"
  keywords = ["data engineering", "ai", "automation", "datakru"]
  
[params.analytics]
  google = "YOUR_GOOGLE_ANALYTICS_ID"
```

### Google Search Console
1. Verify domain ownership
2. Submit sitemap: `https://blogs.datakru.com/sitemap.xml`
3. Monitor search performance

## 🔧 Step 9: Maintenance

### Regular Updates
```bash
# Update Hugo
brew upgrade hugo

# Update theme
git submodule update --remote themes/PaperMod

# Rebuild and deploy
hugo --minify
# Upload to Hostinger
```

### Backup Strategy
1. **Content**: Git repository
2. **Files**: Hostinger backup
3. **Database**: Not needed for static sites

## 💰 Cost Breakdown

| Service | Cost | Notes |
|---------|------|-------|
| **Hostinger Hosting** | $2-5/month | Shared hosting |
| **Domain** | $0 | Already owned |
| **SSL Certificate** | $0 | Let's Encrypt free |
| **Total** | **$2-5/month** | Very affordable |

## 🎯 Alternative: WordPress on Hostinger

If you prefer WordPress:

### Setup Steps
1. **Install WordPress** via Hostinger control panel
2. **Choose subdomain**: `blogs.datakru.com`
3. **Install theme**: Choose DataKru-compatible theme
4. **Configure**: Set up pages, menus, plugins
5. **SSL**: Enable Let's Encrypt

### Recommended Plugins
- **Yoast SEO**: Search optimization
- **Akismet**: Spam protection
- **WP Super Cache**: Performance
- **Custom CSS**: Branding

## 🚀 Quick Start Commands

```bash
# 1. Install Hugo
brew install hugo

# 2. Create blog
hugo new site datakru-blog
cd datakru-blog

# 3. Add theme
git init
git submodule add https://github.com/adityatelange/hugo-PaperMod.git themes/PaperMod

# 4. Configure
echo 'theme = "PaperMod"' >> config.toml
echo 'baseURL = "https://blogs.datakru.com"' >> config.toml

# 5. Create first post
hugo new posts/welcome.md

# 6. Build
hugo --minify

# 7. Upload 'public' folder to Hostinger
```

## 📞 Support

If you need help with any step:
1. Check Hostinger documentation
2. Hugo documentation: https://gohugo.io/
3. Contact Hostinger support

## 🎉 Next Steps

1. **Choose your platform** (Hugo recommended)
2. **Set up subdomain** on Hostinger
3. **Create first post** about DataKru
4. **Customize branding** to match main site
5. **Set up analytics** and SEO
6. **Start writing** valuable content!

---

**Ready to launch your DataKru blog? Let me know which option you'd like to pursue!** 🚀
