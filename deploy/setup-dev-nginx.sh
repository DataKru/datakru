#!/bin/bash

# Setup Nginx for Dev Environment
# This script configures Nginx to serve dev.datakru.com

set -e

echo "🌐 Setting up Nginx for Dev Environment..."
echo "==========================================="

DEV_PORT=8001

# Create Nginx configuration for dev
echo "📝 Creating Nginx configuration for dev.datakru.com..."
cat > /etc/nginx/sites-available/dev.datakru.com << EOF
# HTTP server block - redirect to HTTPS (optional, can be HTTP for dev)
server {
    listen 80;
    server_name dev.datakru.com;

    # Large file uploads
    client_max_body_size 200M;
    client_body_timeout 300s;
    client_header_timeout 300s;

    # Proxy to DataKru FastAPI application (dev)
    location / {
        proxy_pass http://127.0.0.1:${DEV_PORT};
        proxy_set_header Host \$host;
        proxy_set_header X-Real-IP \$remote_addr;
        proxy_set_header X-Forwarded-For \$proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto \$scheme;
        
        # WebSocket support
        proxy_http_version 1.1;
        proxy_set_header Upgrade \$http_upgrade;
        proxy_set_header Connection "upgrade";
        
        # Timeouts
        proxy_connect_timeout 60s;
        proxy_send_timeout 60s;
        proxy_read_timeout 60s;
    }

    # Static files
    location /static/ {
        proxy_pass http://127.0.0.1:${DEV_PORT}/static/;
        expires 1y;
        add_header Cache-Control "public, immutable";
    }

    # Health check endpoint
    location /health {
        proxy_pass http://127.0.0.1:${DEV_PORT}/health;
        access_log off;
    }
}
EOF

# Enable the site
echo "🔗 Enabling dev site..."
ln -sf /etc/nginx/sites-available/dev.datakru.com /etc/nginx/sites-enabled/

# Test Nginx configuration
echo "🧪 Testing Nginx configuration..."
nginx -t

if [ $? -eq 0 ]; then
    echo "✅ Nginx configuration is valid"
    echo "🔄 Reloading Nginx..."
    systemctl reload nginx
    echo "✅ Nginx reloaded successfully"
else
    echo "❌ Nginx configuration has errors"
    exit 1
fi

echo ""
echo "🎉 Nginx setup for dev environment completed!"
echo ""
echo "📝 Next Steps:"
echo "   1. Add DNS A record: dev.datakru.com -> 206.189.130.253"
echo "   2. (Optional) Set up HTTPS with Certbot:"
echo "      certbot --nginx -d dev.datakru.com"
echo ""
echo "🌐 Dev environment will be accessible at:"
echo "   http://dev.datakru.com (after DNS setup)"

