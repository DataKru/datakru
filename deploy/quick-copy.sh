#!/bin/bash

# Quick Copy Script - Copy Fixed Lineage Files
# This script copies the fixed lineage files to your server

echo "📁 QUICK COPY - FIXED LINEAGE FILES"
echo "===================================="

# Server details
SERVER="root@206.189.130.253"
DATAKRU_DIR="/opt/datakru/datakru"

echo "🔑 Copying fixed lineage files to server..."
echo "Server: $SERVER"
echo "Directory: $DATAKRU_DIR"
echo ""

echo "📋 Copying marquez_client.py..."
scp app/utils/marquez_client.py $SERVER:$DATAKRU_DIR/app/utils/

echo "📋 Copying lineage.py..."
scp app/routers/lineage.py $SERVER:$DATAKRU_DIR/app/routers/

echo ""
echo "✅ Files copied successfully!"
echo ""
echo "📋 NEXT STEPS:"
echo "=============="
echo "1. SSH into your server:"
echo "   ssh root@206.189.130.253"
echo ""
echo "2. Restart DataKru service:"
echo "   systemctl restart datakru"
echo ""
echo "3. Test lineage:"
echo "   cd /opt/datakru/datakru"
echo "   python3 -c \"from app.utils.marquez_client import DataKruLineageTracker; tracker = DataKruLineageTracker(); print('Success!')\""
echo ""
echo "🚀 Your lineage should now work!"
