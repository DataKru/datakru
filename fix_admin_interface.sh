#!/bin/bash

# Fix DataKru Blog Admin Interface
# Replace the problematic Netlify CMS with a simple, working upload interface

echo "🔧 Fixing DataKru Blog admin interface..."

# Check if running as root
if [ "$EUID" -ne 0 ]; then
    echo "❌ Please run as root: sudo $0"
    exit 1
fi

cd /var/www/blogs

# Install Python and Flask if not already installed
echo "📦 Installing Python and Flask..."
apt-get update
apt-get install -y python3 python3-pip
pip3 install flask

# Create the simple upload interface
echo "🎨 Creating simple upload interface..."
cat > public/upload.html << 'EOF'
<!DOCTYPE html>
<html>
<head>
    <meta charset="utf-8">
    <title>DataKru Blog Upload</title>
    <style>
        body { 
            font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif; 
            max-width: 900px; 
            margin: 0 auto; 
            padding: 20px; 
            background: #f8f9fa;
        }
        .header { 
            background: linear-gradient(135deg, #2563eb 0%, #3b82f6 100%); 
            color: white; 
            padding: 30px; 
            margin-bottom: 30px; 
            border-radius: 10px;
            text-align: center;
        }
        .header h1 { 
            margin: 0; 
            font-size: 2.5rem;
            font-weight: 700;
        }
        .header p { 
            margin: 10px 0 0 0; 
            opacity: 0.9;
            font-size: 1.1rem;
        }
        .container {
            background: white;
            padding: 30px;
            border-radius: 10px;
            box-shadow: 0 2px 10px rgba(0,0,0,0.1);
        }
        .form-group { 
            margin-bottom: 20px; 
        }
        label { 
            display: block; 
            margin-bottom: 8px; 
            font-weight: 600;
            color: #333;
        }
        input, textarea, select { 
            width: 100%; 
            padding: 12px; 
            border: 2px solid #e1e5e9; 
            border-radius: 8px; 
            font-size: 16px;
            transition: border-color 0.3s;
        }
        input:focus, textarea:focus, select:focus {
            outline: none;
            border-color: #2563eb;
        }
        textarea { 
            height: 300px; 
            font-family: 'Monaco', 'Menlo', 'Ubuntu Mono', monospace;
        }
        .btn { 
            background: linear-gradient(135deg, #2563eb 0%, #3b82f6 100%); 
            color: white; 
            padding: 15px 30px; 
            border: none; 
            border-radius: 8px; 
            cursor: pointer; 
            font-size: 16px;
            font-weight: 600;
            transition: transform 0.2s;
            margin: 5px;
        }
        .btn:hover { 
            transform: translateY(-2px);
            box-shadow: 0 4px 15px rgba(37, 99, 235, 0.3);
        }
        .btn-secondary {
            background: #6c757d;
        }
        .btn-secondary:hover {
            background: #5a6268;
        }
        .success { 
            background: #d4edda; 
            color: #155724; 
            padding: 15px; 
            border-radius: 8px; 
            margin: 20px 0; 
            border-left: 4px solid #28a745;
        }
        .error {
            background: #f8d7da;
            color: #721c24;
            padding: 15px;
            border-radius: 8px;
            margin: 20px 0;
            border-left: 4px solid #dc3545;
        }
        .posts { 
            margin-top: 40px; 
        }
        .post { 
            background: #f8f9fa; 
            padding: 20px; 
            margin: 15px 0; 
            border-radius: 8px; 
            border-left: 4px solid #2563eb;
            transition: transform 0.2s;
        }
        .post:hover {
            transform: translateX(5px);
        }
        .post h3 { 
            margin: 0 0 10px 0; 
            color: #2563eb;
        }
        .post-meta {
            color: #666;
            font-size: 14px;
            margin-bottom: 10px;
        }
        .post-description {
            color: #555;
            line-height: 1.5;
        }
        .status-published {
            background: #d4edda;
            color: #155724;
            padding: 4px 8px;
            border-radius: 4px;
            font-size: 12px;
            font-weight: 600;
        }
        .status-draft {
            background: #fff3cd;
            color: #856404;
            padding: 4px 8px;
            border-radius: 4px;
            font-size: 12px;
            font-weight: 600;
        }
        .actions {
            margin-top: 20px;
            text-align: center;
        }
        .preview {
            background: #f8f9fa;
            border: 1px solid #e1e5e9;
            border-radius: 8px;
            padding: 20px;
            margin-top: 20px;
        }
        .preview h3 {
            margin-top: 0;
            color: #2563eb;
        }
    </style>
</head>
<body>
    <div class="header">
        <h1>DataKru Blog Upload</h1>
        <p>Create and manage your blog posts easily</p>
    </div>

    <div class="container">
        <form id="blogForm">
            <div class="form-group">
                <label for="title">Post Title *</label>
                <input type="text" id="title" name="title" required placeholder="Enter your post title">
            </div>

            <div class="form-group">
                <label for="author">Author</label>
                <input type="text" id="author" name="author" value="DataKru Team">
            </div>

            <div class="form-group">
                <label for="description">Description</label>
                <input type="text" id="description" name="description" placeholder="Brief description of your post">
            </div>

            <div class="form-group">
                <label for="tags">Tags (comma-separated)</label>
                <input type="text" id="tags" name="tags" value="datakru, data-engineering" placeholder="tag1, tag2, tag3">
            </div>

            <div class="form-group">
                <label for="category">Category</label>
                <select id="category" name="category">
                    <option value="Technical">Technical</option>
                    <option value="Tutorial">Tutorial</option>
                    <option value="News">News</option>
                    <option value="General">General</option>
                </select>
            </div>

            <div class="form-group">
                <label for="draft">Status</label>
                <select id="draft" name="draft">
                    <option value="false">Published</option>
                    <option value="true">Draft</option>
                </select>
            </div>

            <div class="form-group">
                <label for="content">Content (Markdown) *</label>
                <textarea id="content" name="content" placeholder="Write your blog post content in Markdown..." required></textarea>
            </div>

            <div class="actions">
                <button type="button" class="btn" onclick="previewPost()">Preview Post</button>
                <button type="button" class="btn btn-secondary" onclick="clearForm()">Clear Form</button>
                <button type="submit" class="btn">Create Post</button>
            </div>
        </form>

        <div id="preview" class="preview" style="display: none;">
            <h3>Post Preview</h3>
            <div id="previewContent"></div>
        </div>

        <div id="message"></div>

        <div class="posts">
            <h2>Existing Posts</h2>
            <div id="postsList">
                <p>Loading posts...</p>
            </div>
        </div>
    </div>

    <script>
        // Load existing posts
        loadPosts();

        // Form submission
        document.getElementById('blogForm').addEventListener('submit', function(e) {
            e.preventDefault();
            createPost();
        });

        function createPost() {
            const formData = new FormData(document.getElementById('blogForm'));
            const data = Object.fromEntries(formData);
            
            // Generate slug
            const slug = data.title.toLowerCase()
                .replace(/[^a-z0-9\s-]/g, '')
                .replace(/\s+/g, '-')
                .replace(/-+/g, '-')
                .trim('-');
            
            // Generate filename
            const date = new Date().toISOString().split('T')[0];
            const filename = `${date}-${slug}.md`;
            
            // Create front matter
            const frontMatter = `---
title: "${data.title}"
date: ${new Date().toISOString()}
draft: ${data.draft}
tags: [${data.tags.split(',').map(tag => `"${tag.trim()}"`).join(', ')}]
categories: ["${data.category}"]
author: "${data.author}"
description: "${data.description}"
---

${data.content}`;

            // Create the post file
            const postData = {
                filename: filename,
                content: frontMatter
            };

            // Send to server
            fetch('/api/create-post', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                },
                body: JSON.stringify(postData)
            })
            .then(response => response.json())
            .then(data => {
                if (data.success) {
                    showMessage('Post created successfully!', 'success');
                    clearForm();
                    loadPosts();
                } else {
                    showMessage('Error creating post: ' + data.error, 'error');
                }
            })
            .catch(error => {
                showMessage('Error: ' + error.message, 'error');
            });
        }

        function previewPost() {
            const formData = new FormData(document.getElementById('blogForm'));
            const data = Object.fromEntries(formData);
            
            const previewContent = document.getElementById('previewContent');
            previewContent.innerHTML = `
                <h1>${data.title}</h1>
                <p><strong>Author:</strong> ${data.author} | <strong>Date:</strong> ${new Date().toLocaleDateString()} | <strong>Status:</strong> ${data.draft === 'true' ? 'Draft' : 'Published'}</p>
                <p><strong>Description:</strong> ${data.description}</p>
                <p><strong>Tags:</strong> ${data.tags}</p>
                <p><strong>Category:</strong> ${data.category}</p>
                <hr>
                <div>${marked.parse(data.content)}</div>
            `;
            
            document.getElementById('preview').style.display = 'block';
        }

        function clearForm() {
            document.getElementById('blogForm').reset();
            document.getElementById('preview').style.display = 'none';
            document.getElementById('message').innerHTML = '';
        }

        function showMessage(text, type) {
            const messageDiv = document.getElementById('message');
            messageDiv.innerHTML = `<div class="${type}">${text}</div>`;
            setTimeout(() => {
                messageDiv.innerHTML = '';
            }, 5000);
        }

        function loadPosts() {
            fetch('/api/posts')
                .then(response => response.json())
                .then(posts => {
                    const postsList = document.getElementById('postsList');
                    if (posts.length === 0) {
                        postsList.innerHTML = `
                            <div class="post">
                                <h3>Welcome to DataKru Blog!</h3>
                                <div class="post-meta">
                                    <span class="status-published">Published</span> | 
                                    Date: ${new Date().toLocaleDateString()} | 
                                    Author: DataKru Team
                                </div>
                                <div class="post-description">
                                    This is your first blog post. Use the form above to create new posts!
                                </div>
                            </div>
                        `;
                    } else {
                        postsList.innerHTML = posts.map(post => `
                            <div class="post">
                                <h3>${post.title}</h3>
                                <div class="post-meta">
                                    <span class="status-${post.draft === 'true' ? 'draft' : 'published'}">${post.draft === 'true' ? 'Draft' : 'Published'}</span> | 
                                    Date: ${new Date(post.date).toLocaleDateString()} | 
                                    Author: ${post.author}
                                </div>
                                <div class="post-description">
                                    ${post.description || 'No description available'}
                                </div>
                            </div>
                        `).join('');
                    }
                })
                .catch(error => {
                    document.getElementById('postsList').innerHTML = '<p>Error loading posts. Please try again.</p>';
                });
        }

        // Simple markdown parser
        const marked = {
            parse: function(text) {
                return text
                    .replace(/^# (.*$)/gim, '<h1>$1</h1>')
                    .replace(/^## (.*$)/gim, '<h2>$1</h2>')
                    .replace(/^### (.*$)/gim, '<h3>$1</h3>')
                    .replace(/\*\*(.*)\*\*/gim, '<strong>$1</strong>')
                    .replace(/\*(.*)\*/gim, '<em>$1</em>')
                    .replace(/\n/gim, '<br>');
            }
        };
    </script>
</body>
</html>
EOF

# Create the Python backend
echo "🐍 Creating Python backend..."
cat > blog_backend.py << 'EOF'
#!/usr/bin/env python3

from flask import Flask, request, jsonify, send_from_directory
import os
import json
import datetime
import re
from pathlib import Path

app = Flask(__name__)

# Blog configuration
BLOG_DIR = "/var/www/blogs"
POSTS_DIR = os.path.join(BLOG_DIR, "content", "posts")
STATIC_DIR = os.path.join(BLOG_DIR, "public")

# Ensure directories exist
os.makedirs(POSTS_DIR, exist_ok=True)

def get_slug(title):
    """Convert title to URL-friendly slug"""
    slug = title.lower()
    slug = re.sub(r'[^a-z0-9\s-]', '', slug)
    slug = re.sub(r'\s+', '-', slug)
    slug = re.sub(r'-+', '-', slug)
    return slug.strip('-')

def get_posts():
    """Get list of existing posts"""
    posts = []
    if os.path.exists(POSTS_DIR):
        for filename in sorted(os.listdir(POSTS_DIR), reverse=True):
            if filename.endswith('.md'):
                filepath = os.path.join(POSTS_DIR, filename)
                try:
                    with open(filepath, 'r', encoding='utf-8') as f:
                        content = f.read()
                        if content.startswith('---'):
                            parts = content.split('---', 2)
                            if len(parts) >= 3:
                                front_matter = parts[1]
                                lines = front_matter.strip().split('\n')
                                post_info = {
                                    'title': 'Untitled', 
                                    'date': 'Unknown', 
                                    'author': 'Unknown', 
                                    'description': '', 
                                    'draft': 'true',
                                    'filename': filename
                                }
                                
                                for line in lines:
                                    if ':' in line:
                                        key, value = line.split(':', 1)
                                        key = key.strip()
                                        value = value.strip().strip('"\'')
                                        if key in post_info:
                                            post_info[key] = value
                                
                                posts.append(post_info)
                except Exception as e:
                    print(f"Error reading {filename}: {e}")
    return posts

@app.route('/')
def index():
    return send_from_directory(STATIC_DIR, 'upload.html')

@app.route('/api/posts')
def api_posts():
    """Get all posts"""
    posts = get_posts()
    return jsonify(posts)

@app.route('/api/create-post', methods=['POST'])
def create_post():
    """Create a new blog post"""
    try:
        data = request.get_json()
        filename = data['filename']
        content = data['content']
        
        filepath = os.path.join(POSTS_DIR, filename)
        
        # Write the file
        with open(filepath, 'w', encoding='utf-8') as f:
            f.write(content)
        
        # Build the site
        os.system(f"cd {BLOG_DIR} && hugo --minify")
        
        return jsonify({
            'success': True,
            'message': f'Post "{filename}" created successfully!',
            'filename': filename
        })
        
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=True)
EOF

# Make it executable
chmod +x blog_backend.py

# Create systemd service
echo "🔧 Creating systemd service..."
cat > /etc/systemd/system/blog-backend.service << 'EOF'
[Unit]
Description=DataKru Blog Backend
After=network.target

[Service]
Type=simple
User=www-data
WorkingDirectory=/var/www/blogs
ExecStart=/usr/bin/python3 /var/www/blogs/blog_backend.py
Restart=always

[Install]
WantedBy=multi-user.target
EOF

# Stop old service if running
systemctl stop blog-upload 2>/dev/null || true
systemctl disable blog-upload 2>/dev/null || true

# Start new service
systemctl enable blog-backend
systemctl start blog-backend

# Update Nginx configuration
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

    # Upload interface
    location /upload {
        proxy_pass http://localhost:5000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }

    # API endpoints
    location /api/ {
        proxy_pass http://localhost:5000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
EOF

# Test and reload Nginx
nginx -t && systemctl reload nginx

# Set permissions
chown -R www-data:www-data /var/www/blogs

echo "✅ Admin interface fixed!"
echo ""
echo "🌐 Upload Interface: https://blogs.datakru.com/upload"
echo "📝 Main Blog: https://blogs.datakru.com"
echo ""
echo "🎉 Now you can:"
echo "   1. Go to https://blogs.datakru.com/upload"
echo "   2. Fill in the form with your post details"
echo "   3. Write your content in Markdown"
echo "   4. Click 'Create Post'"
echo "   5. Your post will be automatically published!"
echo ""
echo "📚 Features:"
echo "   ✅ Simple, user-friendly interface"
echo "   ✅ Live preview of posts"
echo "   ✅ Markdown support"
echo "   ✅ Automatic post generation"
echo "   ✅ Real-time post listing"
echo ""
echo "🚀 Happy blogging!"
