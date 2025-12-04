# 📋 Dev Environment Setup - Summary

## ✅ What Has Been Created

### 🗄️ Database Scripts
- **`deploy/setup-dev-database.sh`** - Creates `datakru_dev` database and user

### 🔧 Environment Scripts
- **`deploy/setup-dev-environment.sh`** - Sets up dev directory, venv, and systemd service
- **`deploy/setup-dev-nginx.sh`** - Configures Nginx for `dev.datakru.com`
- **`deploy/setup-dev-git-branch.sh`** - Sets up git branch and auto-deployment
- **`deploy/setup-dev-complete.sh`** - Runs all setup scripts in sequence

### 🚀 Deployment Scripts
- **`deploy-to-dev.sh`** - Deploys local changes to dev environment
- **`setup-local-dev-branch.sh`** - Sets up dev branch locally

### 📚 Documentation
- **`DEV_ENVIRONMENT_SETUP.md`** - Complete setup guide
- **`DEV_QUICK_START.md`** - Quick reference guide

## 🎯 Quick Setup Steps

### 1. On Your Server (One Command)
```bash
# Copy scripts to server
cd /Users/iamaditya010/Documents/Code/dataengineeringapp
scp -r deploy/setup-dev-*.sh deploy/setup-dev-complete.sh root@206.189.130.253:/tmp/

# SSH and run complete setup
ssh root@206.189.130.253 'cd /tmp && chmod +x setup-dev-*.sh && bash setup-dev-complete.sh'
```

### 2. On Your Local Machine
```bash
cd /Users/iamaditya010/Documents/Code/dataengineeringapp

# Setup dev branch
bash setup-local-dev-branch.sh

# Make changes, then deploy
bash deploy-to-dev.sh
```

### 3. DNS Configuration
Add A record in Hostinger:
- **Type**: A
- **Name**: dev
- **Value**: 206.189.130.253
- **TTL**: 3600

### 4. (Optional) HTTPS Setup
```bash
ssh root@206.189.130.253
certbot --nginx -d dev.datakru.com
```

## 📊 Environment Details

| Item | Production | Dev |
|------|-----------|-----|
| **Domain** | datakru.com | dev.datakru.com |
| **Port** | 8000 | 8001 |
| **Database** | datakru | datakru_dev |
| **DB User** | datakru_user | datakru_dev_user |
| **Directory** | /opt/datakru/datakru | /opt/datakru/datakru_dev |
| **Service** | datakru | datakru-dev |
| **Branch** | main/master | dev |

## 🔄 Daily Workflow

```bash
# 1. Switch to dev branch
git checkout dev

# 2. Make changes
# ... edit files ...

# 3. Commit and push
git add .
git commit -m "Your changes"
git push origin dev

# 4. Deploy to dev
bash deploy-to-dev.sh
```

## 🎉 What You Get

✅ **Separate Database** - `datakru_dev` with its own user  
✅ **Separate Service** - Runs on port 8001, independent of production  
✅ **Git Branch** - `dev` branch for development work  
✅ **Auto-Deployment** - Script to sync dev branch to dev environment  
✅ **Nginx Config** - Ready for `dev.datakru.com`  
✅ **Isolated Environment** - No impact on production  

## 📝 Next Steps

1. ✅ Run the setup scripts on the server
2. ✅ Set up DNS for `dev.datakru.com`
3. ✅ Create dev branch locally
4. ✅ Test deployment workflow
5. ✅ (Optional) Set up HTTPS

## 🐛 Troubleshooting

See **`DEV_ENVIRONMENT_SETUP.md`** for detailed troubleshooting guide.

---

**Ready to start developing! 🚀**

