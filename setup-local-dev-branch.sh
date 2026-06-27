#!/bin/bash

# Setup Local Dev Branch
# This script helps you set up the dev branch locally

set -e

echo "🌿 Setting up Local Dev Branch..."
echo "==================================="

BRANCH="dev"

# Check if we're in a git repository
if [ ! -d ".git" ]; then
    echo "❌ Not a git repository. Please run this from the project root."
    exit 1
fi

# Check if dev branch already exists
if git show-ref --verify --quiet refs/heads/${BRANCH}; then
    echo "✅ Dev branch already exists locally"
    read -p "Do you want to switch to it? (y/n) " -n 1 -r
    echo
    if [[ $REPLY =~ ^[Yy]$ ]]; then
        git checkout ${BRANCH}
        echo "✅ Switched to dev branch"
    fi
else
    echo "📝 Creating dev branch..."
    
    # Check if remote dev branch exists
    if git ls-remote --heads origin ${BRANCH} | grep -q ${BRANCH}; then
        echo "✅ Remote dev branch exists. Creating local tracking branch..."
        git checkout -b ${BRANCH} origin/${BRANCH}
    else
        echo "📝 Creating new dev branch from current branch..."
        CURRENT_BRANCH=$(git branch --show-current)
        git checkout -b ${BRANCH}
        echo "✅ Created dev branch from ${CURRENT_BRANCH}"
        echo ""
        echo "💡 To push the dev branch to remote:"
        echo "   git push -u origin ${BRANCH}"
    fi
fi

echo ""
echo "✅ Local dev branch setup completed!"
echo ""
echo "📝 Current branch: $(git branch --show-current)"
echo ""
echo "🚀 Next steps:"
echo "   1. Make your changes"
echo "   2. Commit: git add . && git commit -m 'Your message'"
echo "   3. Push: git push origin dev"
echo "   4. Deploy prod: see docs/DEPLOY_RELEASE_CHECKLIST.md"

