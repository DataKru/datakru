#!/bin/bash

echo "🔒 Setting up HTTPS for DataKru"
echo "==============================="

# 1. Install Certbot
echo "📦 Installing Certbot..."
apt update
apt install -y certbot python3-certbot-nginx

# 2. Stop Nginx temporarily
echo "⏸️ Stopping Nginx..."
systemctl stop nginx

# 3. Get SSL certificate
echo "🔐 Getting SSL certificate..."
certbot certonly --standalone -d datakru.com -d www.datakru.com --non-interactive --agree-tos --email admin@datakru.com

# 4. Update Nginx configuration for HTTPS
echo "🔧 Updating Nginx configuration for HTTPS..."
cat > /etc/nginx/sites-enabled/datakru << 'EOF'
# HTTP to HTTPS redirect
server {
    listen 80;
    server_name datakru.com www.datakru.com;
    return 301 https://$server_name$request_uri;
}

# HTTPS configuration
server {
    listen 443 ssl http2;
    server_name datakru.com www.datakru.com;
    
    # SSL certificates
    ssl_certificate /etc/letsencrypt/live/datakru.com/fullchain.pem;
    ssl_certificate_key /etc/letsencrypt/live/datakru.com/privkey.pem;
    
    # SSL configuration
    ssl_protocols TLSv1.2 TLSv1.3;
    ssl_ciphers ECDHE-RSA-AES256-GCM-SHA512:DHE-RSA-AES256-GCM-SHA512:ECDHE-RSA-AES256-GCM-SHA384:DHE-RSA-AES256-GCM-SHA384;
    ssl_prefer_server_ciphers off;
    ssl_session_cache shared:SSL:10m;
    ssl_session_timeout 10m;
    
    # Security headers
    add_header Strict-Transport-Security "max-age=31536000; includeSubDomains" always;
    add_header X-Frame-Options DENY always;
    add_header X-Content-Type-Options nosniff always;
    add_header X-XSS-Protection "1; mode=block" always;
    
    # Proxy to FastAPI
    location / {
        proxy_pass http://127.0.0.1:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_set_header X-Forwarded-Host $host;
        proxy_set_header X-Forwarded-Port $server_port;
    }
    
    # Handle static files
    location /static/ {
        alias /opt/datakru/datakru/static/;
        expires 1y;
        add_header Cache-Control "public, immutable";
    }
}
EOF

# 5. Test Nginx configuration
echo "🧪 Testing Nginx configuration..."
nginx -t

if [ $? -eq 0 ]; then
    echo "✅ Nginx configuration is valid"
    
    # 6. Start Nginx
    echo "🚀 Starting Nginx..."
    systemctl start nginx
    systemctl enable nginx
    
    # 7. Test HTTPS
    echo "🧪 Testing HTTPS..."
    sleep 3
    
    echo "Testing HTTP redirect:"
    curl -s -o /dev/null -w "%{http_code}" http://datakru.com && echo " - HTTP redirect working" || echo " - HTTP redirect failed"
    
    echo "Testing HTTPS:"
    curl -s -o /dev/null -w "%{http_code}" https://datakru.com && echo " - HTTPS working" || echo " - HTTPS failed"
    
    echo ""
    echo "✅ HTTPS setup complete!"
    echo "🌐 Your website is now available at:"
    echo "   https://datakru.com"
    echo "   https://www.datakru.com"
    echo ""
    echo "📋 What was configured:"
    echo "   - SSL certificates from Let's Encrypt"
    echo "   - HTTP to HTTPS redirect"
    echo "   - Security headers"
    echo "   - Modern SSL configuration"
    
else
    echo "❌ Nginx configuration error!"
    nginx -t
    exit 1
fi

# 8. Set up auto-renewal
echo "🔄 Setting up SSL auto-renewal..."
echo "0 12 * * * /usr/bin/certbot renew --quiet" | crontab -

echo "✅ SSL certificate auto-renewal configured!"
