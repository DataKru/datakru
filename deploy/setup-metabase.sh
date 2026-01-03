#!/bin/bash

# Setup Metabase for DataKru
# This script deploys Metabase using Docker

set -e

echo "🚀 Setting up Metabase for DataKru..."
echo "======================================"

# Configuration
METABASE_DIR="/opt/metabase"
METABASE_PORT=3001
METABASE_DB_USER="metabase_user"
METABASE_DB_PASS="DataKru2024#Metabase"
METABASE_DB_NAME="metabase"

# Check if Docker is installed
if ! command -v docker &> /dev/null; then
    echo "📦 Installing Docker..."
    apt update
    apt install -y docker.io docker-compose
    systemctl start docker
    systemctl enable docker
else
    echo "✅ Docker is already installed"
fi

# Create Metabase directory
echo "📁 Creating Metabase directory..."
mkdir -p ${METABASE_DIR}
cd ${METABASE_DIR}

# Create docker-compose.yml
echo "📝 Creating docker-compose.yml..."
cat > docker-compose.yml << EOF
version: '3.8'

services:
  metabase:
    image: metabase/metabase:latest
    container_name: metabase
    hostname: metabase
    ports:
      - "${METABASE_PORT}:3000"
    environment:
      MB_DB_TYPE: postgres
      MB_DB_DBNAME: ${METABASE_DB_NAME}
      MB_DB_PORT: 5432
      MB_DB_USER: ${METABASE_DB_USER}
      MB_DB_PASS: ${METABASE_DB_PASS}
      MB_DB_HOST: host.docker.internal
      MB_EMOJI_IN_LOGS: true
    volumes:
      - ./data:/metabase-data
    extra_hosts:
      - "host.docker.internal:host-gateway"
    restart: unless-stopped
    healthcheck:
      test: ["CMD", "curl", "-f", "http://localhost:3000/api/health"]
      interval: 30s
      timeout: 10s
      retries: 3
      start_period: 60s
EOF

# Create data directory
mkdir -p ${METABASE_DIR}/data

# Start Metabase
echo "🚀 Starting Metabase..."
docker-compose down 2>/dev/null || true
docker-compose up -d

# Wait for Metabase to be ready
echo "⏳ Waiting for Metabase to start (this may take 1-2 minutes)..."
MAX_WAIT=120
WAIT_TIME=0
while [ $WAIT_TIME -lt $MAX_WAIT ]; do
    if curl -sf http://localhost:${METABASE_PORT}/api/health > /dev/null 2>&1; then
        echo "✅ Metabase is ready!"
        break
    fi
    echo -n "."
    sleep 2
    WAIT_TIME=$((WAIT_TIME + 2))
done

if [ $WAIT_TIME -ge $MAX_WAIT ]; then
    echo ""
    echo "⚠️  Metabase is taking longer than expected to start"
    echo "📋 Check logs with: docker-compose logs -f metabase"
else
    echo ""
    echo "✅ Metabase setup completed successfully!"
    echo ""
    echo "📝 Metabase Details:"
    echo "   URL: http://localhost:${METABASE_PORT}"
    echo "   Admin Setup: http://localhost:${METABASE_PORT}/setup"
    echo "   Data Directory: ${METABASE_DIR}/data"
    echo ""
    echo "📊 Useful Commands:"
    echo "   View logs: cd ${METABASE_DIR} && docker-compose logs -f"
    echo "   Stop: cd ${METABASE_DIR} && docker-compose stop"
    echo "   Start: cd ${METABASE_DIR} && docker-compose start"
    echo "   Restart: cd ${METABASE_DIR} && docker-compose restart"
fi

