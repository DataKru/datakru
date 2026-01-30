# 🚀 Complete Guide: Deploy Testing Platform to dev.datakru.com

This guide will help you deploy everything to `dev.datakru.com` step by step.

---

## 📋 Prerequisites Checklist

Before starting, make sure:
- [ ] You have SSH access to server (`206.189.130.253`)
- [ ] You have GitHub Personal Access Token (for 2FA)
- [ ] DNS A record for `dev.datakru.com` is set (or will set after)

---

## 🎯 Step-by-Step Deployment

### Step 1: Local - Commit and Push All Changes

```bash
cd /Users/iamaditya010/Documents/Code/dataengineeringapp

# Check status
git status

# Switch to dev branch
git checkout dev

# Add all changes (including Testing Platform, fixes, etc.)
git add .

# Commit
git commit -m "Add Testing Platform: complete implementation with models, schemas, validators, executor, API, UI, and dev environment setup"

# Push to dev branch
git push origin dev
```

---

### Step 2: Server - Setup Dev Environment (First Time Only)

**If dev environment doesn't exist yet:**

```bash
# SSH to server
ssh root@206.189.130.253

# Copy setup scripts (if not already there)
# From local machine:
# scp deploy/setup-dev-*.sh deploy/setup-dev-complete.sh root@206.189.130.253:/tmp/

# On server - make scripts executable
chmod +x /tmp/setup-dev-*.sh

# Run complete setup
bash /tmp/setup-dev-complete.sh
# You'll be prompted for MySQL root password
```

**If dev environment already exists, skip to Step 3.**

---

### Step 3: Server - Clone/Update Repository

```bash
# SSH to server
ssh root@206.189.130.253

# Navigate to parent directory
cd /opt/datakru

# If datakru_dev doesn't exist, clone it
if [ ! -d "datakru_dev" ]; then
    # Configure git credential helper (for 2FA)
    git config --global credential.helper store
    
    # Clone repository (will prompt for username and PAT)
    git clone -b dev https://github.com/DataKru/datakru.git datakru_dev
    # Username: iamaditya00010
    # Password: <your Personal Access Token>
else
    # If exists, just update it
    cd datakru_dev
    git pull origin dev
fi
```

---

### Step 4: Server - Install Dependencies

```bash
# Still on server
cd /opt/datakru/datakru_dev

# Create virtual environment (if not exists)
if [ ! -d "venv" ]; then
    python3 -m venv venv
fi

# Activate virtual environment
source venv/bin/activate

# Upgrade pip
pip install --upgrade pip

# Install dependencies (this will use updated requirements.txt)
pip install -r requirements.txt

# If you get ydata-profiling error, fix it:
# pip install "ydata-profiling>=4.17.0"
# Then: pip install -r requirements.txt
```

---

### Step 5: Server - Create Necessary Directories

```bash
# Still on server
cd /opt/datakru/datakru_dev

# Create directories
mkdir -p uploads static/reports config logs
```

---

### Step 6: Server - Setup Environment File

```bash
# Still on server
cd /opt/datakru/datakru_dev

# Check if .env exists
if [ ! -f ".env" ]; then
    # Create .env file
    cat > .env << EOF
ENVIRONMENT=development
DATABASE_URL=mysql+pymysql://datakru_dev_user:DataKru2024#Dev@localhost/datakru_dev
SECRET_KEY=dev-secret-key-change-in-production
DEBUG=True
PORT=8001
GA_MEASUREMENT_ID=G-ME2H3EWKWC
EOF
else
    echo ".env file already exists"
fi

# Verify .env file
cat .env
```

---

### Step 7: Server - Run Database Migrations

```bash
# Still on server
cd /opt/datakru/datakru_dev
source venv/bin/activate

# Run Testing Platform migration
python migrations/create_testing_tables.py

# You should see:
# ✅ Successfully created testing platform tables!
```

---

### Step 8: Server - Setup Systemd Service

```bash
# Still on server
cd /opt/datakru/datakru_dev

# Create systemd service file
cat > /etc/systemd/system/datakru-dev.service << 'EOF'
[Unit]
Description=DataKru FastAPI Application (Dev Environment)
After=network.target mysql.service

[Service]
Type=simple
User=root
WorkingDirectory=/opt/datakru/datakru_dev
Environment=PATH=/opt/datakru/datakru_dev/venv/bin
EnvironmentFile=/opt/datakru/datakru_dev/.env
ExecStart=/opt/datakru/datakru_dev/venv/bin/python -m uvicorn app.main:app --host 0.0.0.0 --port 8001
Restart=always
RestartSec=10
StandardOutput=journal
StandardError=journal

[Install]
WantedBy=multi-user.target
EOF

# Reload systemd
systemctl daemon-reload

# Enable service
systemctl enable datakru-dev

# Start service
systemctl start datakru-dev

# Wait a moment
sleep 5

# Check status
systemctl status datakru-dev
```

---

### Step 9: Server - Setup Nginx (If Not Already Done)

```bash
# Still on server

# Create Nginx config
cat > /etc/nginx/sites-available/dev.datakru.com << 'EOF'
server {
    listen 80;
    server_name dev.datakru.com;

    # Large file uploads
    client_max_body_size 200M;
    client_body_timeout 300s;
    client_header_timeout 300s;

    # Proxy to DataKru FastAPI application (dev)
    location / {
        proxy_pass http://127.0.0.1:8001;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        
        # WebSocket support
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection "upgrade";
        
        # Timeouts
        proxy_connect_timeout 60s;
        proxy_send_timeout 60s;
        proxy_read_timeout 60s;
    }

    # Static files
    location /static/ {
        proxy_pass http://127.0.0.1:8001/static/;
        expires 1y;
        add_header Cache-Control "public, immutable";
    }

    # Health check endpoint
    location /health {
        proxy_pass http://127.0.0.1:8001/health;
        access_log off;
    }
}
EOF

# Enable site
ln -sf /etc/nginx/sites-available/dev.datakru.com /etc/nginx/sites-enabled/

# Test Nginx config
nginx -t

# Reload Nginx
systemctl reload nginx
```

---

### Step 10: Configure DNS (If Not Already Done)

Add A record in Hostinger DNS:

1. Go to your DNS management
2. Add new A record:
   - **Type:** A
   - **Name:** dev
   - **Value:** 206.189.130.253
   - **TTL:** 3600
3. Save and wait 5-10 minutes for propagation

---

### Step 11: Verify Deployment

```bash
# Test health endpoint
curl http://206.189.130.253:8001/health
# Should return: {"status":"healthy"}

# Test via domain (after DNS)
curl http://dev.datakru.com/health

# Check service logs
journalctl -u datakru-dev -n 50

# Check if port is listening
netstat -tulpn | grep 8001
```

---

### Step 12: Access Testing Platform

Open in browser:
- **Direct IP:** `http://206.189.130.253:8001/tools/testing`
- **Domain:** `http://dev.datakru.com/tools/testing` (after DNS)

---

## 🔄 Future Updates (Quick Deploy)

After initial setup, to deploy updates:

```bash
cd /Users/iamaditya010/Documents/Code/dataengineeringapp

# Check status
git status

# Add and commit
git add .
git commit -m "Your update message"

# Push to dev
git push origin dev

# Deploy to server
ssh root@206.189.130.253 << 'EOF'
cd /opt/datakru/datakru_dev
git pull origin dev
source venv/bin/activate
pip install -r requirements.txt
python migrations/create_testing_tables.py
rm -rf app/__pycache__ app/routers/__pycache__ app/services/__pycache__ app/models/__pycache__ app/schemas/__pycache__
systemctl restart datakru-dev
sleep 5
systemctl status datakru-dev
EOF
```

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

### Git Authentication Issues
```bash
# Configure credential helper
git config --global credential.helper store

# Then clone/pull will prompt for credentials
# Username: iamaditya00010
# Password: <your Personal Access Token>
```

---

## ✅ Checklist

After deployment, verify:

- [ ] Service is running: `systemctl status datakru-dev`
- [ ] Health endpoint works: `curl http://206.189.130.253:8001/health`
- [ ] Can access UI: `http://dev.datakru.com/tools/testing`
- [ ] Database tables created: `python migrations/create_testing_tables.py` (should say "already exists")
- [ ] No errors in logs: `journalctl -u datakru-dev -n 50`
- [ ] Can create test suite via UI
- [ ] Can run tests and see results

---

**You're all set! 🎉**

The Testing Platform is now deployed at `dev.datakru.com/tools/testing`
