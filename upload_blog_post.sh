#!/bin/bash

# DataKru Blog Post Upload Script
# Usage: ./upload_blog_post.sh "Post Title" "content.md"

if [ $# -lt 2 ]; then
    echo "Usage: $0 \"Post Title\" \"content.md\""
    echo "Example: $0 \"My First Post\" \"my-post-content.md\""
    exit 1
fi

POST_TITLE="$1"
CONTENT_FILE="$2"

# Check if content file exists
if [ ! -f "$CONTENT_FILE" ]; then
    echo "❌ Content file '$CONTENT_FILE' not found!"
    exit 1
fi

# Generate slug from title
SLUG=$(echo "$POST_TITLE" | tr '[:upper:]' '[:lower:]' | sed 's/[^a-z0-9]/-/g' | sed 's/--*/-/g' | sed 's/^-\|-$//g')

# Generate filename with date
DATE=$(date +%Y-%m-%d)
FILENAME="content/posts/${DATE}-${SLUG}.md"

echo "📝 Creating blog post: $POST_TITLE"
echo "📁 File: $FILENAME"

# Create the post file
cat > "$FILENAME" << EOF
---
title: "$POST_TITLE"
date: $(date -u +%Y-%m-%dT%H:%M:%SZ)
draft: false
tags: ["datakru", "data-engineering"]
categories: ["Technical"]
author: "DataKru Team"
description: "Brief description of your post"
---

EOF

# Append the content
cat "$CONTENT_FILE" >> "$FILENAME"

echo "✅ Post created: $FILENAME"
echo ""
echo "📝 To edit the post:"
echo "   nano $FILENAME"
echo ""
echo "🔨 To build and deploy:"
echo "   cd /var/www/blogs && hugo --minify"
echo ""
echo "🌐 To view: https://blogs.datakru.com"
