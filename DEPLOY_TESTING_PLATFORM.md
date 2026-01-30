# 🚀 Deploy Testing Platform to Dev Environment

## 🎯 Recommended Approach: `dev.datakru.com`

**Why this is best:**
- ✅ Completely separate from production (`datakru.com`)
- ✅ Separate database (`datakru_dev`)
- ✅ Separate port (8001) - won't interfere with production (8000)
- ✅ Already has setup scripts ready
- ✅ Easy to test without affecting production users

## 📋 Deployment Steps

### Step 1: Fix Local Error First (Optional but Recommended)

The current error is a FastAPI/Pydantic compatibility issue. Fix it locally first:

```bash
cd /Users/iamaditya010/Documents/Code/dataengineeringapp
source venv/bin/activate
pip install --upgrade fastapi
```

### Step 2: Commit and Push to Dev Branch

```bash
cd /Users/iamaditya010/Documents/Code/dataengineeringapp

# Check status
git status

# Switch to dev branch (or create it)
git checkout dev
# OR if it doesn't exist:
# git checkout -b dev

# Add all changes
git add .

# Commit
git commit -m "Add Testing Platform: models, schemas, validators, executor, API, UI"

# Push to dev branch
git push origin dev
```

### Step 3: Deploy to Dev Environment on Server

**Option A: If dev environment already exists**

```bash
# SSH to server
ssh root@206.189.130.253

# Navigate to dev environment
cd /opt/datakru/datakru_dev

# Pull latest changes from dev branch
git checkout dev
git pull origin dev

# Install/update dependencies
source venv/bin/activate
pip install -r requirements.txt

# Run database migration for Testing Platform
python migrations/create_testing_tables.py

# Clear Python cache
rm -rf app/__pycache__ app/routers/__pycache__ app/services/__pycache__ app/models/__pycache__

# Restart the dev service
sudo systemctl restart datakru-dev

# Wait a few seconds
sleep 5

# Check service status
sudo systemctl status datakru-dev
```

**Option B: If dev environment doesn't exist yet**

```bash
# On your local machine, copy setup scripts
cd /Users/iamaditya010/Documents/Code/dataengineeringapp
scp -r deploy/setup-dev-*.sh deploy/setup-dev-complete.sh root@206.189.130.253:/tmp/

# SSH to server
ssh root@206.189.130.253

# Run complete setup
cd /tmp
chmod +x setup-dev-*.sh setup-dev-complete.sh
bash setup-dev-complete.sh

# Then follow Option A steps above
```

### Step 4: Configure DNS (If Not Already Done)

Add A record in your DNS provider (Hostinger):

```
Type: A
Name: dev
Value: 206.189.130.253
TTL: 3600
```

### Step 5: Access Testing Platform

Once deployed, access at:
- **Dev Environment**: `http://dev.datakru.com/tools/testing`
- **Or directly**: `http://206.189.130.253:8001/tools/testing`

---

## 🔄 Quick Deployment Script

Create this script for easy future deployments:

```bash
# Save as: deploy-testing-platform.sh
#!/bin/bash

cd /Users/iamaditya010/Documents/Code/dataengineeringapp

# Check status
git status

# Add and commit if needed
git add .
git commit -m "Update Testing Platform"

# Push to dev branch
git push origin dev

# Deploy to server
ssh root@206.189.130.253 << 'EOF'
cd /opt/datakru/datakru_dev
git pull origin dev
source venv/bin/activate
pip install -r requirements.txt
python migrations/create_testing_tables.py
rm -rf app/__pycache__ app/routers/__pycache__ app/services/__pycache__ app/models/__pycache__
sudo systemctl restart datakru-dev
sleep 5
sudo systemctl status datakru-dev
EOF

echo "✅ Deployment complete! Visit: http://dev.datakru.com/tools/testing"
```

Make it executable:
```bash
chmod +x deploy-testing-platform.sh
```

---

## 🐳 Alternative: Docker/Kubernetes Deployment

If you prefer containerized deployment:

### Docker Approach

```bash
# Build image
docker build -t datakru-testing:latest .

# Run container
docker run -d \
  --name datakru-testing \
  -p 8002:8000 \
  -e DATABASE_URL="mysql+pymysql://user:pass@host/datakru_dev" \
  datakru-testing:latest

# Access at: http://206.189.130.253:8002/tools/testing
```

### Kubernetes Approach

```bash
# Apply Kubernetes manifests
kubectl apply -f k8s/

# Access via ingress
# http://dev.datakru.com/tools/testing
```

---

## 📊 Comparison: Path vs Subdomain

| Approach | Pros | Cons |
|----------|------|------|
| **dev.datakru.com** ✅ | • Complete isolation<br>• Separate database<br>• No production risk<br>• Easy to test | • Requires DNS setup<br>• Need separate service |
| **datakru.com/tests/** | • No DNS needed<br>• Same domain | • Risk to production<br>• Same database<br>• Harder to isolate |
| **Docker/K8s** | • Full isolation<br>• Easy scaling<br>• Modern approach | • More complex setup<br>• Requires K8s cluster |

**Recommendation: Use `dev.datakru.com`** - Best balance of safety and simplicity.

---

## ✅ Verification Checklist

After deployment, verify:

- [ ] Service is running: `systemctl status datakru-dev`
- [ ] Can access: `http://dev.datakru.com/tools/testing`
- [ ] Database tables created: `python migrations/create_testing_tables.py` (should say "already exists" or "created")
- [ ] No errors in logs: `journalctl -u datakru-dev -n 50`
- [ ] Can create test suite via UI
- [ ] Can run tests and see results

---

## 🆘 Troubleshooting

### Service Won't Start
```bash
# Check logs
journalctl -u datakru-dev -n 100

# Check if port is in use
netstat -tulpn | grep 8001

# Test manually
cd /opt/datakru/datakru_dev
source venv/bin/activate
python -m uvicorn app.main:app --host 0.0.0.0 --port 8001
```

### Database Migration Fails
```bash
# Check database connection
mysql -u datakru_dev_user -p datakru_dev

# Verify .env file
cat /opt/datakru/datakru_dev/.env | grep DATABASE_URL
```

### Nginx Not Routing
```bash
# Test Nginx config
nginx -t

# Check Nginx logs
tail -f /var/log/nginx/error.log

# Reload Nginx
systemctl reload nginx
```

---

**Ready to deploy! 🚀**
