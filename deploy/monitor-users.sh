#!/bin/bash

# DataKru User Monitoring Script
echo "🔍 DataKru User Activity Monitor"
echo "=================================="

# Check database for all users
echo "📊 All Registered Users:"
mysql -u datakru_user -p datakru -e "
SELECT 
    username, 
    email, 
    is_active, 
    created_at, 
    updated_at 
FROM users 
ORDER BY created_at DESC;
" <<< "DataKru2024#"

echo ""
echo "🔐 Active Users (Last 24 hours):"
mysql -u datakru_user -p datakru -e "
SELECT 
    username, 
    email, 
    updated_at 
FROM users 
WHERE updated_at >= DATE_SUB(NOW(), INTERVAL 24 HOUR)
ORDER BY updated_at DESC;
" <<< "DataKru2024#"

echo ""
echo "📈 Recent Login Activity (from logs):"
journalctl -u datakru --since "1 hour ago" | grep -i "login\|auth" | tail -10

echo ""
echo "🌐 Current App Status:"
systemctl status datakru --no-pager

echo ""
echo "📊 Database Connection Test:"
mysql -u datakru_user -p datakru -e "SELECT COUNT(*) as total_users FROM users;" <<< "DataKru2024#" 