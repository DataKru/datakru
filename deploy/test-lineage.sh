#!/bin/bash

# Test Lineage Tracking Step by Step
# This script helps debug lineage tracking issues

echo "🧪 TESTING LINEAGE TRACKING STEP BY STEP..."
echo "============================================"

# Server details
SERVER="root@206.189.130.253"
DATAKRU_DIR="/opt/datakru/datakru"

echo "🔍 STEP 1: Check Marquez Status..."
echo "----------------------------------"

# Check if Marquez containers are running
echo "Checking Marquez containers..."
ssh $SERVER "docker ps | grep marquez"

echo ""
echo "Checking Marquez API..."
ssh $SERVER "curl -s http://localhost:5000/api/v1/namespaces | jq '.'"

echo ""
echo "🔍 STEP 2: Check DataKru Logs for Lineage Activity..."
echo "-----------------------------------------------------"

# Check recent logs for lineage activity
echo "Recent DataKru logs (last 50 lines):"
ssh $SERVER "journalctl -u datakru -n 50 --no-pager"

echo ""
echo "🔍 STEP 3: Test Lineage API with Authentication..."
echo "-------------------------------------------------"

# Create a test session and test lineage API
echo "Testing lineage API with proper authentication..."
ssh $SERVER "curl -s -X POST http://localhost:8000/api/auth/login \
  -H 'Content-Type: application/x-www-form-urlencoded' \
  -d 'username=admin&password=admin123' \
  -c /tmp/cookies.txt"

echo ""
echo "Testing lineage test-connection with cookies..."
ssh $SERVER "curl -s -b /tmp/cookies.txt http://localhost:8000/api/lineage/test-connection | jq '.'"

echo ""
echo "🔍 STEP 4: Check for Lineage Tracking in Recent Activity..."
echo "-----------------------------------------------------------"

# Check recent activity endpoint
echo "Testing recent activity endpoint..."
ssh $SERVER "curl -s -b /tmp/cookies.txt http://localhost:8000/api/lineage/recent-activity | jq '.'"

echo ""
echo "🔍 STEP 5: Manual Lineage Test..."
echo "---------------------------------"

# Test lineage tracking manually
echo "Testing manual lineage tracking..."
ssh $SERVER "cd $DATAKRU_DIR && python3 -c \"
from app.utils.marquez_client import DataKruLineageTracker
import logging

# Enable debug logging
logging.basicConfig(level=logging.INFO)

try:
    print('Initializing lineage tracker...')
    tracker = DataKruLineageTracker()
    print('Lineage tracker initialized successfully')
    
    print('Testing connection...')
    response = tracker.client._make_request('GET', 'namespaces')
    print(f'Connection test result: {response}')
    
    print('Testing dataset creation...')
    result = tracker.client.create_dataset(
        namespace='datakru',
        dataset_name='test_dataset',
        description='Test dataset for debugging'
    )
    print(f'Dataset creation result: {result}')
    
except Exception as e:
    print(f'Error: {e}')
    import traceback
    traceback.print_exc()
\""

echo ""
echo "🎯 DIAGNOSIS COMPLETE!"
echo "======================"
echo ""
echo "📋 NEXT STEPS:"
echo "=============="
echo "1. If Marquez containers are not running, start them:"
echo "   ssh $SERVER 'cd $DATAKRU_DIR && docker-compose up -d'"
echo ""
echo "2. If lineage tracking is failing, check the manual test output above"
echo ""
echo "3. Upload a file through DataKru and check logs:"
echo "   ssh $SERVER 'journalctl -u datakru -f'"
echo ""
echo "4. Check Marquez UI for new datasets:"
echo "   http://206.189.130.253:3000"
