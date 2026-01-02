#!/bin/bash
# =============================================================================
# Deploy DataKru + Metabase Integration
# =============================================================================
# This script sets up the complete integration between DataKru and Metabase
# Run this on your DigitalOcean server
# =============================================================================

set -e

echo "=============================================="
echo "DataKru + Metabase Integration Deployment"
echo "=============================================="

# Configuration
DATAKRU_DIR="/opt/datakru"
MYSQL_ROOT_PASSWORD="${MYSQL_ROOT_PASSWORD:-}"
METABASE_USER_PASSWORD="DataKru2024#Metabase"

# =============================================================================
# Step 1: Create Integration Databases and Tables
# =============================================================================
echo ""
echo "[1/5] Creating integration databases and tables..."

# Check if SQL file exists
if [ ! -f "/tmp/setup-integration-tables.sql" ]; then
    echo "ERROR: SQL file not found at /tmp/setup-integration-tables.sql"
    echo "Please copy it first: scp deploy/setup-integration-tables.sql root@206.189.130.253:/tmp/"
    exit 1
fi

# Run the SQL script
if [ -n "$MYSQL_ROOT_PASSWORD" ]; then
    mysql -u root -p"$MYSQL_ROOT_PASSWORD" < /tmp/setup-integration-tables.sql
else
    echo "Enter MySQL root password when prompted:"
    mysql -u root -p < /tmp/setup-integration-tables.sql
fi

echo "✓ Databases and tables created"

# =============================================================================
# Step 2: Verify Metabase is running
# =============================================================================
echo ""
echo "[2/5] Verifying Metabase is running..."

METABASE_HEALTH=$(curl -s http://localhost:3001/api/health 2>/dev/null || echo '{"status":"error"}')
if echo "$METABASE_HEALTH" | grep -q '"status":"ok"'; then
    echo "✓ Metabase is healthy"
else
    echo "WARNING: Metabase may not be fully ready: $METABASE_HEALTH"
    echo "Continuing anyway..."
fi

# =============================================================================
# Step 3: Add databases to Metabase
# =============================================================================
echo ""
echo "[3/5] Adding databases to Metabase..."

# Get admin credentials
read -p "Enter Metabase admin email: " ADMIN_EMAIL
read -s -p "Enter Metabase admin password: " ADMIN_PASSWORD
echo ""

# Get session token
SESSION_TOKEN=$(curl -s -X POST "http://localhost:3001/api/session" \
    -H "Content-Type: application/json" \
    -d "{\"username\": \"$ADMIN_EMAIL\", \"password\": \"$ADMIN_PASSWORD\"}" | grep -o '"id":"[^"]*"' | cut -d'"' -f4)

if [ -z "$SESSION_TOKEN" ]; then
    echo "ERROR: Failed to get Metabase session. Check credentials."
    exit 1
fi

echo "✓ Got Metabase admin session"

# Check if databases already exist
EXISTING_DBS=$(curl -s "http://localhost:3001/api/database" \
    -H "X-Metabase-Session: $SESSION_TOKEN" 2>/dev/null || echo '{"data":[]}')

# Add DataKru Analytics database if not exists
if ! echo "$EXISTING_DBS" | grep -q "DataKru Analytics"; then
    echo "  Adding DataKru Analytics database..."
    curl -s -X POST "http://localhost:3001/api/database" \
        -H "Content-Type: application/json" \
        -H "X-Metabase-Session: $SESSION_TOKEN" \
        -d '{
            "name": "DataKru Analytics",
            "engine": "mysql",
            "details": {
                "host": "localhost",
                "port": 3306,
                "dbname": "datakru_analytics",
                "user": "metabase_user",
                "password": "'"$METABASE_USER_PASSWORD"'",
                "ssl": false
            }
        }' > /dev/null
    echo "  ✓ Added DataKru Analytics"
else
    echo "  ✓ DataKru Analytics already exists"
fi

# Add DataKru Main database if not exists
if ! echo "$EXISTING_DBS" | grep -q "DataKru Main"; then
    echo "  Adding DataKru Main database..."
    curl -s -X POST "http://localhost:3001/api/database" \
        -H "Content-Type: application/json" \
        -H "X-Metabase-Session: $SESSION_TOKEN" \
        -d '{
            "name": "DataKru Main",
            "engine": "mysql",
            "details": {
                "host": "localhost",
                "port": 3306,
                "dbname": "datakru",
                "user": "metabase_user",
                "password": "'"$METABASE_USER_PASSWORD"'",
                "ssl": false
            }
        }' > /dev/null
    echo "  ✓ Added DataKru Main"
else
    echo "  ✓ DataKru Main already exists"
fi

# =============================================================================
# Step 4: Update DataKru environment
# =============================================================================
echo ""
echo "[4/5] Updating DataKru environment..."

# Create or update .env file
ENV_FILE="$DATAKRU_DIR/.env"
if [ -f "$ENV_FILE" ]; then
    # Remove old Metabase settings
    grep -v "^METABASE_" "$ENV_FILE" > "$ENV_FILE.tmp" || true
    mv "$ENV_FILE.tmp" "$ENV_FILE"
fi

# Add Metabase settings
cat >> "$ENV_FILE" << EOF
METABASE_URL=http://localhost:3001
METABASE_ADMIN_EMAIL=$ADMIN_EMAIL
METABASE_ADMIN_PASSWORD=$ADMIN_PASSWORD
EOF

echo "✓ Environment updated"

# =============================================================================
# Step 5: Restart DataKru
# =============================================================================
echo ""
echo "[5/5] Restarting DataKru application..."

# Check if running as systemd service
if systemctl is-active --quiet datakru 2>/dev/null; then
    systemctl restart datakru
    echo "✓ DataKru restarted via systemd"
elif [ -f "$DATAKRU_DIR/docker-compose.yml" ]; then
    cd "$DATAKRU_DIR"
    docker-compose restart
    echo "✓ DataKru restarted via docker-compose"
else
    echo "WARNING: Could not auto-restart DataKru. Please restart manually."
fi

# =============================================================================
# Summary
# =============================================================================
echo ""
echo "=============================================="
echo "✓ Integration Deployment Complete!"
echo "=============================================="
echo ""
echo "Created:"
echo "  - datakru_analytics database with sample data"
echo "  - user_activity_log, user_datasets, analysis_results tables"
echo "  - metabase_user_sync table for user linking"
echo ""
echo "Connected to Metabase:"
echo "  - DataKru Analytics (datakru_analytics)"
echo "  - DataKru Main (datakru)"
echo ""
echo "Next steps:"
echo "  1. Open Metabase: http://206.189.130.253:3001"
echo "  2. Go to + New → Question → DataKru Analytics"
echo "  3. Select sample_sales_data table"
echo "  4. Create a visualization!"
echo ""
echo "API endpoints available:"
echo "  - GET  /api/metabase/health"
echo "  - POST /api/metabase/sync-user"
echo "  - POST /api/metabase/login"
echo "  - GET  /api/metabase/redirect"
echo ""
