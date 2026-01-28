# 🚀 Testing Platform Deployment Commands

## Recommended: Deploy to `dev.datakru.com`

This keeps production safe and gives you a dedicated testing environment.

---

## Step 1: Local - Commit and Push

```bash
cd /Users/iamaditya010/Documents/Code/dataengineeringapp

# Check status
git status

# Switch to dev branch (create if doesn't exist)
git checkout dev || git checkout -b dev

# Add all changes
git add .

# Commit
git commit -m "Add Testing Platform: complete implementation with models, schemas, validators, executor, API, and UI"

# Push to dev branch
git push origin dev
```

---

## Step 2: Server - Deploy to Dev Environment

### Option A: If dev environment already exists

```bash
# SSH to server
ssh root@206.189.130.253

# Navigate to dev environment
cd /opt/datakru/datakru_dev

# Pull latest changes from dev branch
git pull origin dev

# Activate virtual environment and update dependencies
source venv/bin/activate
pip install -r requirements.txt

# Run database migration for Testing Platform
python migrations/create_testing_tables.py

# Clear Python cache to ensure fresh code loads
rm -rf app/__pycache__ app/routers/__pycache__ app/services/__pycache__ app/models/__pycache__ app/schemas/__pycache__

# Restart the datakru-dev service
sudo systemctl restart datakru-dev

# Wait a few seconds for the service to start
sleep 5

# Check if the service is running
sudo systemctl status datakru-dev
```

### Option B: If dev environment doesn't exist - First Time Setup

```bash
# On local machine - copy setup scripts
cd /Users/iamaditya010/Documents/Code/dataengineeringapp
scp -r deploy/setup-dev-*.sh deploy/setup-dev-complete.sh root@206.189.130.253:/tmp/

# SSH to server
ssh root@206.189.130.253

# Run complete dev environment setup
cd /tmp
chmod +x setup-dev-*.sh setup-dev-complete.sh
bash setup-dev-complete.sh

# Then navigate to dev environment and deploy
cd /opt/datakru/datakru_dev
git pull origin dev
source venv/bin/activate
pip install -r requirements.txt
python migrations/create_testing_tables.py
rm -rf app/__pycache__ app/routers/__pycache__ app/services/__pycache__ app/models/__pycache__ app/schemas/__pycache__
sudo systemctl restart datakru-dev
sleep 5
sudo systemctl status datakru-dev
```

---

## Step 3: Verify Deployment

```bash
# Check service logs
ssh root@206.189.130.253 'journalctl -u datakru-dev -n 50'

# Test endpoint
curl http://dev.datakru.com/health
# OR if DNS not set up yet:
curl http://206.189.130.253:8001/health
```

---

## Access Testing Platform

Once deployed:
- **Dev URL**: `http://dev.datakru.com/tools/testing`
- **Direct IP**: `http://206.189.130.253:8001/tools/testing`

---

## Quick One-Liner Deployment (After First Setup)

```bash
cd /Users/iamaditya010/Documents/Code/dataengineeringapp && \
git add . && \
git commit -m "Update Testing Platform" && \
git push origin dev && \
ssh root@206.189.130.253 'cd /opt/datakru/datakru_dev && git pull origin dev && source venv/bin/activate && pip install -r requirements.txt && python migrations/create_testing_tables.py && rm -rf app/__pycache__ app/routers/__pycache__ app/services/__pycache__ app/models/__pycache__ app/schemas/__pycache__ && sudo systemctl restart datakru-dev && sleep 5 && sudo systemctl status datakru-dev'
```

---

## Alternative: Deploy to Production (NOT RECOMMENDED for Testing)

If you really want to deploy to production (risky for testing new features):

```bash
cd /Users/iamaditya010/Documents/Code/dataengineeringapp

# Check status
git status

# Add and commit if needed
git add .
git commit -m "Add Testing Platform: complete implementation"

# Push to main/master branch
git push origin main  # or master

# SSH to server
ssh root@206.189.130.253

# Navigate to production directory
cd /opt/datakru/datakru

# Pull the latest changes from main branch
git pull origin main

# Clear Python cache to ensure fresh code loads
rm -rf app/__pycache__ app/routers/__pycache__ app/services/__pycache__ app/models/__pycache__ app/schemas/__pycache__

# Run database migration
python migrations/create_testing_tables.py

# Restart the DataKru service
sudo systemctl restart datakru

# Wait a few seconds for the service to start
sleep 5

# Check if the service is running
sudo systemctl status datakru
```

**⚠️ WARNING**: Only do this if you're confident the Testing Platform is stable. Use `dev.datakru.com` instead!

---

## DNS Setup (If Not Already Done)

Add A record in Hostinger DNS:

```
Type: A
Name: dev
Value: 206.189.130.253
TTL: 3600
```

This makes `dev.datakru.com` point to your server.

---

## Troubleshooting

### Service won't start
```bash
ssh root@206.189.130.253 'journalctl -u datakru-dev -n 100'
```

### Port conflict
```bash
ssh root@206.189.130.253 'netstat -tulpn | grep 8001'
```

### Database issues
```bash
ssh root@206.189.130.253 'mysql -u datakru_dev_user -p datakru_dev'
```

---

**Recommended: Use `dev.datakru.com` for safe testing! 🎯**
