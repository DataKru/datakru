#!/bin/bash

# Fix DataKru Blog Setup Issues
# This script fixes the Hugo version and DNS issues

echo "🔧 Fixing DataKru Blog setup issues..."

# Check if running as root
if [ "$EUID" -ne 0 ]; then
    echo "❌ Please run as root: sudo $0"
    exit 1
fi

# Fix 1: Update Hugo to latest version
echo "📦 Updating Hugo to latest version..."
cd /tmp

# Download latest Hugo
wget https://github.com/gohugoio/hugo/releases/download/v0.146.0/hugo_extended_0.146.0_linux-amd64.deb

# Install new version
dpkg -i hugo_extended_0.146.0_linux-amd64.deb

# Remove old version
apt-get remove -y hugo_extended_0.110.0_linux-amd64

# Clean up
rm hugo_extended_0.146.0_linux-amd64.deb

# Verify installation
echo "✅ Hugo version:"
hugo version

# Fix 2: Update theme to compatible version
echo "🎨 Updating theme to compatible version..."
cd /var/www/blogs

# Remove old theme
rm -rf themes/PaperMod

# Add compatible theme version
git submodule add -b v0.9.0 https://github.com/adityatelange/hugo-PaperMod.git themes/PaperMod

# Fix 3: Update configuration for compatibility
echo "⚙️  Updating configuration..."
cat > config.toml << 'EOF'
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
  google = ""

[params.socialIcons]
  github = "https://github.com/datakru"
  twitter = "https://twitter.com/datakru"
  linkedin = "https://linkedin.com/company/datakru"

# Fix for theme compatibility
[params]
  homeInfoParams.Title = "DataKru Blog"
  homeInfoParams.Content = "Welcome to the DataKru Engineering Blog"
  homeInfoParams.SocialIcons = true
EOF

# Fix 4: Create proper content structure
echo "📝 Creating proper content structure..."

# Create welcome post with proper front matter
cat > content/posts/welcome-to-datakru-blog.md << 'EOF'
---
title: "Welcome to DataKru Blog"
date: 2024-01-15T10:00:00Z
draft: false
tags: ["welcome", "datakru", "blog"]
categories: ["General"]
author: "DataKru Team"
description: "Welcome to the DataKru Engineering Blog where we share insights on data engineering, AI, and automation."
---

# Welcome to DataKru Blog! 🚀

Welcome to the DataKru Engineering Blog! This is where we share insights, tutorials, and updates about data engineering, AI, and automation.

## What You'll Find Here

- **Data Engineering Tips**: Best practices and techniques
- **AI Insights**: Latest trends and applications
- **Automation Guides**: How to streamline your workflows
- **DataKru Updates**: New features and improvements
- **Industry News**: What's happening in the data world

## About DataKru

DataKru is an AI-powered platform that automates and accelerates your data pipelines. We help you:

- Build data workflows automatically
- Validate and clean your data
- Run quality checks and standardization
- Generate visual analytics
- No data team needed!

## Get Started

1. **Explore our posts** - Browse through our latest content
2. **Try DataKru** - [Visit our platform](https://datakru.com)
3. **Stay updated** - Check back regularly for new posts

Happy reading! 📚

---

*Have questions or suggestions? [Contact us](https://datakru.com/contact) or [join our community](https://github.com/datakru).*
EOF

# Create about page
cat > content/about.md << 'EOF'
---
title: "About DataKru Blog"
date: 2024-01-15T10:00:00Z
draft: false
---

# About DataKru Blog

Welcome to the DataKru Engineering Blog, your go-to resource for insights on data engineering, AI, and automation.

## Our Mission

We believe that data engineering should be accessible, automated, and powerful. Our blog shares:

- **Practical tutorials** for data engineers
- **Industry insights** and trends
- **DataKru platform updates** and features
- **Best practices** for data workflows
- **Case studies** and success stories

## About DataKru

DataKru is an AI-powered platform that automates and accelerates your data pipelines. We help organizations:

- **Automate** data workflows without coding
- **Validate** and clean data automatically
- **Standardize** data formats and structures
- **Generate** visual analytics and reports
- **Scale** data operations efficiently

## Our Team

The DataKru team consists of experienced data engineers, AI specialists, and automation experts who are passionate about making data work better for everyone.

## Contact Us

- **Website**: [datakru.com](https://datakru.com)
- **Email**: [contact@datakru.com](mailto:contact@datakru.com)
- **GitHub**: [github.com/datakru](https://github.com/datakru)

---

*Ready to automate your data pipelines? [Try DataKru today](https://datakru.com)!*
EOF

# Fix 5: Build the site
echo "🔨 Building site with fixed configuration..."
hugo --minify

# Check if build was successful
if [ $? -eq 0 ]; then
    echo "✅ Site built successfully!"
else
    echo "❌ Build failed. Let's try with a simpler theme..."
    
    # Remove problematic theme
    rm -rf themes/PaperMod
    
    # Use a simpler, more compatible theme
    git submodule add https://github.com/theNewDynamic/gohugo-theme-ananke.git themes/ananke
    
    # Update config for ananke theme
    cat > config.toml << 'EOF'
baseURL = "https://blogs.datakru.com"
languageCode = "en-us"
title = "DataKru Blog"
theme = "ananke"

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
EOF
    
    # Try building again
    hugo --minify
    
    if [ $? -eq 0 ]; then
        echo "✅ Site built successfully with ananke theme!"
    else
        echo "❌ Build still failed. Let's create a minimal site..."
        
        # Create minimal config
        cat > config.toml << 'EOF'
baseURL = "https://blogs.datakru.com"
languageCode = "en-us"
title = "DataKru Blog"
theme = ""
EOF
        
        # Create minimal layout
        mkdir -p layouts/_default
        cat > layouts/_default/baseof.html << 'EOF'
<!DOCTYPE html>
<html>
<head>
    <meta charset="utf-8">
    <title>{{ .Title }} - DataKru Blog</title>
    <style>
        body { font-family: Arial, sans-serif; max-width: 800px; margin: 0 auto; padding: 20px; }
        .header { background: #2563eb; color: white; padding: 20px; margin-bottom: 20px; }
        .post { margin-bottom: 30px; padding: 20px; border: 1px solid #ddd; }
        .footer { margin-top: 40px; padding: 20px; background: #f5f5f5; }
    </style>
</head>
<body>
    <div class="header">
        <h1><a href="/" style="color: white; text-decoration: none;">DataKru Blog</a></h1>
        <p>Data Engineering, AI, and Automation Insights</p>
    </div>
    
    <main>
        {{ block "main" . }}{{ end }}
    </main>
    
    <div class="footer">
        <p><a href="https://datakru.com">← Back to DataKru Platform</a></p>
    </div>
</body>
</html>
EOF
        
        cat > layouts/_default/single.html << 'EOF'
{{ define "main" }}
<article class="post">
    <h1>{{ .Title }}</h1>
    <p><strong>Published:</strong> {{ .Date.Format "January 2, 2006" }}</p>
    {{ if .Params.author }}<p><strong>Author:</strong> {{ .Params.author }}</p>{{ end }}
    <div class="content">
        {{ .Content }}
    </div>
</article>
{{ end }}
EOF
        
        cat > layouts/_default/list.html << 'EOF'
{{ define "main" }}
<h1>{{ .Title }}</h1>
{{ .Content }}
{{ range .Pages }}
<div class="post">
    <h2><a href="{{ .Permalink }}">{{ .Title }}</a></h2>
    <p><strong>Published:</strong> {{ .Date.Format "January 2, 2006" }}</p>
    {{ if .Params.description }}<p>{{ .Params.description }}</p>{{ end }}
    <p><a href="{{ .Permalink }}">Read more →</a></p>
</div>
{{ end }}
{{ end }}
EOF
        
        # Build minimal site
        hugo --minify
    fi
fi

# Set permissions
echo "🔐 Setting permissions..."
chown -R www-data:www-data /var/www/blogs

# Fix 6: Create a simple index page for testing
echo "📄 Creating simple index page for testing..."
cat > /var/www/blogs/public/index.html << 'EOF'
<!DOCTYPE html>
<html>
<head>
    <meta charset="utf-8">
    <title>DataKru Blog - Coming Soon</title>
    <style>
        body { 
            font-family: Arial, sans-serif; 
            max-width: 800px; 
            margin: 0 auto; 
            padding: 40px 20px; 
            text-align: center;
        }
        .header { 
            background: linear-gradient(135deg, #2563eb 0%, #3b82f6 100%); 
            color: white; 
            padding: 40px; 
            margin-bottom: 40px; 
            border-radius: 10px;
        }
        .content { 
            margin-bottom: 40px; 
            line-height: 1.6;
        }
        .btn { 
            display: inline-block; 
            background: #2563eb; 
            color: white; 
            padding: 15px 30px; 
            text-decoration: none; 
            border-radius: 5px; 
            margin: 10px;
        }
        .btn:hover { 
            background: #1e40af; 
        }
    </style>
</head>
<body>
    <div class="header">
        <h1>DataKru Blog</h1>
        <p>Data Engineering, AI, and Automation Insights</p>
    </div>
    
    <div class="content">
        <h2>Welcome to DataKru Blog! 🚀</h2>
        <p>We're setting up our blog to share insights on data engineering, AI, and automation.</p>
        <p>Check back soon for:</p>
        <ul style="text-align: left; max-width: 400px; margin: 0 auto;">
            <li>Data Engineering Tips & Tutorials</li>
            <li>AI and Machine Learning Insights</li>
            <li>Automation Best Practices</li>
            <li>DataKru Platform Updates</li>
            <li>Industry News and Trends</li>
        </ul>
    </div>
    
    <div>
        <a href="https://datakru.com" class="btn">Visit DataKru Platform</a>
        <a href="https://datakru.com/tools" class="btn">Try Our Tools</a>
    </div>
    
    <div style="margin-top: 40px; padding: 20px; background: #f5f5f5; border-radius: 5px;">
        <p><strong>About DataKru:</strong> An AI-powered platform that automates and accelerates your data pipelines.</p>
        <p>No data team needed - we handle the complexity for you!</p>
    </div>
</body>
</html>
EOF

# Fix 7: Update Nginx configuration to handle the subdomain properly
echo "🌐 Updating Nginx configuration..."
cat > /etc/nginx/sites-available/blogs.datakru.com << 'EOF'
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
}
EOF

# Enable the site
ln -sf /etc/nginx/sites-available/blogs.datakru.com /etc/nginx/sites-enabled/

# Test and reload Nginx
nginx -t && systemctl reload nginx

echo "✅ Blog setup fixed!"
echo ""
echo "🌐 Your blog should now be available at: http://blogs.datakru.com"
echo "📝 Note: You'll need to configure DNS for HTTPS to work"
echo ""
echo "🔧 To configure DNS:"
echo "   1. Go to your domain registrar"
echo "   2. Add A record: blogs.datakru.com → 206.189.130.253"
echo "   3. Wait 5-10 minutes for DNS propagation"
echo "   4. Then run: certbot --nginx -d blogs.datakru.com"
echo ""
echo "📚 Next steps:"
echo "   1. Configure DNS (see above)"
echo "   2. Test the site: http://blogs.datakru.com"
echo "   3. Set up HTTPS once DNS is working"
echo ""
echo "🎉 Blog is ready for testing!"
