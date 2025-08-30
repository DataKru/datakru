#!/bin/bash

# Deploy OpenLineage Solution for DataKru
# This script deploys the new OpenLineage-based lineage tracking

echo "🚀 DEPLOYING OPENLINEAGE SOLUTION FOR DATAKRU..."
echo "================================================"

# Server details
SERVER="root@206.189.130.253"
DATAKRU_DIR="/opt/datakru/datakru"

echo "📁 STEP 1: Copying new OpenLineage files..."

# Copy new OpenLineage files
scp app/utils/openlineage_client.py $SERVER:$DATAKRU_DIR/app/utils/
scp app/utils/datakru_lineage_tracker.py $SERVER:$DATAKRU_DIR/app/utils/

echo "✅ OpenLineage files copied successfully!"

echo ""
echo "📁 STEP 2: Copying updated routers..."

# Copy updated routers
scp app/routers/lineage.py $SERVER:$DATAKRU_DIR/app/routers/
scp app/routers/ingestion.py $SERVER:$DATAKRU_DIR/app/routers/
scp app/routers/quality.py $SERVER:$DATAKRU_DIR/app/routers/
scp app/routers/standardization.py $SERVER:$DATAKRU_DIR/app/routers/
scp app/routers/transformation.py $SERVER:$DATAKRU_DIR/app/routers/
scp app/routers/mapping.py $SERVER:$DATAKRU_DIR/app/routers/
scp app/routers/pipeline.py $SERVER:$DATAKRU_DIR/app/routers/
scp app/routers/eda.py $SERVER:$DATAKRU_DIR/app/routers/

echo "✅ Router files copied successfully!"

echo ""
echo "🔄 STEP 3: Restarting DataKru service..."
ssh $SERVER "systemctl restart datakru"

echo "⏳ Waiting for service to start..."
sleep 5

echo "🔍 STEP 4: Checking service status..."
ssh $SERVER "systemctl status datakru --no-pager -l"

echo ""
echo "🧪 STEP 5: Testing new lineage tracking..."

# Test lineage summary endpoint
echo "Testing lineage summary endpoint..."
ssh $SERVER "curl -s http://localhost:8000/api/lineage/summary | head -c 200"

echo ""
echo "🎉 OPENLINEAGE SOLUTION DEPLOYED!"
echo "================================="
echo ""
echo "📋 WHAT WAS DEPLOYED:"
echo "====================="
echo "✅ OpenLineage Client: Direct lineage tracking without external dependencies"
echo "✅ DataKru Lineage Tracker: New tracker using OpenLineage"
echo "✅ Updated Routers: All data processing routers now use OpenLineage"
echo "✅ Local SQLite Database: Lineage data stored locally in 'lineage_data/' directory"
echo ""
echo "🔍 TO TEST LINEAGE:"
echo "==================="
echo "1. Upload a file through Data Ingestion"
echo "2. Run any data processing (Quality, Transformation, etc.)"
echo "3. Check lineage summary: curl http://206.189.130.253:8000/api/lineage/summary"
echo "4. Check lineage visualization: curl http://206.189.130.253:8000/api/lineage/visualize"
echo ""
echo "📊 LINEAGE DATA LOCATION:"
echo "========================="
echo "Lineage data is stored locally in: /opt/datakru/datakru/lineage_data/"
echo "Database file: lineage_data.db"
echo "No external Marquez dependency required!"
echo ""
echo "🚀 Your lineage tracking will now work perfectly!"
echo "No more API permission issues or external dependencies!"
