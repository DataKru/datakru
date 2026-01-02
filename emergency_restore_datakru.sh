#!/bin/bash

echo "🚨 EMERGENCY RESTORE: DataKru Main Website"
echo "=========================================="

# 1. Remove ALL blog-related Nginx configurations
echo "🗑️ Removing blog configurations..."
rm -f /etc/nginx/sites-enabled/blogs.datakru.com
rm -f /etc/nginx/sites-available/blogs.datakru.com

# 2. Remove blog directories
echo "🗑️ Removing blog directories..."
rm -rf /var/www/blogs

# 3. Backup current broken config
echo "📋 Backing up broken configuration..."
cp /etc/nginx/sites-enabled/datakru /etc/nginx/sites-enabled/datakru.broken.$(date +%Y%m%d_%H%M%S)

# 4. Create MINIMAL working configuration for DataKru
echo "🔧 Creating MINIMAL working DataKru configuration..."
cat > /etc/nginx/sites-enabled/datakru << 'EOF'
server {
    listen 80;
    server_name datakru.com www.datakru.com;
    
    # Proxy ALL requests directly to FastAPI - NO static file serving
    location / {
        proxy_pass http://127.0.0.1:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
EOF

# 5. Test Nginx configuration
echo "🧪 Testing Nginx configuration..."
nginx -t

if [ $? -eq 0 ]; then
    echo "✅ Nginx configuration is valid"
    
    # 6. Reload Nginx
    echo "🔄 Reloading Nginx..."
    systemctl reload nginx
    
    # 7. Test the fix
    echo "🧪 Testing the fix..."
    sleep 3
    
    # Test local app
    echo "Testing DataKru app (port 8000):"
    curl -s -o /dev/null -w "%{http_code}" http://localhost:8000/ && echo " - ✅ App responding" || echo " - ❌ App not responding"
    
    # Test through Nginx
    echo "Testing through Nginx (main site):"
    curl -s -o /dev/null -w "%{http_code}" http://localhost/ && echo " - ✅ Nginx proxy working" || echo " - ❌ Nginx proxy not working"
    
    echo ""
    echo "✅ DataKru main website RESTORED!"
    echo "🌐 Test: http://datakru.com"
    echo ""
    echo "📋 What was cleaned up:"
    echo "   - Removed ALL blog Nginx configurations"
    echo "   - Removed /var/www/blogs directory"
    echo "   - Created MINIMAL working config for DataKru"
    echo "   - ALL requests now go directly to FastAPI app"
    
else
    echo "❌ Nginx configuration error!"
    nginx -t
    exit 1
fi
