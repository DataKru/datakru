#!/bin/bash

# Debug Lineage Tracking Issues
# This script helps identify why lineage tracking is not working

echo "🔍 DEBUGGING LINEAGE TRACKING ISSUES..."
echo "======================================="

# Server details
SERVER="root@206.189.130.253"
DATAKRU_DIR="/opt/datakru/datakru"

echo "📁 Copying manual test script..."
scp test_marquez_manual.py $SERVER:$DATAKRU_DIR/

echo ""
echo "🔍 STEP 1: Check if lineage tracking is being called..."
echo "========================================================"

echo "Checking recent DataKru logs for lineage activity..."
ssh $SERVER "journalctl -u datakru -n 100 --no-pager | grep -i lineage"

echo ""
echo "🔍 STEP 2: Check if lineage tracking is working during data processing..."
echo "======================================================================="

echo "Checking logs for data processing operations..."
ssh $SERVER "journalctl -u datakru -n 100 --no-pager | grep -E '(upload|ingestion|quality|transformation)'"

echo ""
echo "🔍 STEP 3: Run manual Marquez test..."
echo "====================================="

echo "Running manual Marquez test to verify functionality..."
ssh $SERVER "cd $DATAKRU_DIR && python3 test_marquez_manual.py"

echo ""
echo "🔍 STEP 4: Check Marquez API directly..."
echo "========================================"

echo "Checking Marquez namespaces..."
ssh $SERVER "curl -s http://localhost:5000/api/v1/namespaces | jq '.'"

echo ""
echo "Checking for datakru namespace..."
ssh $SERVER "curl -s http://localhost:5000/api/v1/namespaces/datakru 2>/dev/null || echo 'datakru namespace not found'"

echo ""
echo "🔍 STEP 5: Test lineage tracking manually..."
echo "============================================"

echo "Testing lineage tracking with Python..."
ssh $SERVER "cd $DATAKRU_DIR && python3 -c \"
from app.utils.marquez_client import DataKruLineageTracker
import logging
logging.basicConfig(level=logging.INFO)

try:
    print('Testing lineage tracker...')
    tracker = DataKruLineageTracker()
    print('Success! Lineage tracker initialized.')
    
    print('Testing data ingestion tracking...')
    run_id = tracker.track_data_ingestion(
        file_name='test_debug.csv',
        file_path='/tmp/test_debug.csv',
        file_size=1024,
        columns=['col1', 'col2'],
        row_count=50,
        user_id='debug_user'
    )
    print(f'Ingestion tracking run_id: {run_id}')
    
    print('Completing ingestion tracking...')
    tracker.complete_data_ingestion(
        file_name='test_debug.csv',
        user_id='debug_user',
        run_id=run_id,
        processed_columns=['col1', 'col2'],
        processed_row_count=50
    )
    print('Ingestion tracking completed successfully!')
    
except Exception as e:
    print(f'Error: {e}')
    import traceback
    traceback.print_exc()
\""

echo ""
echo "🔍 STEP 6: Verify data was created in Marquez..."
echo "================================================"

echo "Checking if datakru namespace was created..."
ssh $SERVER "curl -s http://localhost:5000/api/v1/namespaces/datakru 2>/dev/null | jq '.' || echo 'datakru namespace still not found'"

echo ""
echo "Checking for datasets in datakru namespace..."
ssh $SERVER "curl -s http://localhost:5000/api/v1/namespaces/datakru/datasets 2>/dev/null | jq '.' || echo 'No datasets found'"

echo ""
echo "🎯 DIAGNOSIS COMPLETE!"
echo "======================"
echo ""
echo "📋 NEXT STEPS:"
echo "=============="
echo "1. Check the manual test output above"
echo "2. Look for specific error messages"
echo "3. Check if datakru namespace was created"
echo "4. Check Marquez UI for new data"
echo ""
echo "🔍 COMMON ISSUES:"
echo "================="
echo "❌ Marquez API endpoints incorrect"
echo "❌ Authentication/authorization issues"
echo "❌ Data format mismatches"
echo "❌ Network connectivity problems"
echo "❌ Marquez configuration issues"
echo ""
echo "🚀 If manual test works, the issue is in the DataKru integration!"
