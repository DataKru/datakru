# 🚀 DataKru Dev Environment Setup Guide

This guide will help you set up a complete development environment at `dev.datakru.com` with:
- Separate database (`datakru_dev`)
- Git branch (`dev`) with auto-sync
- Separate systemd service running on port 8001
- Nginx configuration for `dev.datakru.com`

## 📋 Prerequisites

- Ubuntu server with root access
- MySQL installed and running
- Nginx installed
- Git installed
- Python 3.x installed
- Access to the server at `206.189.130.253`

## 🎯 Quick Setup (Automated)

Run the complete setup script on your server:

```bash
# On your local machine, copy the scripts to the server
cd /Users/iamaditya010/Documents/Code/dataengineeringapp
scp -r deploy/setup-dev-*.sh deploy/setup-dev-complete.sh root@206.189.130.253:/tmp/

# SSH to the server and run the complete setup
ssh root@206.189.130.253
cd /tmp
chmod +x setup-dev-*.sh setup-dev-complete.sh
bash setup-dev-complete.sh
```

## 📝 Manual Setup (Step by Step)

### Step 1: Setup Dev Database

```bash
# On the server
bash /tmp/setup-dev-database.sh
```

This creates:
- Database: `datakru_dev`
- User: `datakru_dev_user`
- Password: `DataKru2024#Dev`

### Step 2: Setup Dev Environment

```bash
# On the server
bash /tmp/setup-dev-environment.sh
```

This creates:
- Directory: `/opt/datakru/datakru_dev`
- Virtual environment
- Systemd service: `datakru-dev` (port 8001)
- Environment file: `.env`

### Step 3: Setup Nginx

```bash
# On the server
bash /tmp/setup-dev-nginx.sh
```

This creates:
- Nginx config: `/etc/nginx/sites-available/dev.datakru.com`
- Enables the site

### Step 4: Setup Git Branch

```bash
# On the server
bash /tmp/setup-dev-git-branch.sh
```

This:
- Creates/checks out `dev` branch
- Sets up auto-deployment script
- Creates webhook receiver (optional)

## 🌐 DNS Configuration

Add an A record in your DNS provider (Hostinger):

```
Type: A
Name: dev
Value: 206.189.130.253
TTL: 3600
```

This will make `dev.datakru.com` point to your server.

## 🔐 HTTPS Setup (Optional)

After DNS is configured, set up HTTPS:

```bash
ssh root@206.189.130.253
certbot --nginx -d dev.datakru.com
```

## 🔄 Development Workflow

### Local Development

1. **Create/Checkout Dev Branch:**
   ```bash
   cd /Users/iamaditya010/Documents/Code/dataengineeringapp
   git checkout dev
   # Or create it: git checkout -b dev
   ```

2. **Make Changes:**
   ```bash
   # Make your code changes
   git add .
   git commit -m "Your commit message"
   ```

3. **Push to Dev Branch:**
   ```bash
   git push origin dev
   ```

### Deploy to Dev Environment

**Option 1: Manual Deployment (SSH)**
```bash
ssh root@206.189.130.253 'bash /opt/datakru/datakru_dev/deploy-dev.sh'
```

**Option 2: Automated Deployment (Webhook)**

Set up a GitHub/GitLab webhook that calls:
```
POST http://dev.datakru.com/webhook
```

Or create a simple webhook endpoint in your FastAPI app that calls the deployment script.

**Option 3: Direct SSH and Deploy**
```bash
ssh root@206.189.130.253
cd /opt/datakru/datakru_dev
git checkout dev
git pull origin dev
bash deploy-dev.sh
```

## 📊 Service Management

### Check Service Status
```bash
ssh root@206.189.130.253 'systemctl status datakru-dev'
```

### View Logs
```bash
ssh root@206.189.130.253 'journalctl -u datakru-dev -f'
```

### Restart Service
```bash
ssh root@206.189.130.253 'systemctl restart datakru-dev'
```

### Stop Service
```bash
ssh root@206.189.130.253 'systemctl stop datakru-dev'
```

## 🔍 Troubleshooting

### Service Not Starting

1. Check service status:
   ```bash
   systemctl status datakru-dev
   ```

2. Check logs:
   ```bash
   journalctl -u datakru-dev -n 50
   ```

3. Check if port is in use:
   ```bash
   netstat -tulpn | grep 8001
   ```

### Database Connection Issues

1. Verify database exists:
   ```bash
   mysql -u root -p -e "SHOW DATABASES LIKE 'datakru_dev';"
   ```

2. Test connection:
   ```bash
   mysql -u datakru_dev_user -p datakru_dev
   # Password: DataKru2024#Dev
   ```

3. Check .env file:
   ```bash
   cat /opt/datakru/datakru_dev/.env
   ```

### Nginx Issues

1. Test Nginx config:
   ```bash
   nginx -t
   ```

2. Check Nginx logs:
   ```bash
   tail -f /var/log/nginx/error.log
   ```

3. Reload Nginx:
   ```bash
   systemctl reload nginx
   ```

## 📁 Directory Structure

```
/opt/datakru/
├── datakru/              # Production environment
│   ├── app/
│   ├── templates/
│   ├── static/
│   ├── venv/
│   └── .env
└── datakru_dev/          # Development environment
    ├── app/
    ├── templates/
    ├── static/
    ├── venv/
    ├── .env
    └── deploy-dev.sh     # Auto-deployment script
```

## 🔐 Environment Variables

Dev environment uses separate `.env` file:

```env
ENVIRONMENT=development
DATABASE_URL=mysql+pymysql://datakru_dev_user:DataKru2024#Dev@localhost/datakru_dev
SECRET_KEY=dev-secret-key-change-in-production
DEBUG=True
PORT=8001
```

## 🎯 Key Differences: Production vs Dev

| Feature | Production | Dev |
|---------|-----------|-----|
| Domain | datakru.com | dev.datakru.com |
| Port | 8000 | 8001 |
| Database | datakru | datakru_dev |
| Directory | /opt/datakru/datakru | /opt/datakru/datakru_dev |
| Service | datakru | datakru-dev |
| Branch | main/master | dev |
| Debug | False | True |

## 🚀 Next Steps

1. ✅ Set up DNS for `dev.datakru.com`
2. ✅ (Optional) Set up HTTPS
3. ✅ Push your code to `dev` branch
4. ✅ Deploy to dev environment
5. ✅ Test at `http://dev.datakru.com` (or `https://dev.datakru.com`)

## 📞 Support

If you encounter any issues:
1. Check the logs: `journalctl -u datakru-dev -f`
2. Verify database connection
3. Check Nginx configuration
4. Ensure DNS is properly configured

---

**Happy Developing! 🎉**

