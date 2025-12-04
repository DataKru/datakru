#!/bin/bash

# Complete Dev Environment Setup Script
# This script sets up the entire dev environment in one go

set -e

echo "🚀 DataKru Dev Environment - Complete Setup"
echo "==========================================="
echo ""

# Get the directory where this script is located
SCRIPT_DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )" && pwd )"

# Step 1: Setup Dev Database
echo "📊 Step 1/4: Setting up dev database..."
bash ${SCRIPT_DIR}/setup-dev-database.sh

if [ $? -ne 0 ]; then
    echo "❌ Database setup failed"
    exit 1
fi

echo ""
echo "✅ Database setup completed"
echo ""

# Step 2: Setup Dev Environment
echo "🔧 Step 2/4: Setting up dev environment..."
bash ${SCRIPT_DIR}/setup-dev-environment.sh

if [ $? -ne 0 ]; then
    echo "❌ Environment setup failed"
    exit 1
fi

echo ""
echo "✅ Environment setup completed"
echo ""

# Step 3: Setup Nginx
echo "🌐 Step 3/4: Setting up Nginx..."
bash ${SCRIPT_DIR}/setup-dev-nginx.sh

if [ $? -ne 0 ]; then
    echo "❌ Nginx setup failed"
    exit 1
fi

echo ""
echo "✅ Nginx setup completed"
echo ""

# Step 4: Setup Git Branch
echo "🌿 Step 4/4: Setting up git branch and auto-sync..."
bash ${SCRIPT_DIR}/setup-dev-git-branch.sh

if [ $? -ne 0 ]; then
    echo "❌ Git branch setup failed"
    exit 1
fi

echo ""
echo "✅ Git branch setup completed"
echo ""

# Start the dev service
echo "🚀 Starting dev service..."
systemctl start datakru-dev

# Wait a moment
sleep 3

# Check service status
if systemctl is-active --quiet datakru-dev; then
    echo "✅ Dev service is running"
else
    echo "⚠️  Dev service may not be running. Check status:"
    echo "   systemctl status datakru-dev"
fi

echo ""
echo "🎉 Dev Environment Setup Complete!"
echo "=================================="
echo ""
echo "📝 Summary:"
echo "   Database: datakru_dev"
echo "   Directory: /opt/datakru/datakru_dev"
echo "   Port: 8001"
echo "   Service: datakru-dev"
echo "   Branch: dev"
echo ""
echo "🌐 Next Steps:"
echo "   1. Add DNS A record: dev.datakru.com -> 206.189.130.253"
echo "   2. (Optional) Set up HTTPS:"
echo "      certbot --nginx -d dev.datakru.com"
echo "   3. Push your code to the dev branch:"
echo "      git checkout dev"
echo "      git push origin dev"
echo "   4. Deploy to dev:"
echo "      ssh root@206.189.130.253 'bash /opt/datakru/datakru_dev/deploy-dev.sh'"
echo ""
echo "🔍 Useful Commands:"
echo "   Check service: systemctl status datakru-dev"
echo "   View logs: journalctl -u datakru-dev -f"
echo "   Restart service: systemctl restart datakru-dev"
echo "   Manual deploy: bash /opt/datakru/datakru_dev/deploy-dev.sh"
echo ""

