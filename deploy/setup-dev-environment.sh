#!/bin/bash

# Setup Dev Environment for DataKru
# This script sets up the dev environment directory, virtual environment, and systemd service

set -e

echo "🚀 Setting up DataKru Dev Environment..."
echo "========================================"

# Configuration
DEV_DIR="/opt/datakru/datakru_dev"
DEV_PORT=8001
DB_NAME="datakru_dev"
DB_USER="datakru_dev_user"
DB_PASSWORD="DataKru2024#Dev"
DATABASE_URL="mysql+pymysql://${DB_USER}:${DB_PASSWORD}@localhost/${DB_NAME}"
MARQUEZ_UI_URL="https://marquez.dev.datakru.com"
MARQUEZ_API_URL="https://api.marquez.dev.datakru.com"

# Create dev directory
echo "📁 Creating dev directory..."
mkdir -p ${DEV_DIR}
cd ${DEV_DIR}

# Clone or initialize git repository
if [ ! -d ".git" ]; then
    echo "📥 Initializing git repository..."
    git init
    git remote add origin https://github.com/DataKru/datakru.git || true
    echo "ℹ️  Note: You'll need to set up the remote and branch manually"
else
    echo "✅ Git repository already exists"
fi

# Create virtual environment
if [ ! -d "venv" ]; then
    echo "🐍 Creating Python virtual environment..."
    python3 -m venv venv
else
    echo "✅ Virtual environment already exists"
fi

# Activate virtual environment and install dependencies
echo "📦 Installing Python dependencies..."
source venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt || {
    echo "⚠️  requirements.txt not found. Installing basic dependencies..."
    pip install fastapi uvicorn sqlalchemy pymysql python-dotenv jinja2 python-multipart
}

# Create necessary directories
echo "📁 Creating necessary directories..."
mkdir -p uploads static/reports config logs

# Create .env file for dev environment
echo "📝 Creating .env file for dev environment..."
cat > .env << EOF
# Dev Environment Configuration
ENVIRONMENT=development
DATABASE_URL=${DATABASE_URL}
SECRET_KEY=dev-secret-key-change-in-production
DEBUG=True
PORT=${DEV_PORT}
MARQUEZ_UI_URL=${MARQUEZ_UI_URL}
MARQUEZ_API_URL=${MARQUEZ_API_URL}
EOF

# Initialize database
echo "🗄️  Initializing dev database..."
export DATABASE_URL=${DATABASE_URL}
python3 init_db.py --create-db || {
    echo "⚠️  Database initialization failed. Make sure the database exists."
    echo "   Run: bash deploy/setup-dev-database.sh"
}

# Create systemd service for dev
echo "⚙️  Creating systemd service for dev environment..."
cat > /etc/systemd/system/datakru-dev.service << EOF
[Unit]
Description=DataKru FastAPI Application (Dev Environment)
After=network.target mysql.service

[Service]
Type=simple
User=root
WorkingDirectory=${DEV_DIR}
Environment=PATH=${DEV_DIR}/venv/bin
Environment=DATABASE_URL=${DATABASE_URL}
Environment=ENVIRONMENT=development
Environment=MARQUEZ_UI_URL=${MARQUEZ_UI_URL}
Environment=MARQUEZ_API_URL=${MARQUEZ_API_URL}
ExecStart=${DEV_DIR}/venv/bin/python -m uvicorn app.main:app --host 0.0.0.0 --port ${DEV_PORT}
Restart=always
RestartSec=10
StandardOutput=journal
StandardError=journal

[Install]
WantedBy=multi-user.target
EOF

# Reload systemd and enable service
systemctl daemon-reload
systemctl enable datakru-dev

echo ""
echo "✅ Dev environment setup completed!"
echo ""
echo "📝 Dev Environment Details:"
echo "   Directory: ${DEV_DIR}"
echo "   Port: ${DEV_PORT}"
echo "   Database: ${DB_NAME}"
echo "   Service: datakru-dev"
echo ""
echo "🚀 To start the dev service:"
echo "   systemctl start datakru-dev"
echo ""
echo "📊 To check status:"
echo "   systemctl status datakru-dev"
echo ""
echo "📋 To view logs:"
echo "   journalctl -u datakru-dev -f"

