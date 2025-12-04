#!/bin/bash

# DataKru Blog Setup for DigitalOcean
# This script sets up Hugo + Netlify CMS on your existing DigitalOcean server

echo "🚀 Setting up DataKru Blog on DigitalOcean..."

# Check if running as root
if [ "$EUID" -ne 0 ]; then
    echo "❌ Please run as root: sudo $0"
    exit 1
fi

# Check if we're on the right server
if [ ! -f "/etc/nginx/sites-available/datakru" ]; then
    echo "❌ This doesn't appear to be your DataKru server. Please run on your DigitalOcean server."
    exit 1
fi

echo "📁 Creating blog directory..."
mkdir -p /var/www/blogs
cd /var/www/blogs

# Install Hugo if not present
if ! command -v hugo &> /dev/null; then
    echo "📦 Installing Hugo..."
    wget https://github.com/gohugoio/hugo/releases/download/v0.110.0/hugo_extended_0.110.0_linux-amd64.deb
    dpkg -i hugo_extended_0.110.0_linux-amd64.deb
    rm hugo_extended_0.110.0_linux-amd64.deb
fi

# Create Hugo site
echo "🎨 Creating Hugo site..."
hugo new site . --force
git init

# Add PaperMod theme
echo "🎨 Adding PaperMod theme..."
git submodule add https://github.com/adityatelange/hugo-PaperMod.git themes/PaperMod

# Create configuration
echo "⚙️  Creating configuration..."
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
EOF

# Create first post
echo "📝 Creating welcome post..."
hugo new posts/welcome-to-datakru-blog.md

# Create about page
echo "📄 Creating about page..."
hugo new about.md

# Create admin interface for Netlify CMS
echo "🔧 Setting up CMS interface..."
mkdir -p public/admin

cat > public/admin/index.html << 'EOF'
<!DOCTYPE html>
<html>
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>DataKru Blog CMS</title>
  <script src="https://unpkg.com/netlify-cms@^2.0.0/dist/netlify-cms.js"></script>
  <style>
    body { font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif; }
    .header { background: #2563eb; color: white; padding: 1rem; margin-bottom: 2rem; }
    .header h1 { margin: 0; }
  </style>
</head>
<body>
  <div class="header">
    <h1>DataKru Blog CMS</h1>
    <p>Manage your blog content easily</p>
  </div>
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

# Create static directories
echo "📁 Creating static directories..."
mkdir -p static/images
mkdir -p static/css

# Create custom CSS
echo "🎨 Creating custom CSS..."
cat > static/css/custom.css << 'EOF'
/* DataKru Blog Custom Styles */

:root {
    --primary-blue: #2563eb;
    --secondary-blue: #1e40af;
    --accent-blue: #3b82f6;
}

/* Header customization */
.header {
    background: linear-gradient(135deg, var(--primary-blue) 0%, var(--accent-blue) 100%);
}

/* Logo styling */
.logo {
    max-height: 50px;
    width: auto;
}

/* Button styling */
.btn-primary {
    background: var(--primary-blue);
    border-color: var(--primary-blue);
}

.btn-primary:hover {
    background: var(--secondary-blue);
    border-color: var(--secondary-blue);
}

/* Custom DataKru branding */
.datakru-brand {
    color: var(--primary-blue);
    font-weight: 700;
}
EOF

# Build the site
echo "🔨 Building site..."
hugo --minify

# Set permissions
echo "🔐 Setting permissions..."
chown -R www-data:www-data /var/www/blogs

# Create deployment script
echo "📜 Creating deployment script..."
cat > /var/www/blogs/deploy.sh << 'EOF'
#!/bin/bash
cd /var/www/blogs
git pull origin main
hugo --minify
chown -R www-data:www-data public/
echo "Blog deployed successfully!"
EOF

chmod +x /var/www/blogs/deploy.sh

# Update Nginx configuration
echo "🌐 Updating Nginx configuration..."
if ! grep -q "blogs.datakru.com" /etc/nginx/sites-available/datakru; then
    cat >> /etc/nginx/sites-available/datakru << 'EOF'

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
}
EOF
fi

# Test Nginx configuration
echo "🧪 Testing Nginx configuration..."
nginx -t

if [ $? -eq 0 ]; then
    echo "✅ Nginx configuration is valid"
    systemctl reload nginx
else
    echo "❌ Nginx configuration error. Please check manually."
fi

# Get SSL certificate for subdomain
echo "🔒 Setting up SSL certificate..."
certbot --nginx -d blogs.datakru.com --non-interactive --agree-tos --email admin@datakru.com

echo "✅ Blog setup complete!"
echo ""
echo "🌐 Your blog is now available at: https://blogs.datakru.com"
echo "🔧 CMS interface: https://blogs.datakru.com/admin"
echo ""
echo "📝 To create new posts:"
echo "   cd /var/www/blogs"
echo "   hugo new posts/your-post-title.md"
echo "   hugo --minify"
echo ""
echo "📚 Next steps:"
echo "   1. Visit https://blogs.datakru.com to see your blog"
echo "   2. Go to https://blogs.datakru.com/admin to manage content"
echo "   3. Create your first post!"
echo ""
echo "🎉 Happy blogging!"
