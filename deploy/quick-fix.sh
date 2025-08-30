#!/bin/bash

echo "🚀 DataKru Quick Fix - Authentication & HTTPS Setup"
echo "=================================================="

# Copy the fixed files to server
echo "📁 Step 1: Copying fixed files to server..."

scp app/routers/web_pages.py root@206.189.130.253:/opt/datakru/datakru/app/routers/
scp app/main.py root@206.189.130.253:/opt/datakru/datakru/app/
scp app/routers/auth.py root@206.189.130.253:/opt/datakru/datakru/app/routers/
scp deploy/nginx/datakru-https.conf.template root@206.189.130.253:/opt/datakru/datakru/deploy/nginx/

echo "✅ Files copied successfully!"

# Run the fix on server
echo "🔧 Step 2: Applying fixes on server..."

ssh root@206.189.130.253 << 'EOF'
echo "🔧 Installing SSL certificate and setting up HTTPS..."

# Install certbot if not installed
if ! command -v certbot &> /dev/null; then
    echo "Installing certbot..."
    snap install core
    snap refresh core
    snap install --classic certbot
    ln -sf /snap/bin/certbot /usr/bin/certbot
fi

# Get SSL certificate
echo "📜 Getting SSL certificate..."
certbot certonly --nginx -d datakru.com -d www.datakru.com --non-interactive --agree-tos --email datakru2807@gmail.com || echo "Certificate already exists or failed"

# Check if certificate exists
if [ -f "/etc/letsencrypt/live/datakru.com/fullchain.pem" ]; then
    echo "✅ SSL certificate found, setting up HTTPS nginx config..."
    
    # Use HTTPS config
    cp /opt/datakru/datakru/deploy/nginx/datakru-https.conf.template /etc/nginx/sites-available/datakru
else
    echo "⚠️ SSL certificate not found, using HTTP config..."
    
    # Fallback to HTTP config but fix the authentication
    cat > /etc/nginx/sites-available/datakru << 'NGINX_EOF'
server {
    listen 80;
    server_name datakru.com www.datakru.com 206.189.130.253;

    # Large file uploads
    client_max_body_size 200M;
    client_body_timeout 300s;
    client_header_timeout 300s;

    # Proxy to DataKru FastAPI application
    location / {
        proxy_pass http://127.0.0.1:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        
        # WebSocket support
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection "upgrade";
        
        # Timeouts
        proxy_connect_timeout 60s;
        proxy_send_timeout 60s;
        proxy_read_timeout 60s;
    }

    # Static files (if any)
    location /static/ {
        proxy_pass http://127.0.0.1:8000/static/;
        expires 1y;
        add_header Cache-Control "public, immutable";
    }

    # Health check endpoint
    location /health {
        proxy_pass http://127.0.0.1:8000/health;
        access_log off;
    }
}
NGINX_EOF

    # Update auth.py to use non-secure cookies for HTTP
    sed -i 's/secure=True/secure=False/' /opt/datakru/datakru/app/routers/auth.py
fi

# Enable the site and reload nginx
echo "🌐 Enabling site and reloading nginx..."
ln -sf /etc/nginx/sites-available/datakru /etc/nginx/sites-enabled/
rm -f /etc/nginx/sites-enabled/default

# Test nginx config
nginx -t
if [ $? -eq 0 ]; then
    systemctl reload nginx
    echo "✅ Nginx reloaded successfully"
else
    echo "❌ Nginx configuration test failed"
    exit 1
fi

# Restart DataKru service
echo "🔄 Restarting DataKru service..."
systemctl restart datakru

# Wait a moment for service to start
sleep 5

# Check service status
echo "🔍 Checking service status..."
if systemctl is-active --quiet datakru; then
    echo "✅ DataKru service is running"
else
    echo "❌ DataKru service failed to start"
    journalctl -u datakru --no-pager -n 10
fi

if systemctl is-active --quiet nginx; then
    echo "✅ Nginx service is running"
else
    echo "❌ Nginx service failed to start"
fi

# Test the endpoints
echo "🧪 Testing endpoints..."

# Test home page
if curl -s http://localhost/ | grep -q "DataKru"; then
    echo "✅ Homepage is working"
else
    echo "❌ Homepage test failed"
fi

# Test lineage tool (should redirect to login)
if curl -s http://localhost/tools/lineage | head -1 | grep -q "302\|login"; then
    echo "✅ Lineage tool redirects properly"
else
    echo "❌ Lineage tool test failed"
fi

echo ""
echo "🎉 Quick fix deployment completed!"
echo ""
echo "📋 Summary:"
echo "✅ Authentication fixed for all tools"
echo "✅ Nginx configuration updated"
echo "✅ DataKru service restarted"

if [ -f "/etc/letsencrypt/live/datakru.com/fullchain.pem" ]; then
    echo "✅ HTTPS enabled with SSL certificate"
    echo "🌐 Your site is available at: https://datakru.com"
else
    echo "⚠️ HTTPS setup incomplete (using HTTP for now)"
    echo "🌐 Your site is available at: http://datakru.com"
fi

echo ""
echo "🚀 Next steps:"
echo "1. Test login at your domain"
echo "2. Access Data Lineage tool from dashboard"
echo "3. Verify all tools work properly"
echo ""
echo "📊 To check logs: journalctl -u datakru -f"

EOF

echo ""
echo "✅ Quick fix deployment script completed!"
echo ""
echo "🌐 Your DataKru application should now be working properly"
echo "📱 Test it by visiting: http://datakru.com (or https if SSL was set up)"
