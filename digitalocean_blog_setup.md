# DataKru Blog Setup - DigitalOcean + Hugo + Netlify CMS

## 🎯 Overview
This setup gives you the best of both worlds:
- **Hugo**: Lightning-fast static site
- **Netlify CMS**: User-friendly CMS interface
- **DigitalOcean**: Unified infrastructure with main site
- **Free**: No additional hosting costs

## 🚀 Step 1: Create Blog Subdomain on DigitalOcean

### 1.1 Add Subdomain to Nginx
```bash
# SSH to your DigitalOcean server
ssh root@206.189.130.253

# Edit Nginx config
nano /etc/nginx/sites-available/datakru
```

Add this to your Nginx config:
```nginx
# Blog subdomain
server {
    listen 80;
    server_name blogs.datakru.com;
    root /var/www/blogs/public;
    index index.html;

    location / {
        try_files $uri $uri/ =404;
    }

    # Admin interface for Netlify CMS
    location /admin {
        try_files $uri $uri/ /admin/index.html;
    }

    # API for Netlify CMS
    location /api {
        proxy_pass http://localhost:8080;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
    }
}
```

### 1.2 Enable SSL for Subdomain
```bash
# Get SSL certificate for subdomain
certbot --nginx -d datakru.com -d www.datakru.com -d blogs.datakru.com

# Restart Nginx
systemctl restart nginx
```

## 🛠️ Step 2: Setup Hugo Blog

### 2.1 Create Blog Directory
```bash
# On DigitalOcean server
mkdir -p /var/www/blogs
cd /var/www/blogs

# Clone or create Hugo site
git clone https://github.com/your-username/datakru-blog.git .
# OR create new Hugo site
hugo new site .
```

### 2.2 Install Hugo on Server
```bash
# Download Hugo
wget https://github.com/gohugoio/hugo/releases/download/v0.110.0/hugo_extended_0.110.0_linux-amd64.deb

# Install
dpkg -i hugo_extended_0.110.0_linux-amd64.deb

# Verify
hugo version
```

## 🎨 Step 3: Setup Netlify CMS

### 3.1 Create Admin Interface
```bash
# Create admin directory
mkdir -p /var/www/blogs/public/admin

# Create admin config
cat > /var/www/blogs/public/admin/index.html << 'EOF'
<!DOCTYPE html>
<html>
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>DataKru Blog CMS</title>
  <script src="https://unpkg.com/netlify-cms@^2.0.0/dist/netlify-cms.js"></script>
</head>
<body>
  <script>
    CMS.init({
      config: {
        backend: {
          name: 'git-gateway',
          branch: 'main'
        },
        media_folder: 'static/images',
        public_folder: '/images',
        collections: [
          {
            name: 'posts',
            label: 'Blog Posts',
            folder: 'content/posts',
            create: true,
            slug: '{{year}}-{{month}}-{{day}}-{{slug}}',
            fields: [
              {label: 'Title', name: 'title', widget: 'string'},
              {label: 'Date', name: 'date', widget: 'datetime'},
              {label: 'Draft', name: 'draft', widget: 'boolean', default: true},
              {label: 'Tags', name: 'tags', widget: 'list'},
              {label: 'Categories', name: 'categories', widget: 'list'},
              {label: 'Author', name: 'author', widget: 'string'},
              {label: 'Description', name: 'description', widget: 'text'},
              {label: 'Featured Image', name: 'featured_image', widget: 'image'},
              {label: 'Body', name: 'body', widget: 'markdown'}
            ]
          }
        ]
      }
    });
  </script>
</body>
</html>
EOF
```

### 3.2 Setup Git Gateway
```bash
# Install Node.js
curl -fsSL https://deb.nodesource.com/setup_18.x | sudo -E bash -
apt-get install -y nodejs

# Install Netlify Git Gateway
npm install -g netlify-git-gateway

# Create systemd service
cat > /etc/systemd/system/git-gateway.service << 'EOF'
[Unit]
Description=Netlify Git Gateway
After=network.target

[Service]
Type=simple
User=www-data
WorkingDirectory=/var/www/blogs
ExecStart=/usr/bin/node /usr/local/bin/netlify-git-gateway
Restart=always

[Install]
WantedBy=multi-user.target
EOF

# Start service
systemctl enable git-gateway
systemctl start git-gateway
```

## 🔧 Step 4: Hugo Configuration

### 4.1 Basic Config (config.toml)
```toml
baseURL = "https://blogs.datakru.com"
languageCode = "en-us"
title = "DataKru Blog"
theme = "PaperMod"

[params]
  description = "DataKru Engineering Blog - Insights on Data Engineering, AI, and Automation"
  author = "DataKru Team"
  keywords = ["data engineering", "ai", "automation", "datakru"]
  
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
    
  [[menu.main]]
    identifier = "datakru"
    name = "DataKru Platform"
    url = "https://datakru.com"
    weight = 30

[params.analytics]
  google = "YOUR_GOOGLE_ANALYTICS_ID"

[params.socialIcons]
  github = "https://github.com/datakru"
  twitter = "https://twitter.com/datakru"
  linkedin = "https://linkedin.com/company/datakru"
```

## 🚀 Step 5: Deployment Automation

### 5.1 Create Deployment Script
```bash
cat > /var/www/blogs/deploy.sh << 'EOF'
#!/bin/bash
cd /var/www/blogs
git pull origin main
hugo --minify
chown -R www-data:www-data public/
echo "Blog deployed successfully!"
EOF

chmod +x /var/www/blogs/deploy.sh
```

### 5.2 Setup Webhook for Auto-deployment
```bash
# Install webhook
apt-get install webhook

# Create webhook config
cat > /etc/webhook.conf << 'EOF'
[
  {
    "id": "datakru-blog",
    "execute-command": "/var/www/blogs/deploy.sh",
    "command-working-directory": "/var/www/blogs",
    "response-message": "Blog deployment triggered"
  }
]
EOF

# Start webhook service
systemctl enable webhook
systemctl start webhook
```

## 📝 Step 6: Content Management Workflow

### 6.1 Writing Posts
1. **Via CMS**: Go to `https://blogs.datakru.com/admin`
2. **Via Git**: Edit files in `content/posts/`
3. **Auto-deploy**: Changes trigger automatic deployment

### 6.2 Post Structure
```yaml
---
title: "Your Post Title"
date: 2024-01-15T10:00:00Z
draft: false
tags: ["data-engineering", "ai"]
categories: ["Technical"]
author: "DataKru Team"
description: "Post description"
featured_image: "/images/featured.jpg"
---

Your content here...
```

## 🎯 Benefits of This Setup

### ✅ **Performance**
- Static site = lightning fast
- No database queries
- CDN-ready

### ✅ **CMS Interface**
- User-friendly admin panel
- Rich text editor
- Image management
- Draft system

### ✅ **Cost**
- **Free hosting** (uses existing DigitalOcean)
- **No database** costs
- **No additional** services needed

### ✅ **Maintenance**
- **Minimal** server maintenance
- **Automatic** deployments
- **Secure** (no PHP vulnerabilities)

### ✅ **Integration**
- **Same server** as main site
- **Shared SSL** certificates
- **Unified** management

## 🚀 Quick Start Commands

```bash
# 1. Setup on DigitalOcean
ssh root@206.189.130.253
mkdir -p /var/www/blogs
cd /var/www/blogs

# 2. Create Hugo site
hugo new site .
git init
git remote add origin https://github.com/your-username/datakru-blog.git

# 3. Add theme
git submodule add https://github.com/adityatelange/hugo-PaperMod.git themes/PaperMod

# 4. Configure and build
echo 'theme = "PaperMod"' >> config.toml
hugo --minify

# 5. Setup permissions
chown -R www-data:www-data /var/www/blogs
```

## 💰 Cost Comparison

| Option | Monthly Cost | Setup Complexity | Maintenance |
|--------|-------------|------------------|-------------|
| **Hugo + DigitalOcean** | $0 | Medium | Low |
| **WordPress + Hostinger** | $5-10 | Low | High |
| **WordPress + DigitalOcean** | $5-10 | High | High |

## 🎉 Result

You'll have:
- ✅ **Fast blog** at `blogs.datakru.com`
- ✅ **CMS interface** for easy content management
- ✅ **No additional costs**
- ✅ **Unified infrastructure**
- ✅ **Professional workflow**

**This is the best solution for your needs!** 🚀
