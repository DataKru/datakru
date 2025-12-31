#!/bin/bash
# =============================================================================
# Copy DataKru + Metabase Integration Files to Server
# =============================================================================

SERVER="root@206.189.130.253"
DATAKRU_DIR="/opt/datakru"

echo "=============================================="
echo "Copying files to server..."
echo "=============================================="

# Create directories on server if they don't exist
ssh $SERVER "mkdir -p $DATAKRU_DIR/app/services $DATAKRU_DIR/app/routers $DATAKRU_DIR/deploy"

# Copy service file
echo "Copying metabase_auth_service.py..."
scp app/services/metabase_auth_service.py $SERVER:$DATAKRU_DIR/app/services/

# Copy router file
echo "Copying metabase_integration.py..."
scp app/routers/metabase_integration.py $SERVER:$DATAKRU_DIR/app/routers/

# Copy updated main.py
echo "Copying main.py..."
scp app/main.py $SERVER:$DATAKRU_DIR/app/

# Copy deployment script
echo "Copying deploy-metabase-integration.sh..."
scp deploy/deploy-metabase-integration.sh $SERVER:$DATAKRU_DIR/deploy/

echo ""
echo "✓ All files copied successfully!"
echo ""
echo "Next steps on server:"
echo "  1. Restart DataKru: systemctl restart datakru"
echo "  2. Test API: curl http://localhost:8000/api/metabase/health"
echo ""
