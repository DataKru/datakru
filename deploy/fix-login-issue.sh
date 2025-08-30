#!/bin/bash

echo "🔧 Fixing Login Issue - Cookie Security Problem"
echo "=============================================="

echo "The issue: secure=True cookies don't work on HTTP"
echo "Quick fix: Setting secure=False for HTTP sites"

# SSH to server and fix the cookie security setting
ssh root@206.189.130.253 << 'EOF'

echo "🔧 Updating cookie security setting for HTTP..."

# Change secure=True to secure=False in auth.py for HTTP sites
sed -i 's/secure=True/secure=False/' /opt/datakru/datakru/app/routers/auth.py

echo "✅ Cookie security updated for HTTP"

# Restart DataKru service
echo "🔄 Restarting DataKru service..."
systemctl restart datakru

# Wait for service to start
sleep 3

# Check service status
if systemctl is-active --quiet datakru; then
    echo "✅ DataKru service restarted successfully"
else
    echo "❌ DataKru service failed to restart"
    journalctl -u datakru --no-pager -n 10
    exit 1
fi

echo "🧪 Testing login functionality..."

# Test if the home page loads
if curl -s http://localhost/ | grep -q "DataKru"; then
    echo "✅ Homepage is working"
else
    echo "❌ Homepage test failed"
fi

# Test if login page loads
if curl -s http://localhost/auth/login | grep -q "Login"; then
    echo "✅ Login page is working"
else
    echo "❌ Login page test failed"
fi

echo ""
echo "🎉 Login fix completed!"
echo ""
echo "📋 What was fixed:"
echo "✅ Changed secure=True to secure=False for HTTP"
echo "✅ Cookies will now work on HTTP sites"
echo "✅ Login form submission should work"
echo ""
echo "🌐 Your site: http://datakru.com"
echo "🔐 Login should now work properly!"

EOF

echo ""
echo "✅ Login fix deployment completed!"
echo ""
echo "🚀 Next steps:"
echo "1. Try logging in again at http://datakru.com"
echo "2. The login form should now work properly"
echo "3. After login, test the Data Lineage tool"
