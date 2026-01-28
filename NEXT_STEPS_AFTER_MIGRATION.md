# Next Steps After Migration

## ✅ Migration Complete!

Now continue with:

### Step 1: Create Systemd Service

```bash
# Still on server, in /opt/datakru/datakru_dev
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

# Enable service (start on boot)
systemctl enable datakru-dev

# Start service
systemctl start datakru-dev

# Wait a moment
sleep 5

# Check status
systemctl status datakru-dev
```

### Step 2: Setup Nginx

```bash
# Still on server
cat > /etc/nginx/sites-available/dev.datakru.com << 'EOF'
server {
    listen 80;
    server_name dev.datakru.com;
    client_max_body_size 200M;
    client_body_timeout 300s;
    client_header_timeout 300s;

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

    location /static/ {
        proxy_pass http://127.0.0.1:8001/static/;
        expires 1y;
        add_header Cache-Control "public, immutable";
    }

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

# If test passes, reload Nginx
systemctl reload nginx
```

### Step 3: Verify Everything Works

```bash
# Test health endpoint
curl http://127.0.0.1:8001/health
# Should return: {"status":"healthy"}

# Check service status
systemctl status datakru-dev

# Check if port is listening
netstat -tulpn | grep 8001

# View logs (if needed)
journalctl -u datakru-dev -n 50
```

### Step 4: Configure DNS (If Not Already Done)

Add A record in Hostinger:
- **Type:** A
- **Name:** dev
- **Value:** 206.189.130.253
- **TTL:** 3600

### Step 5: Access Testing Platform

After DNS propagates (5-10 minutes):
- **Domain:** `http://dev.datakru.com/tools/testing`

Or immediately:
- **Direct IP:** `http://206.189.130.253:8001/tools/testing`

---

## 🎉 You're Done!

The Testing Platform is now deployed and running!
