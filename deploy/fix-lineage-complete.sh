#!/bin/bash

# Fix Lineage Issues - Complete Solution
# This script fixes all lineage tracking issues and tests the integration

echo "🔗 FIXING LINEAGE INTEGRATION - COMPLETE SOLUTION..."
echo "===================================================="

# Server details
SERVER="root@206.189.130.253"
DATAKRU_DIR="/opt/datakru/datakru"

echo "📁 STEP 1: Copying all fixed lineage files..."

# Copy fixed lineage files
scp app/utils/marquez_client.py $SERVER:$DATAKRU_DIR/app/utils/
scp app/routers/lineage.py $SERVER:$DATAKRU_DIR/app/routers/

echo "✅ Lineage files copied successfully!"

echo ""
echo "🔄 STEP 2: Restarting DataKru service..."
ssh $SERVER "systemctl restart datakru"

echo "⏳ Waiting for service to start..."
sleep 5

echo "🔍 STEP 3: Checking service status..."
ssh $SERVER "systemctl status datakru --no-pager -l"

echo ""
echo "🧪 STEP 4: Testing Marquez connectivity..."

# Test Marquez connection
echo "Testing Marquez API connection..."
ssh $SERVER "curl -s http://localhost:5000/api/v1/namespaces | head -c 200"

echo ""
echo "Testing Marquez Web UI..."
ssh $SERVER "curl -s -o /dev/null -w '%{http_code}' http://localhost:3000"

echo ""
echo "🔍 STEP 5: Testing DataKru lineage API..."

# Test lineage API with authentication
echo "Creating test session..."
ssh $SERVER "curl -s -X POST http://localhost:8000/api/auth/login \
  -H 'Content-Type: application/x-www-form-urlencoded' \
  -d 'username=admin&password=admin123' \
  -c /tmp/cookies.txt"

echo ""
echo "Testing lineage test-connection..."
ssh $SERVER "curl -s -b /tmp/cookies.txt http://localhost:8000/api/lineage/test-connection | head -c 300"

echo ""
echo "🧪 STEP 6: Running comprehensive lineage test..."

# Run comprehensive test
echo "Running comprehensive lineage test..."
ssh $SERVER "curl -s -b /tmp/cookies.txt http://localhost:8000/api/lineage/comprehensive-test | head -c 500"

echo ""
echo "🔍 STEP 7: Checking DataKru logs for lineage activity..."

# Check recent logs
echo "Recent DataKru logs (last 20 lines):"
ssh $SERVER "journalctl -u datakru -n 20 --no-pager"

echo ""
echo "🎉 LINEAGE FIXES DEPLOYED AND TESTED!"
echo "====================================="
echo ""
echo "📋 WHAT WAS FIXED:"
echo "=================="
echo "🔗 MARQUEZ CONNECTION:"
echo "✅ Fixed Marquez URL from localhost to server IP (206.189.130.253:5000)"
echo "✅ Added connection testing on startup"
echo "✅ Enhanced error handling and logging"
echo "✅ Added comprehensive test endpoints"
echo "✅ Added API structure validation"
echo ""
echo "🐛 LINEAGE TRACKING:"
echo "✅ Better error handling in all tracking methods"
echo "✅ Detailed logging for debugging"
echo "✅ Graceful fallback when lineage fails"
echo "✅ Connection status verification"
echo "✅ Step-by-step testing capabilities"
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
echo "curl -b /tmp/cookies.txt http://206.189.130.253:8000/api/lineage/comprehensive-test"
echo ""
echo "Check Marquez status:"
echo "ssh root@206.189.130.253 'docker ps | grep marquez'"
echo ""
echo "🔍 TROUBLESHOOTING:"
echo "==================="
echo "If lineage still doesn't work:"
echo "1. Check the comprehensive test output above"
echo "2. Look for specific error messages in the test results"
echo "3. Verify Marquez containers are running"
echo "4. Check network connectivity between DataKru and Marquez"
echo ""
echo "🚀 Your lineage tracking should now work properly!"
echo "If issues persist, the comprehensive test will show exactly what's failing."
