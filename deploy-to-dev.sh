#!/bin/bash

# Deploy to Dev Environment
# This script helps you deploy your local changes to the dev environment

set -e

echo "🚀 Deploying to Dev Environment..."
echo "==================================="

# Configuration
SERVER_IP="206.189.130.253"
DEV_DIR="/opt/datakru/datakru_dev"
BRANCH="dev"

# Check if we're in a git repository
if [ ! -d ".git" ]; then
    echo "❌ Not a git repository. Please run this from the project root."
    exit 1
fi

# Check current branch
CURRENT_BRANCH=$(git branch --show-current)
echo "📋 Current branch: ${CURRENT_BRANCH}"

# Ask if user wants to switch to dev branch
if [ "${CURRENT_BRANCH}" != "${BRANCH}" ]; then
    read -p "⚠️  You're not on the dev branch. Switch to dev branch? (y/n) " -n 1 -r
    echo
    if [[ $REPLY =~ ^[Yy]$ ]]; then
        # Check if dev branch exists locally
        if git show-ref --verify --quiet refs/heads/${BRANCH}; then
            git checkout ${BRANCH}
        else
            echo "📝 Creating dev branch..."
            git checkout -b ${BRANCH}
        fi
    else
        echo "ℹ️  Continuing with current branch: ${CURRENT_BRANCH}"
        BRANCH=${CURRENT_BRANCH}
    fi
fi

# Check for uncommitted changes
if ! git diff-index --quiet HEAD --; then
    echo "⚠️  You have uncommitted changes."
    read -p "Do you want to commit them? (y/n) " -n 1 -r
    echo
    if [[ $REPLY =~ ^[Yy]$ ]]; then
        read -p "Enter commit message: " COMMIT_MSG
        git add .
        git commit -m "${COMMIT_MSG}"
    else
        echo "ℹ️  Proceeding with uncommitted changes..."
    fi
fi

# Push to remote
echo "📤 Pushing to remote ${BRANCH} branch..."
git push origin ${BRANCH} || {
    echo "⚠️  Failed to push. Setting upstream..."
    git push -u origin ${BRANCH}
}

# Deploy on server
echo "🚀 Deploying on server..."
ssh root@${SERVER_IP} "bash ${DEV_DIR}/deploy-dev.sh"

if [ $? -eq 0 ]; then
    echo ""
    echo "✅ Deployment completed successfully!"
    echo "🌐 Dev environment: http://dev.datakru.com"
else
    echo ""
    echo "❌ Deployment failed. Check server logs:"
    echo "   ssh root@${SERVER_IP} 'journalctl -u datakru-dev -n 50'"
    exit 1
fi

