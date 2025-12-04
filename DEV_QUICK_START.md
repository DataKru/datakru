# 🚀 Dev Environment - Quick Start Guide

## 📋 One-Command Setup (On Server)

```bash
# Copy scripts to server
cd /Users/iamaditya010/Documents/Code/dataengineeringapp
scp -r deploy/setup-dev-*.sh deploy/setup-dev-complete.sh root@206.189.130.253:/tmp/

# SSH and run complete setup
ssh root@206.189.130.253 'cd /tmp && chmod +x setup-dev-*.sh && bash setup-dev-complete.sh'
```

## 🌿 Local Setup (Your Machine)

### 1. Create/Setup Dev Branch
```bash
cd /Users/iamaditya010/Documents/Code/dataengineeringapp
bash setup-local-dev-branch.sh
```

### 2. Make Changes and Deploy
```bash
# Make your code changes
git add .
git commit -m "Your changes"
bash deploy-to-dev.sh
```

## 🔄 Daily Workflow

### Option 1: Automated (Recommended)
```bash
# 1. Switch to dev branch
git checkout dev

# 2. Make changes, commit, push
git add .
git commit -m "Feature: Add new functionality"
git push origin dev

# 3. Deploy to dev
bash deploy-to-dev.sh
```

### Option 2: Manual SSH
```bash
# 1. Push to dev branch
git push origin dev

# 2. SSH and deploy
ssh root@206.189.130.253 'bash /opt/datakru/datakru_dev/deploy-dev.sh'
```

## 📊 Check Dev Environment

```bash
# Check service status
ssh root@206.189.130.253 'systemctl status datakru-dev'

# View logs
ssh root@206.189.130.253 'journalctl -u datakru-dev -f'

# Test the site
curl http://dev.datakru.com/health
```

## 🌐 URLs

- **Dev Environment**: http://dev.datakru.com (or https://dev.datakru.com)
- **Production**: https://datakru.com

## 🔐 Database Info

- **Dev DB**: `datakru_dev`
- **User**: `datakru_dev_user`
- **Password**: `DataKru2024#Dev`
- **Connection**: `mysql+pymysql://datakru_dev_user:DataKru2024#Dev@localhost/datakru_dev`

## 📁 Directories

- **Dev**: `/opt/datakru/datakru_dev`
- **Production**: `/opt/datakru/datakru`

## 🎯 Key Commands

```bash
# Restart dev service
ssh root@206.189.130.253 'systemctl restart datakru-dev'

# View recent logs
ssh root@206.189.130.253 'journalctl -u datakru-dev -n 100'

# Check if service is running
ssh root@206.189.130.253 'systemctl is-active datakru-dev'
```

## 🐛 Troubleshooting

### Service Not Starting
```bash
ssh root@206.189.130.253 'journalctl -u datakru-dev -n 50'
```

### Database Issues
```bash
ssh root@206.189.130.253 'mysql -u datakru_dev_user -p datakru_dev'
# Password: DataKru2024#Dev
```

### Nginx Issues
```bash
ssh root@206.189.130.253 'nginx -t'
ssh root@206.189.130.253 'systemctl reload nginx'
```

---

**For detailed setup, see [DEV_ENVIRONMENT_SETUP.md](./DEV_ENVIRONMENT_SETUP.md)**

