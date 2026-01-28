# Fix: Correct Repository URL

## Issue
The repository URL in the setup scripts was incorrect.

## Correct URL
- ✅ **Correct:** `https://github.com/DataKru/datakru.git`
- ❌ **Wrong:** `https://github.com/iamaditya00010ru.git`

## Fixed Commands

### On Server - Clone Repository

```bash
# SSH to server
ssh root@206.189.130.253

# Navigate to parent directory
cd /opt/datakru

# Remove old directory if exists
rm -rf datakru_dev

# Clone with correct URL
git clone -b dev https://github.com/DataKru/datakru.git datakru_dev
```

### If Repository Already Exists

```bash
cd /opt/datakru/datakru_dev

# Fix remote URL
git remote remove origin
git remote add origin https://github.com/DataKru/datakru.git

# Fetch and checkout dev branch
git fetch origin
git checkout dev || git checkout -b dev
git branch --set-upstream-to=origin/dev dev
```

## Updated Files
- ✅ `QUICK_SETUP_DEV.md` - Updated with correct URL
- ✅ `SETUP_DEV_ENVIRONMENT.md` - Updated with correct URL
- ✅ `deploy/setup-dev-environment.sh` - Updated with correct URL
