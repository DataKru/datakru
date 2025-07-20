#!/bin/bash

# DataKru Deployment Verification Script
echo "🔍 Verifying DataKru deployment..."

# Test database connection
echo "📊 Testing database connection..."
mysql -u datakru_user -p datakru -e "SHOW TABLES;" <<< "DataKru2024#"

# Test app status
echo "🚀 Testing app status..."
systemctl status datakru

# Test app response
echo "🌐 Testing app response..."
curl -s http://localhost:8000 | head -20

# Test registration endpoint
echo "📝 Testing registration endpoint..."
curl -s -X POST http://localhost:8000/auth/register \
  -H "Content-Type: application/x-www-form-urlencoded" \
  -d "username=testuser&email=test@example.com&password=test123&confirm_password=test123" \
  | head -10

# Test external access
echo "🌍 Testing external access..."
curl -s https://datakru.com | head -10

echo "✅ Verification complete!" 