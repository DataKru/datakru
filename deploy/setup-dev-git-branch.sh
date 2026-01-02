#!/bin/bash

# Setup Git Branch and Auto-Sync for Dev Environment
# This script sets up the dev branch and creates a deployment hook

set -e

echo "🌿 Setting up Git Branch and Auto-Sync for Dev..."
echo "================================================="

DEV_DIR="/opt/datakru/datakru_dev"
BRANCH_NAME="dev"

cd ${DEV_DIR}

# Check if git repository exists
if [ ! -d ".git" ]; then
    echo "❌ Git repository not found. Please run setup-dev-environment.sh first"
    exit 1
fi

# Create or checkout dev branch
echo "🌿 Setting up dev branch..."
if git show-ref --verify --quiet refs/heads/${BRANCH_NAME}; then
    echo "✅ Dev branch already exists. Checking out..."
    git checkout ${BRANCH_NAME}
else
    echo "📝 Creating new dev branch..."
    git checkout -b ${BRANCH_NAME}
fi

# Set up remote tracking (if remote exists)
if git remote get-url origin &>/dev/null; then
    echo "🔗 Setting up remote tracking..."
    git branch --set-upstream-to=origin/${BRANCH_NAME} ${BRANCH_NAME} 2>/dev/null || {
        echo "ℹ️  Remote branch doesn't exist yet. You can push with:"
        echo "   git push -u origin ${BRANCH_NAME}"
    }
fi

# Create post-receive hook for auto-deployment (if using git server)
# For local development, we'll use a different approach

# Create deployment script that can be triggered manually or via webhook
echo "📝 Creating auto-deployment script..."
cat > ${DEV_DIR}/deploy-dev.sh << 'DEPLOY_EOF'
#!/bin/bash

# Auto-deployment script for dev environment
# This script pulls the latest code from dev branch and restarts the service

set -e

DEV_DIR="/opt/datakru/datakru_dev"
SERVICE_NAME="datakru-dev"

echo "🚀 Deploying to dev environment..."
cd ${DEV_DIR}

# Pull latest changes from dev branch
echo "📥 Pulling latest changes from dev branch..."
git fetch origin dev || git fetch origin
git checkout dev
git pull origin dev || git pull

# Activate virtual environment and install/update dependencies
echo "📦 Updating dependencies..."
source venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt

# Run database migrations (if any)
echo "🗄️  Running database migrations..."
export DATABASE_URL=$(grep DATABASE_URL .env | cut -d '=' -f2-)
python3 init_db.py --create-db || true

# Restart the service
echo "🔄 Restarting dev service..."
systemctl restart ${SERVICE_NAME}

# Wait a moment for service to start
sleep 3

# Check service status
if systemctl is-active --quiet ${SERVICE_NAME}; then
    echo "✅ Dev service is running"
    echo "🌐 Dev environment updated successfully!"
else
    echo "❌ Dev service failed to start. Check logs:"
    echo "   journalctl -u ${SERVICE_NAME} -n 50"
    exit 1
fi
DEPLOY_EOF

chmod +x ${DEV_DIR}/deploy-dev.sh

# Create a simple webhook receiver script (optional, for GitHub/GitLab webhooks)
echo "📝 Creating webhook receiver script..."
cat > ${DEV_DIR}/webhook-receiver.sh << 'WEBHOOK_EOF'
#!/bin/bash

# Simple webhook receiver for auto-deployment
# This can be called by GitHub/GitLab webhooks

DEV_DIR="/opt/datakru/datakru_dev"
BRANCH="dev"

# Read the payload (if provided)
if [ -n "$1" ]; then
    PAYLOAD="$1"
    # Check if the push is to dev branch
    if echo "$PAYLOAD" | grep -q "\"ref\":\"refs/heads/${BRANCH}\""; then
        echo "✅ Push detected to ${BRANCH} branch. Triggering deployment..."
        bash ${DEV_DIR}/deploy-dev.sh
    else
        echo "ℹ️  Push detected but not to ${BRANCH} branch. Skipping."
    fi
else
    # No payload, just deploy
    echo "🚀 Triggering deployment..."
    bash ${DEV_DIR}/deploy-dev.sh
fi
WEBHOOK_EOF

chmod +x ${DEV_DIR}/webhook-receiver.sh

echo ""
echo "✅ Git branch and auto-sync setup completed!"
echo ""
echo "📝 Git Setup:"
echo "   Branch: ${BRANCH_NAME}"
echo "   Directory: ${DEV_DIR}"
echo ""
echo "🚀 Manual Deployment:"
echo "   cd ${DEV_DIR}"
echo "   git checkout dev"
echo "   git pull origin dev"
echo "   bash deploy-dev.sh"
echo ""
echo "🔄 Auto-Deployment Script:"
echo "   ${DEV_DIR}/deploy-dev.sh"
echo ""
echo "📋 To set up GitHub/GitLab webhook:"
echo "   1. Go to your repository settings"
echo "   2. Add webhook URL: http://dev.datakru.com/webhook (if you set up a route)"
echo "   3. Or use: ssh root@206.189.130.253 'bash ${DEV_DIR}/webhook-receiver.sh'"
echo ""
echo "💡 For local development workflow:"
echo "   1. Make changes locally"
echo "   2. Commit and push to dev branch:"
echo "      git checkout dev"
echo "      git add ."
echo "      git commit -m 'Your message'"
echo "      git push origin dev"
echo "   3. SSH to server and run: bash ${DEV_DIR}/deploy-dev.sh"

