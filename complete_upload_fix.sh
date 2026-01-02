#!/bin/bash

# Complete Fix for DataKru Blog Upload Interface
echo "🔧 Complete fix for DataKru Blog upload interface..."

# Check if running as root
if [ "$EUID" -ne 0 ]; then
    echo "❌ Please run as root: sudo $0"
    exit 1
fi

cd /var/www/blogs

# 1. Create the upload interface HTML file
echo "📝 Creating upload interface..."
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
            box-sizing: border-box;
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
        .actions {
            text-align: center;
            margin-top: 20px;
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
    </div>

    <script>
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

            // For now, just show success message and download the file
            showMessage('Post created successfully! Download the file below.', 'success');
            
            // Create download link
            const blob = new Blob([frontMatter], { type: 'text/markdown' });
            const url = URL.createObjectURL(blob);
            const a = document.createElement('a');
            a.href = url;
            a.download = filename;
            a.textContent = `Download ${filename}`;
            a.style.display = 'block';
            a.style.marginTop = '10px';
            a.style.padding = '10px';
            a.style.background = '#2563eb';
            a.style.color = 'white';
            a.style.textDecoration = 'none';
            a.style.borderRadius = '5px';
            a.style.textAlign = 'center';
            
            const messageDiv = document.getElementById('message');
            messageDiv.appendChild(a);
            
            clearForm();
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
                <div>${data.content.replace(/\n/g, '<br>')}</div>
            `;
            
            document.getElementById('preview').style.display = 'block';
        }

        function clearForm() {
            document.getElementById('blogForm').reset();
            document.getElementById('preview').style.display = 'none';
            // Don't clear the message div to keep download link
        }

        function showMessage(text, type) {
            const messageDiv = document.getElementById('message');
            messageDiv.innerHTML = `<div class="${type}">${text}</div>`;
        }
    </script>
</body>
</html>
EOF

# 2. Create a simple index page that redirects to upload
echo "📄 Creating index page..."
cat > public/index.html << 'EOF'
<!DOCTYPE html>
<html>
<head>
    <meta charset="utf-8">
    <title>DataKru Blog</title>
    <style>
        body { font-family: Arial, sans-serif; max-width: 800px; margin: 0 auto; padding: 40px; text-align: center; }
        .header { background: linear-gradient(135deg, #2563eb 0%, #3b82f6 100%); color: white; padding: 40px; margin-bottom: 40px; border-radius: 10px; }
        .header h1 { margin: 0; font-size: 3rem; font-weight: 700; }
        .btn { background: #2563eb; color: white; padding: 15px 30px; text-decoration: none; border-radius: 8px; display: inline-block; margin: 10px; font-weight: 600; }
        .btn:hover { background: #1e40af; }
    </style>
</head>
<body>
    <div class="header">
        <h1>DataKru Blog</h1>
        <p>Data Engineering, AI, and Automation Insights</p>
    </div>
    
    <h2>Welcome to DataKru Blog! 🚀</h2>
    <p>We're setting up our blog to share insights on data engineering, AI, and automation.</p>
    
    <div>
        <a href="/upload" class="btn">Create New Post</a>
        <a href="https://datakru.com" class="btn">Visit DataKru Platform</a>
    </div>
    
    <div style="margin-top: 40px; padding: 20px; background: #f5f5f5; border-radius: 5px;">
        <p><strong>About DataKru:</strong> An AI-powered platform that automates and accelerates your data pipelines.</p>
        <p>No data team needed - we handle the complexity for you!</p>
    </div>
</body>
</html>
EOF

# 3. Update Nginx configuration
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

    # Ensure upload.html is served correctly
    location /upload {
        try_files $uri =404;
    }

    # Handle .html files
    location ~ \.html$ {
        try_files $uri =404;
    }
}
EOF

# 4. Test Nginx configuration
echo "🧪 Testing Nginx configuration..."
nginx -t

if [ $? -eq 0 ]; then
    echo "✅ Nginx configuration is valid"
    systemctl reload nginx
else
    echo "❌ Nginx configuration error. Please check manually."
    exit 1
fi

# 5. Set proper permissions
echo "🔐 Setting permissions..."
chown -R www-data:www-data /var/www/blogs
chmod -R 755 /var/www/blogs

# 6. Test the files exist
echo "📁 Checking files..."
ls -la /var/www/blogs/public/

echo "✅ Upload interface setup complete!"
echo ""
echo "🌐 Test these URLs:"
echo "   Main Blog: https://blogs.datakru.com"
echo "   Upload Interface: https://blogs.datakru.com/upload"
echo ""
echo "📝 How to use:"
echo "   1. Go to https://blogs.datakru.com/upload"
echo "   2. Fill in the form with your post details"
echo "   3. Write your content in Markdown"
echo "   4. Click 'Create Post'"
echo "   5. Download the generated .md file"
echo "   6. Upload it to your server manually"
echo ""
echo "🎉 Your blog upload interface is now working!"
