#!/bin/bash

# Marquez Setup Script for DataKru
# This script sets up Marquez for data lineage tracking

set -e

echo "🚀 Setting up Marquez for DataKru Data Lineage..."

# Update system
echo "📦 Updating system packages..."
apt update -y

# Install Docker if not installed
if ! command -v docker &> /dev/null; then
    echo "🐳 Installing Docker..."
    curl -fsSL https://get.docker.com -o get-docker.sh
    sh get-docker.sh
    usermod -aG docker $USER
    rm get-docker.sh
fi

# Install Docker Compose if not installed
if ! command -v docker-compose &> /dev/null; then
    echo "🐳 Installing Docker Compose..."
    curl -L "https://github.com/docker/compose/releases/download/v2.20.0/docker-compose-$(uname -s)-$(uname -m)" -o /usr/local/bin/docker-compose
    chmod +x /usr/local/bin/docker-compose
fi

# Create Marquez directory
echo "📁 Creating Marquez directory..."
mkdir -p /opt/marquez
cd /opt/marquez

# Write explicit Marquez config
cat > config.yml << 'EOF'
server:
  applicationConnectors:
    - type: http
      port: ${MARQUEZ_PORT:-5000}
  adminConnectors:
    - type: http
      port: 5001

db:
  driverClass: org.postgresql.Driver
  url: jdbc:postgresql://${MARQUEZ_DB_HOST:-marquez-db}:${MARQUEZ_DB_PORT:-5432}/${MARQUEZ_DB_NAME:-marquez}
  user: ${MARQUEZ_DB_USER:-marquez}
  password: ${MARQUEZ_DB_PASSWORD:-marquez}
EOF

# Create docker-compose.yml for Marquez
echo "📝 Creating Marquez docker-compose.yml..."
cat > docker-compose.yml << 'EOF'
version: '3.8'

services:
  # Marquez PostgreSQL Database
  marquez-db:
    image: postgres:13
    container_name: marquez-db
    environment:
      POSTGRES_DB: marquez
      POSTGRES_USER: marquez
      POSTGRES_PASSWORD: marquez
    ports:
      - "5432:5432"
    volumes:
      - marquez-db-data:/var/lib/postgresql/data
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U marquez -d marquez"]
      interval: 5s
      timeout: 3s
      retries: 30
    networks:
      - marquez-network

  # Marquez API Server
  marquez:
    image: marquezproject/marquez:latest
    container_name: marquez-api
    environment:
      MARQUEZ_HOST: 0.0.0.0
      MARQUEZ_PORT: 5000
      MARQUEZ_DB_HOST: marquez-db
      MARQUEZ_DB_PORT: 5432
      MARQUEZ_DB_NAME: marquez
      MARQUEZ_DB_USER: marquez
      MARQUEZ_DB_PASSWORD: marquez
      MARQUEZ_CONFIG: /usr/src/app/config.yml
    volumes:
      - ./config.yml:/usr/src/app/config.yml:ro
    ports:
      - "5000:5000"
    depends_on:
      marquez-db:
        condition: service_healthy
    networks:
      - marquez-network
    restart: unless-stopped

  # Marquez Web UI
  marquez-web:
    image: marquezproject/marquez-web:latest
    container_name: marquez-web
    environment:
      WEB_PORT: 3000
      MARQUEZ_HOST: marquez
      MARQUEZ_PORT: 5000
      MARQUEZ_API_URL: http://marquez:5000
    ports:
      - "3000:3000"
    depends_on:
      - marquez
    networks:
      - marquez-network
    restart: unless-stopped

volumes:
  marquez-db-data:

networks:
  marquez-network:
    driver: bridge
EOF

# Start Marquez services
echo "🚀 Starting Marquez services..."
docker-compose up -d

# Wait for services to be ready
echo "⏳ Waiting for Marquez services to be ready..."
sleep 30

# Check if services are running
echo "🔍 Checking Marquez services status..."
docker-compose ps

# Test Marquez API
echo "🧪 Testing Marquez API..."
if curl -f http://localhost:5000/api/v1/namespaces; then
    echo "✅ Marquez API is running successfully!"
else
    echo "❌ Marquez API test failed. Check logs with: docker-compose logs marquez"
fi

# Test Marquez Web UI
echo "🧪 Testing Marquez Web UI..."
if curl -f http://localhost:3000; then
    echo "✅ Marquez Web UI is running successfully!"
else
    echo "❌ Marquez Web UI test failed. Check logs with: docker-compose logs marquez-web"
fi

# Create systemd service for Marquez
echo "🔧 Creating systemd service for Marquez..."
cat > /etc/systemd/system/marquez.service << 'EOF'
[Unit]
Description=Marquez Data Lineage Services
After=docker.service
Requires=docker.service

[Service]
Type=oneshot
RemainAfterExit=yes
WorkingDirectory=/opt/marquez
ExecStart=/usr/local/bin/docker-compose up -d
ExecStop=/usr/local/bin/docker-compose down
TimeoutStartSec=0

[Install]
WantedBy=multi-user.target
EOF

# Enable and start Marquez service
systemctl daemon-reload
systemctl enable marquez.service
systemctl start marquez.service

echo "✅ Marquez setup completed!"
echo ""
echo "📋 Marquez Services:"
echo "   - API Server: http://localhost:5000"
echo "   - Web UI: http://localhost:3000"
echo "   - Database: localhost:5432"
echo ""
echo "🔧 Management Commands:"
echo "   - Start: systemctl start marquez"
echo "   - Stop: systemctl stop marquez"
echo "   - Status: systemctl status marquez"
echo "   - Logs: docker-compose logs -f"
echo ""
echo "🌐 Access URLs:"
echo "   - Marquez UI: http://$(curl -s ifconfig.me):3000"
echo "   - Marquez API: http://$(curl -s ifconfig.me):5000" 