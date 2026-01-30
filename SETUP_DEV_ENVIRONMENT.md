# 🚀 Complete Guide: Setup Dev Environment (dev.datakru.com)

This guide will help you set up a complete dev environment at `dev.datakru.com` for testing the Testing Platform without affecting production.

---

## 📋 Prerequisites

- ✅ Access to your server at `206.189.130.253`
- ✅ SSH access with root privileges
- ✅ MySQL installed and running
- ✅ Nginx installed
- ✅ Git repository access

---

## 🎯 Step-by-Step Setup

### Step 1: Prepare Local Repository (Create Dev Branch)

```bash
cd /Users/iamaditya010/Documents/Code/dataengineeringapp

# Check current branch
git branch

# Create and switch to dev branch (if it doesn't exist)
git checkout -b dev

# Or if it exists, just switch to it
git checkout dev

# Push dev branch to remote (first time only)
git push -u origin dev
```

---

### Step 2: Copy Setup Scripts to Server

```bash
# From your local machine
cd /Users/iamaditya010/Documents/Code/dataengineeringapp

# Copy all dev setup scripts to server
scp deploy/setup-dev-*.sh deploy/setup-dev-complete.sh root@206.189.130.253:/tmp/

# Verify files were copied
ssh root@206.189.130.253 'ls -la /tmp/setup-dev-*.sh'
```

You should see:
- `/tmp/setup-dev-complete.sh`
- `/tmp/setup-dev-database.sh`
- `/tmp/setup-dev-environment.sh`
- `/tmp/setup-dev-git-branch.sh`
- `/tmp/setup-dev-nginx.sh`

---

### Step 3: Run Complete Setup on Server

**Option A: Automated Complete Setup (Recommended)**

```bash
# SSH to server
ssh root@206.189.130.253

# Make scripts executable
chmod +x /tmp/setup-dev-*.sh /tmp/setup-dev-complete.sh

# Run the complete setup (this does everything)
bash /tmp/setup-dev-complete.sh
```

This will automatically:
1. ✅ Create dev database (`datakru_dev`)
2. ✅ Set up dev environment directory (`/opt/datakru/datakru_dev`)
3. ✅ Configure Nginx for `dev.datakru.com`
4. ✅ Set up git branch and deployment scripts
5. ✅ Start the dev service

**Option B: Manual Step-by-Step Setup**

If you prefer to run each step separately:

```bash
# SSH to server
ssh root@206.189.130.253

# Make scripts executable
chmod +x /tmp/setup-dev-*.sh

# Step 3a: Setup Database
bash /tmp/setup-dev-database.sh
# You'll be prompted for MySQL root password

# Step 3b: Setup Environment
bash /tmp/setup-dev-environment.sh

# Step 3c: Setup Nginx
bash /tmp/setup-dev-nginx.sh

# Step 3d: Setup Git Branch
bash /tmp/setup-dev-git-branch.sh
```

---

### Step 4: Clone Repository to Dev Directory

The setup script may have initialized git, but we need to make sure it's connected to your repo:

```bash
# SSH to server
ssh root@206.189.130.253

# Navigate to dev directory
cd /opt/datakru/datakru_dev

# Check if git is initialized
ls -la .git

# If .git doesn't exist or is empty, clone your repo:
# (Remove existing directory first if needed)
cd /opt/datakru
rm -rf datakru_dev  # Only if you want to start fresh
git clone -b dev https://github.com/DataKru/datakru.git datakru_dev

# OR if git already exists, set remote:
cd /opt/datakru/datakru_dev
git remote remove origin 2>/dev/null || true
git remote add origin https://github.com/DataKru/datakru.git
git fetch origin
git checkout dev || git checkout -b dev
git branch --set-upstream-to=origin/dev dev
```

---

### Step 5: Install Dependencies and Setup Environment

```bash
# SSH to server
ssh root@206.189.130.253

cd /opt/datakru/datakru_dev

# Create virtual environment (if not exists)
python3 -m venv venv

# Activate virtual environment
source venv/bin/activate

# Install dependencies
pip install --upgrade pip
pip install -r requirements.txt

# Create necessary directories
mkdir -p uploads static/reports config logs

# Verify .env file exists
cat .env
```

The `.env` file should contain:
```env
ENVIRONMENT=development
DATABASE_URL=mysql+pymysql://datakru_dev_user:DataKru2024#Dev@localhost/datakru_dev
SECRET_KEY=dev-secret-key-change-in-production
DEBUG=True
PORT=8001
```

---

### Step 6: Run Database Migrations

```bash
# SSH to server
ssh root@206.189.130.253

cd /opt/datakru/datakru_dev
source venv/bin/activate

# Run Testing Platform migration
python migrations/create_testing_tables.py

# You should see:
# ✅ Successfully created testing platform tables!
```

---

### Step 7: Start Dev Service

```bash
# SSH to server
ssh root@206.189.130.253

# Start the dev service
systemctl start datakru-dev

# Enable it to start on boot
systemctl enable datakru-dev

# Check status
systemctl status datakru-dev

# View logs (if needed)
journalctl -u datakru-dev -f
```

---

### Step 8: Configure DNS (Important!)

Add an A record in your DNS provider (Hostinger):

1. Log in to Hostinger DNS management
2. Add new A record:
   ```
   Type: A
   Name: dev
   Value: 206.189.130.253
   TTL: 3600
   ```
3. Save and wait a few minutes for DNS propagation

**Test DNS:**
```bash
# From your local machine
ping dev.datakru.com
# Should resolve to 206.189.130.253
```

---

### Step 9: Verify Everything Works

```bash
# Test health endpoint
curl http://dev.datakru.com/health
# OR if DNS not ready yet:
curl http://206.189.130.253:8001/health

# Should return: {"status":"healthy"}
```

**Access Testing Platform:**
- Open browser: `http://dev.datakru.com/tools/testing`
- Or directly: `http://206.189.130.253:8001/tools/testing`

---

## 🔄 Deploy Testing Platform to Dev

Now that dev environment is set up, deploy your Testing Platform:

### Step 1: Commit and Push to Dev Branch

```bash
cd /Users/iamaditya010/Documents/Code/dataengineeringapp

# Check status
git status

# Switch to dev branch
git checkout dev

# Add all changes
git add .

# Commit
git commit -m "Add Testing Platform: complete implementation"

# Push to dev branch
git push origin dev
```

### Step 2: Deploy to Dev Server

```bash
# SSH to server
ssh root@206.189.130.253

# Navigate to dev directory
cd /opt/datakru/datakru_dev

# Pull latest changes
git checkout dev
git pull origin dev

# Activate virtual environment
source venv/bin/activate

# Update dependencies
pip install -r requirements.txt

# Run migrations
python migrations/create_testing_tables.py

# Clear cache
rm -rf app/__pycache__ app/routers/__pycache__ app/services/__pycache__ app/models/__pycache__ app/schemas/__pycache__

# Restart service
systemctl restart datakru-dev

# Wait a moment
sleep 5

# Check status
systemctl status datakru-dev
```

**OR use the auto-deployment script:**

```bash
ssh root@206.189.130.253 'bash /opt/datakru/datakru_dev/deploy-dev.sh'
```

---

## ✅ Verification Checklist

After setup, verify:

- [ ] Dev database exists: `mysql -u datakru_dev_user -p datakru_dev`
- [ ] Dev directory exists: `ls -la /opt/datakru/datakru_dev`
- [ ] Service is running: `systemctl status datakru-dev`
- [ ] Port 8001 is listening: `netstat -tulpn | grep 8001`
- [ ] Nginx config is valid: `nginx -t`
- [ ] Health endpoint works: `curl http://206.189.130.253:8001/health`
- [ ] Can access UI: `http://dev.datakru.com/tools/testing` (after DNS)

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

### Database Connection Issues

```bash
# Verify database exists
mysql -u root -p -e "SHOW DATABASES LIKE 'datakru_dev';"

# Test connection
mysql -u datakru_dev_user -p datakru_dev
# Password: DataKru2024#Dev

# Check .env file
cat /opt/datakru/datakru_dev/.env | grep DATABASE_URL
```

### Nginx Issues

```bash
# Test config
nginx -t

# Check logs
tail -f /var/log/nginx/error.log

# Reload
systemctl reload nginx
```

### Git Issues

```bash
cd /opt/datakru/datakru_dev
git remote -v
git branch -a
git fetch origin
git checkout dev
```

---

## 📊 Environment Summary

| Item | Production | Dev |
|------|-----------|-----|
| **Domain** | datakru.com | dev.datakru.com |
| **Port** | 8000 | 8001 |
| **Directory** | /opt/datakru/datakru | /opt/datakru/datakru_dev |
| **Database** | datakru | datakru_dev |
| **Service** | datakru | datakru-dev |
| **Branch** | main/master | dev |
| **Debug** | False | True |

---

## 🎉 You're All Set!

Your dev environment is now ready! You can:

1. ✅ Test new features safely
2. ✅ Deploy Testing Platform
3. ✅ Make changes without affecting production
4. ✅ Use `dev.datakru.com` for all testing

**Next:** Deploy your Testing Platform using the commands in `DEPLOY_COMMANDS.md`

---

## 📝 Quick Reference Commands

```bash
# Check dev service status
ssh root@206.189.130.253 'systemctl status datakru-dev'

# View dev logs
ssh root@206.189.130.253 'journalctl -u datakru-dev -f'

# Restart dev service
ssh root@206.189.130.253 'systemctl restart datakru-dev'

# Deploy to dev
ssh root@206.189.130.253 'bash /opt/datakru/datakru_dev/deploy-dev.sh'
```

---

**Happy Developing! 🚀**
