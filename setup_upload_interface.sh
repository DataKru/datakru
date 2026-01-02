#!/bin/bash

# Setup DataKru Blog Upload Interface
echo "🚀 Setting up blog upload interface..."

# Check if running as root
if [ "$EUID" -ne 0 ]; then
    echo "❌ Please run as root: sudo $0"
    exit 1
fi

# Install Python and Flask
echo "📦 Installing Python and Flask..."
apt-get update
apt-get install -y python3 python3-pip
pip3 install flask

# Create upload interface
echo "🔧 Creating upload interface..."
cat > /var/www/blogs/upload_interface.py << 'EOF'
#!/usr/bin/env python3

from flask import Flask, request, render_template_string, redirect, url_for, flash
import os
import datetime
import re

app = Flask(__name__)
app.secret_key = 'datakru-blog-secret-key-2024'

BLOG_DIR = "/var/www/blogs"
POSTS_DIR = os.path.join(BLOG_DIR, "content", "posts")
os.makedirs(POSTS_DIR, exist_ok=True)

UPLOAD_TEMPLATE = """
<!DOCTYPE html>
<html>
<head>
    <title>DataKru Blog Upload</title>
    <style>
        body { font-family: Arial, sans-serif; max-width: 800px; margin: 0 auto; padding: 20px; }
        .header { background: #2563eb; color: white; padding: 20px; margin-bottom: 20px; border-radius: 5px; }
        .form-group { margin-bottom: 15px; }
        label { display: block; margin-bottom: 5px; font-weight: bold; }
        input, textarea, select { width: 100%; padding: 8px; border: 1px solid #ddd; border-radius: 4px; }
        textarea { height: 200px; }
        button { background: #2563eb; color: white; padding: 10px 20px; border: none; border-radius: 4px; cursor: pointer; }
        button:hover { background: #1e40af; }
        .success { background: #d4edda; color: #155724; padding: 10px; border-radius: 4px; margin: 10px 0; }
        .posts { margin-top: 30px; }
        .post { background: #f8f9fa; padding: 15px; margin: 10px 0; border-radius: 4px; border-left: 4px solid #2563eb; }
    </style>
</head>
<body>
    <div class="header">
        <h1>DataKru Blog Upload</h1>
        <p>Upload and manage your blog posts</p>
    </div>

    {% with messages = get_flashed_messages() %}
        {% if messages %}
            {% for message in messages %}
                <div class="success">{{ message }}</div>
            {% endfor %}
        {% endif %}
    {% endwith %}

    <form method="POST" action="/upload">
        <div class="form-group">
            <label for="title">Post Title:</label>
            <input type="text" id="title" name="title" required>
        </div>

        <div class="form-group">
            <label for="author">Author:</label>
            <input type="text" id="author" name="author" value="DataKru Team">
        </div>

        <div class="form-group">
            <label for="description">Description:</label>
            <input type="text" id="description" name="description" placeholder="Brief description of your post">
        </div>

        <div class="form-group">
            <label for="tags">Tags (comma-separated):</label>
            <input type="text" id="tags" name="tags" value="datakru, data-engineering">
        </div>

        <div class="form-group">
            <label for="category">Category:</label>
            <select id="category" name="category">
                <option value="Technical">Technical</option>
                <option value="Tutorial">Tutorial</option>
                <option value="News">News</option>
                <option value="General">General</option>
            </select>
        </div>

        <div class="form-group">
            <label for="draft">Status:</label>
            <select id="draft" name="draft">
                <option value="false">Published</option>
                <option value="true">Draft</option>
            </select>
        </div>

        <div class="form-group">
            <label for="content">Content (Markdown):</label>
            <textarea id="content" name="content" placeholder="Write your blog post content in Markdown..." required></textarea>
        </div>

        <button type="submit">Create Post</button>
    </form>

    <div class="posts">
        <h2>Existing Posts</h2>
        {% for post in posts %}
        <div class="post">
            <h3>{{ post.title }}</h3>
            <p><strong>Date:</strong> {{ post.date }} | <strong>Author:</strong> {{ post.author }} | <strong>Status:</strong> {{ post.status }}</p>
            <p><strong>Description:</strong> {{ post.description }}</p>
        </div>
        {% endfor %}
    </div>
</body>
</html>
"""

def get_slug(title):
    slug = title.lower()
    slug = re.sub(r'[^a-z0-9\s-]', '', slug)
    slug = re.sub(r'\s+', '-', slug)
    slug = re.sub(r'-+', '-', slug)
    return slug.strip('-')

def get_posts():
    posts = []
    if os.path.exists(POSTS_DIR):
        for filename in os.listdir(POSTS_DIR):
            if filename.endswith('.md'):
                filepath = os.path.join(POSTS_DIR, filename)
                with open(filepath, 'r', encoding='utf-8') as f:
                    content = f.read()
                    if content.startswith('---'):
                        parts = content.split('---', 2)
                        if len(parts) >= 3:
                            front_matter = parts[1]
                            lines = front_matter.strip().split('\n')
                            post_info = {'title': 'Untitled', 'date': 'Unknown', 'author': 'Unknown', 'description': '', 'status': 'Draft'}
                            
                            for line in lines:
                                if ':' in line:
                                    key, value = line.split(':', 1)
                                    key = key.strip()
                                    value = value.strip().strip('"\'')
                                    if key in post_info:
                                        post_info[key] = value
                            
                            post_info['filename'] = filename
                            posts.append(post_info)
    return sorted(posts, key=lambda x: x['date'], reverse=True)

@app.route('/')
def index():
    posts = get_posts()
    return render_template_string(UPLOAD_TEMPLATE, posts=posts)

@app.route('/upload', methods=['POST'])
def upload():
    title = request.form['title']
    author = request.form['author']
    description = request.form['description']
    tags = request.form['tags']
    category = request.form['category']
    draft = request.form['draft'] == 'true'
    content = request.form['content']
    
    slug = get_slug(title)
    date = datetime.datetime.now().strftime('%Y-%m-%d')
    filename = f"{date}-{slug}.md"
    filepath = os.path.join(POSTS_DIR, filename)
    
    front_matter = f"""---
title: "{title}"
date: {datetime.datetime.now().strftime('%Y-%m-%dT%H:%M:%SZ')}
draft: {str(draft).lower()}
tags: [{', '.join([f'"{tag.strip()}"' for tag in tags.split(',')])}]
categories: ["{category}"]
author: "{author}"
description: "{description}"
---

"""
    
    with open(filepath, 'w', encoding='utf-8') as f:
        f.write(front_matter + content)
    
    os.system(f"cd {BLOG_DIR} && hugo --minify")
    
    flash(f"Post '{title}' created successfully!")
    return redirect(url_for('index'))

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=True)
EOF

# Make it executable
chmod +x /var/www/blogs/upload_interface.py

# Create systemd service
echo "🔧 Creating systemd service..."
cat > /etc/systemd/system/blog-upload.service << 'EOF'
[Unit]
Description=DataKru Blog Upload Interface
After=network.target

[Service]
Type=simple
User=www-data
WorkingDirectory=/var/www/blogs
ExecStart=/usr/bin/python3 /var/www/blogs/upload_interface.py
Restart=always

[Install]
WantedBy=multi-user.target
EOF

# Start the service
systemctl enable blog-upload
systemctl start blog-upload

# Update Nginx to proxy the upload interface
echo "🌐 Updating Nginx configuration..."
cat >> /etc/nginx/sites-available/blogs.datakru.com << 'EOF'

# Upload interface
location /upload {
    proxy_pass http://localhost:5000;
    proxy_set_header Host $host;
    proxy_set_header X-Real-IP $remote_addr;
    proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    proxy_set_header X-Forwarded-Proto $scheme;
}
EOF

# Test and reload Nginx
nginx -t && systemctl reload nginx

echo "✅ Upload interface setup complete!"
echo ""
echo "🌐 Upload Interface: https://blogs.datakru.com/upload"
echo "📝 Main Blog: https://blogs.datakru.com"
echo "🔧 Admin Panel: https://blogs.datakru.com/admin"
echo ""
echo "📚 How to use:"
echo "   1. Go to https://blogs.datakru.com/upload"
echo "   2. Fill in the form with your post details"
echo "   3. Write your content in Markdown"
echo "   4. Click 'Create Post'"
echo "   5. Your post will be automatically published!"
echo ""
echo "🎉 Happy blogging!"
