#!/bin/bash

# Fix Data Lineage Navigation Menu
echo "🔧 Fixing Data Lineage Navigation..."

SERVER="root@206.189.130.253"
SERVER_PATH="/opt/datakru/datakru"

echo "📋 Deploying navigation template fixes..."
scp templates/tools/base.html ${SERVER}:${SERVER_PATH}/templates/tools/
scp templates/base.html ${SERVER}:${SERVER_PATH}/templates/

echo "📋 Restarting DataKru service..."
ssh ${SERVER} "systemctl restart datakru && sleep 3"

echo "📋 Testing the fix..."
ssh ${SERVER} "curl -s -o /dev/null -w '%{http_code}' http://localhost:8000/tools/lineage"

echo ""
echo "✅ Navigation fix deployed!"
echo "🎯 Data Lineage should now appear in:"
echo "   - Left sidebar under 'Data Tools'"
echo "   - Top navigation 'Tools' dropdown"
echo ""
echo "🌐 Check at: https://datakru.com/tools/lineage"
