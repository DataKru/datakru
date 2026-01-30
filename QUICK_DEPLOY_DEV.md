# ⚡ Quick Deploy to dev.datakru.com

## 🚀 Complete Deployment Commands

### Step 1: Local - Push to GitHub

```bash
cd /Users/iamaditya010/Documents/Code/dataengineeringapp

# Check status
git status

# Switch to dev branch
git checkout dev

# Add all changes
git add .

# Commit
git commit -m "Deploy Testing Platform to dev environment"

# Push to GitHub
git push origin dev
```

---

### Step 2: Server - Complete Setup

**Copy and paste this entire block:**

```bash
# SSH to server
ssh root@206.189.130.253

# Navigate to parent directory
cd /opt/datakru

# Clone repository (if doesn't exist)
if [ ! -d "datakru_dev" ]; then
    git config --global credential.helper store
    git clone -b dev https://github.com/DataKru/datakru.git datakru_dev
    # When prompted:
    # Username: iamaditya00010
    # Password: <your Personal Access Token>
else
    cd datakru_dev
    git pull origin dev
fi

# Navigate to dev directory
cd /opt/datakru/datakru_dev

# Create virtual environment
python3 -m venv venv

# Activate and install dependencies
source venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt

# Create directories
mkdir -p uploads static/reports config logs

# Create .env file
cat > .env << EOF
ENVIRONMENT=development
DATABASE_URL=mysql+pymysql://datakru_dev_user:DataKru2024#Dev@localhost/datakru_dev
SECRET_KEY=dev-secret-key-change-in-production
DEBUG=True
PORT=8001
GA_MEASUREMENT_ID=G-ME2H3EWKWC
EOF

# Run migrations
python migrations/create_testing_tables.py

# Create systemd service
cat > /etc/systemd/system/datakru-dev.service << 'SERVICE_EOF'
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
SERVICE_EOF

# Setup systemd
systemctl daemon-reload
systemctl enable datakru-dev
systemctl start datakru-dev
sleep 5
systemctl status datakru-dev

# Setup Nginx
cat > /etc/nginx/sites-available/dev.datakru.com << 'NGINX_EOF'
server {
    listen 80;
    server_name dev.datakru.com;
    client_max_body_size 200M;
    
    location / {
        proxy_pass http://127.0.0.1:8001;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection "upgrade";
    }
    
    location /static/ {
        proxy_pass http://127.0.0.1:8001/static/;
    }
    
    location /health {
        proxy_pass http://127.0.0.1:8001/health;
    }
}
NGINX_EOF

# Enable Nginx site
ln -sf /etc/nginx/sites-available/dev.datakru.com /etc/nginx/sites-enabled/
nginx -t
systemctl reload nginx

# Verify
echo "✅ Setup complete!"
echo "Test: curl http://206.189.130.253:8001/health"
echo "Access: http://dev.datakru.com/tools/testing (after DNS setup)"
```

---

### Step 3: Configure DNS

Add A record in Hostinger:
- **Type:** A
- **Name:** dev
- **Value:** 206.189.130.253
- **TTL:** 3600

---

### Step 4: Verify

```bash
# Test health
curl http://206.189.130.253:8001/health

# Check service
systemctl status datakru-dev

# View logs
journalctl -u datakru-dev -f
```

---

## 🔄 Quick Update (After Initial Setup)

```bash
cd /Users/iamaditya010/Documents/Code/dataengineeringapp
git checkout dev
git add .
git commit -m "Update"
git push origin dev

ssh root@206.189.130.253 'cd /opt/datakru/datakru_dev && git pull origin dev && source venv/bin/activate && pip install -r requirements.txt && python migrations/create_testing_tables.py && rm -rf app/__pycache__ app/routers/__pycache__ app/services/__pycache__ app/models/__pycache__ app/schemas/__pycache__ && systemctl restart datakru-dev && sleep 5 && systemctl status datakru-dev'
```

---

**Done! 🎉**

Access Testing Platform: `http://dev.datakru.com/tools/testing`
