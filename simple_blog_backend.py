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

@app.route('/api/delete-post/<filename>', methods=['DELETE'])
def delete_post(filename):
    """Delete a blog post"""
    try:
        filepath = os.path.join(POSTS_DIR, filename)
        if os.path.exists(filepath):
            os.remove(filepath)
            # Rebuild the site
            os.system(f"cd {BLOG_DIR} && hugo --minify")
            return jsonify({'success': True, 'message': f'Post "{filename}" deleted successfully!'})
        else:
            return jsonify({'success': False, 'error': 'Post not found'}), 404
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=True)
