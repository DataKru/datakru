#!/bin/bash

echo "🔧 Fixing Nginx configuration for DataKru..."

# Copy the Nginx configuration
cp deploy/nginx/datakru.conf.template /etc/nginx/sites-available/datakru

# Enable the site
ln -sf /etc/nginx/sites-available/datakru /etc/nginx/sites-enabled/

# Remove default site if it exists
rm -f /etc/nginx/sites-enabled/default

# Test Nginx configuration
echo "🧪 Testing Nginx configuration..."
nginx -t

if [ $? -eq 0 ]; then
    echo "✅ Nginx configuration is valid"
    
    # Reload Nginx
    echo "🔄 Reloading Nginx..."
    systemctl reload nginx
    
    echo "✅ Nginx configuration updated and reloaded"
    echo "🌐 DataKru should now be accessible at http://206.189.130.253"
else
    echo "❌ Nginx configuration has errors. Please fix them first."
    exit 1
fi
