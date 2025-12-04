#!/bin/bash

# Fix CMS Interface Loading
echo "🔧 Fixing CMS interface..."

# Check if running as root
if [ "$EUID" -ne 0 ]; then
    echo "❌ Please run as root: sudo $0"
    exit 1
fi

cd /var/www/blogs

# Update the admin interface with better error handling
cat > public/admin/index.html << 'EOF'
<!DOCTYPE html>
<html>
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>DataKru Blog CMS</title>
  <script src="https://unpkg.com/netlify-cms@^2.0.0/dist/netlify-cms.js"></script>
  <style>
    body { 
      font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif; 
      margin: 0; 
      padding: 0;
      background: #f8f9fa;
    }
    .header { 
      background: linear-gradient(135deg, #2563eb 0%, #3b82f6 100%); 
      color: white; 
      padding: 2rem; 
      text-align: center;
      box-shadow: 0 2px 10px rgba(0,0,0,0.1);
    }
    .header h1 { 
      margin: 0; 
      font-size: 2rem;
      font-weight: 700;
    }
    .header p { 
      margin: 0.5rem 0 0 0; 
      opacity: 0.9;
    }
    .loading {
      text-align: center;
      padding: 2rem;
      color: #666;
    }
    .error {
      background: #fff3cd;
      border: 1px solid #ffeaa7;
      color: #856404;
      padding: 1rem;
      margin: 1rem;
      border-radius: 5px;
    }
    .success {
      background: #d4edda;
      border: 1px solid #c3e6cb;
      color: #155724;
      padding: 1rem;
      margin: 1rem;
      border-radius: 5px;
    }
  </style>
</head>
<body>
  <div class="header">
    <h1>DataKru Blog CMS</h1>
    <p>Manage your blog content easily</p>
  </div>
  
  <div id="cms-loading" class="loading">
    <p>Loading CMS interface...</p>
    <p><small>If this takes too long, check the browser console for errors.</small></p>
  </div>
  
  <div id="cms-error" class="error" style="display: none;">
    <h3>CMS Loading Error</h3>
    <p>The CMS interface couldn't load properly. This might be because:</p>
    <ul>
      <li>Git backend is not configured yet</li>
      <li>Network connectivity issues</li>
      <li>JavaScript is disabled</li>
    </ul>
    <p><strong>Don't worry!</strong> You can still manage content by editing files directly on the server.</p>
  </div>
  
  <div id="cms-success" class="success" style="display: none;">
    <h3>CMS Ready!</h3>
    <p>The CMS interface should now be loading below. If you see a white screen, try refreshing the page.</p>
  </div>

  <script>
    // Show loading message
    document.getElementById('cms-loading').style.display = 'block';
    
    // Initialize CMS with error handling
    try {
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
      
      // Hide loading, show success
      document.getElementById('cms-loading').style.display = 'none';
      document.getElementById('cms-success').style.display = 'block';
      
    } catch (error) {
      console.error('CMS Error:', error);
      document.getElementById('cms-loading').style.display = 'none';
      document.getElementById('cms-error').style.display = 'block';
    }
  </script>
</body>
</html>
EOF

# Set permissions
chown -R www-data:www-data /var/www/blogs

echo "✅ CMS interface updated!"
echo ""
echo "🌐 Visit: https://blogs.datakru.com/admin"
echo "📝 The CMS should now load properly"
echo ""
echo "💡 If you still see issues:"
echo "   1. Clear browser cache (Ctrl+F5)"
echo "   2. Check browser console for errors"
echo "   3. Try a different browser"
echo ""
echo "🎉 Your blog is ready to use!"
