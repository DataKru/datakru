#!/bin/bash

# Fix DataKru Deployment Script
# This script copies missing files and fixes database issues

echo "🔧 Fixing DataKru deployment..."

# Set variables
DROPLET_IP="139.59.52.229"
REMOTE_PATH="/opt/datakru/datakru"

echo "📁 Copying missing routers directory..."
# Copy the entire app directory structure
scp -r ./app root@${DROPLET_IP}:${REMOTE_PATH}/

echo "📁 Copying templates..."
# Copy templates directory
scp -r ./templates root@${DROPLET_IP}:${REMOTE_PATH}/

echo "📁 Copying static files..."
# Copy static files
scp -r ./static root@${DROPLET_IP}:${REMOTE_PATH}/

echo "📁 Copying config directory..."
# Copy config directory
scp -r ./config root@${DROPLET_IP}:${REMOTE_PATH}/

echo "📄 Copying main files..."
# Copy main files
scp main.py root@${DROPLET_IP}:${REMOTE_PATH}/
scp init_db.py root@${DROPLET_IP}:${REMOTE_PATH}/
scp requirements.txt root@${DROPLET_IP}:${REMOTE_PATH}/

echo "🔧 Setting up database connection..."
# SSH and fix database issues
ssh root@${DROPLET_IP} << 'EOF'
cd /opt/datakru/datakru

# Set the correct DATABASE_URL
export DATABASE_URL="mysql+pymysql://datakru_user:DataKru2024#@localhost/datakru"

# Test MySQL connection
mysql -u datakru_user -p datakru -e "SELECT 1;" <<< "DataKru2024#"

if [ $? -eq 0 ]; then
    echo "✅ MySQL connection successful"
    
    # Initialize database
    source ../venv/bin/activate
    DATABASE_URL="mysql+pymysql://datakru_user:DataKru2024#@localhost/datakru" python init_db.py
    
    # Update systemd service with correct environment
    cat > /etc/systemd/system/datakru.service << 'SERVICE_EOF'
[Unit]
Description=DataKru FastAPI Application
After=network.target mysql.service

[Service]
Type=simple
User=root
WorkingDirectory=/opt/datakru/datakru
Environment=PATH=/opt/datakru/venv/bin
Environment=DATABASE_URL=mysql+pymysql://datakru_user:DataKru2024#@localhost/datakru
ExecStart=/opt/datakru/venv/bin/python -m uvicorn app.main:app --host 0.0.0.0 --port 8000
Restart=always
RestartSec=10

[Install]
WantedBy=multi-user.target
SERVICE_EOF

    # Reload systemd and restart service
    systemctl daemon-reload
    systemctl restart datakru
    systemctl status datakru
    
    echo "✅ Database and service updated successfully"
else
    echo "❌ MySQL connection failed"
    exit 1
fi
EOF

echo "🎉 Deployment fix completed!"
echo "🌐 Your app should now be accessible at: https://datakru.com"
echo "🔐 Registration and login should now work properly" 