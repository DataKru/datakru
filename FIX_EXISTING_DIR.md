# Fix: Directory Already Exists

## Issue
`datakru_dev` directory already exists on server, but we need to update it with latest code.

## Solution

Since you've already pushed code to GitHub, just update the existing directory:

```bash
# On server
cd /opt/datakru/datakru_dev

# Check if it's a git repository
if [ -d ".git" ]; then
    echo "✅ Git repository exists, pulling latest changes..."
    git pull origin dev
else
    echo "⚠️  Not a git repository, removing and cloning fresh..."
    cd /opt/datakru
    rm -rf datakru_dev
    git config --global credential.helper store
    git clone -b dev https://github.com/DataKru/datakru.git datakru_dev
    # When prompted:
    # Username: iamaditya00010
    # Password: <your Personal Access Token>
fi
```

## Quick Fix (Recommended)

```bash
# On server
cd /opt/datakru/datakru_dev

# Pull latest changes
git pull origin dev

# If that fails, remove and clone fresh:
cd /opt/datakru
rm -rf datakru_dev
git config --global credential.helper store
git clone -b dev https://github.com/DataKru/datakru.git datakru_dev
```
