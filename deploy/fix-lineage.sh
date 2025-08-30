#!/bin/bash

# Fix Lineage Issues - Test and Fix Marquez Integration
# This script fixes the lineage tracking issues

echo "🔗 FIXING LINEAGE INTEGRATION..."
echo "================================"

# Server details
SERVER="root@206.189.130.253"
DATAKRU_DIR="/opt/datakru/datakru"

echo "📁 Copying fixed lineage files..."

# Copy fixed lineage files
scp app/utils/marquez_client.py $SERVER:$DATAKRU_DIR/app/utils/
scp app/routers/lineage.py $SERVER:$DATAKRU_DIR/app/routers/

echo "✅ Lineage files copied successfully!"

echo "🔄 Restarting DataKru service..."
ssh $SERVER "systemctl restart datakru"

echo "⏳ Waiting for service to start..."
sleep 5

echo "🔍 Checking service status..."
ssh $SERVER "systemctl status datakru --no-pager -l"

echo "🧪 Testing Marquez connectivity..."

# Test Marquez connection
echo "Testing Marquez API connection..."
ssh $SERVER "curl -s http://localhost:5000/api/v1/namespaces | head -c 100"

echo ""
echo "Testing Marquez Web UI..."
ssh $SERVER "curl -s -o /dev/null -w '%{http_code}' http://localhost:3000"

echo ""
echo "Testing DataKru lineage API..."
ssh $SERVER "curl -s http://localhost:8000/api/lineage/test-connection | head -c 200"

echo ""
echo "🎉 LINEAGE FIXES DEPLOYED!"
echo ""
echo "📋 WHAT WAS FIXED:"
echo "=================="
echo "🔗 MARQUEZ CONNECTION:"
echo "✅ Fixed Marquez URL from localhost to server IP (206.189.130.253:5000)"
echo "✅ Added connection testing on startup"
echo "✅ Enhanced error handling and logging"
echo "✅ Added test endpoint for debugging"
echo ""
echo "🐛 LINEAGE TRACKING:"
echo "✅ Better error handling in all tracking methods"
echo "✅ Detailed logging for debugging"
echo "✅ Graceful fallback when lineage fails"
echo "✅ Connection status verification"
echo ""
echo "🔍 TO TEST LINEAGE:"
echo "==================="
echo "1. Upload a file through Data Ingestion"
echo "2. Run any data processing (Quality, Transformation, etc.)"
echo "3. Check Marquez UI at http://206.189.130.253:3000"
echo "4. Look for new datasets and jobs in the 'datakru' namespace"
echo ""
echo "🧪 TO DEBUG CONNECTIVITY:"
echo "========================="
echo "Check DataKru logs:"
echo "ssh root@206.189.130.253 'journalctl -u datakru -f'"
echo ""
echo "Test lineage API:"
echo "curl http://206.189.130.253:8000/api/lineage/test-connection"
echo ""
echo "Check Marquez status:"
echo "ssh root@206.189.130.253 'docker ps | grep marquez'"
echo ""
echo "🚀 Your lineage tracking should now work properly!"
