#!/bin/bash

# DataKru Blog Setup Script
# This script sets up a Hugo blog for blogs.datakru.com

echo "🚀 Setting up DataKru Blog..."

# Check if Hugo is installed
if ! command -v hugo &> /dev/null; then
    echo "❌ Hugo is not installed. Please install it first:"
    echo "   macOS: brew install hugo"
    echo "   Windows: choco install hugo"
    echo "   Linux: sudo apt-get install hugo"
    exit 1
fi

# Create blog directory
BLOG_DIR="datakru-blog"
if [ -d "$BLOG_DIR" ]; then
    echo "⚠️  Directory $BLOG_DIR already exists. Removing it..."
    rm -rf "$BLOG_DIR"
fi

echo "📁 Creating blog directory..."
hugo new site "$BLOG_DIR"
cd "$BLOG_DIR"

# Initialize git
echo "🔧 Initializing git repository..."
git init

# Add PaperMod theme
echo "🎨 Adding PaperMod theme..."
git submodule add https://github.com/adityatelange/hugo-PaperMod.git themes/PaperMod

# Create basic configuration
echo "⚙️  Creating configuration..."
cat > config.toml << EOF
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

# Create static directories
echo "📁 Creating static directories..."
mkdir -p static/images
mkdir -p static/css

# Create custom CSS
echo "🎨 Creating custom CSS..."
cat > static/css/custom.css << EOF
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

# Create README
echo "📚 Creating README..."
cat > README.md << EOF
# DataKru Blog

This is the DataKru engineering blog built with Hugo.

## Getting Started

1. **Install Hugo** (if not already installed):
   \`\`\`bash
   # macOS
   brew install hugo
   
   # Windows
   choco install hugo
   
   # Linux
   sudo apt-get install hugo
   \`\`\`

2. **Start development server**:
   \`\`\`bash
   hugo server -D
   \`\`\`

3. **Create new post**:
   \`\`\`bash
   hugo new posts/your-post-title.md
   \`\`\`

4. **Build for production**:
   \`\`\`bash
   hugo --minify
   \`\`\`

## Deployment to Hostinger

1. **Build the site**:
   \`\`\`bash
   hugo --minify
   \`\`\`

2. **Upload to Hostinger**:
   - Zip the \`public\` folder
   - Upload via Hostinger File Manager
   - Extract to \`/public_html/blogs/\`

3. **Configure subdomain**:
   - Create subdomain \`blogs\` for \`datakru.com\`
   - Point to \`/public_html/blogs/\`
   - Enable SSL certificate

## Content Guidelines

- Write in Markdown
- Use proper front matter
- Include relevant tags and categories
- Add featured images when possible
- Keep posts focused and valuable

## Support

For questions about the blog setup, contact the DataKru team.
EOF

echo "✅ Blog setup complete!"
echo ""
echo "📁 Blog directory: $BLOG_DIR"
echo "🚀 To start development server:"
echo "   cd $BLOG_DIR && hugo server -D"
echo ""
echo "📝 To create new post:"
echo "   cd $BLOG_DIR && hugo new posts/your-post-title.md"
echo ""
echo "🌐 To build for production:"
echo "   cd $BLOG_DIR && hugo --minify"
echo ""
echo "📚 Check README.md for detailed instructions!"
