# Manual Fix Steps for DataKru Deployment

## **Current Issues:**
1. Database connection not working
2. Registration endpoint returning 422 errors
3. Missing environment variables
4. Systemd service not configured properly

## **Step-by-Step Fix Process**

### **Step 1: SSH into Droplet**
```bash
ssh root@206.189.130.253
# Password: Mydatabeansai@2808Aa
```

### **Step 2: Check Current Structure**
```bash
cd /opt/datakru/datakru
ls -la
ls -la app/
```

### **Step 3: Fix MySQL Password**
```bash
# Connect to MySQL as root
mysql -u root -p

# Change the password to something simpler
ALTER USER 'datakru_user'@'localhost' IDENTIFIED BY 'DataKru2024#';
FLUSH PRIVILEGES;
EXIT;
```

### **Step 4: Test Database Connection**
```bash
# Test with new password
mysql -u datakru_user -p datakru
# Enter password: DataKru2024#
```

### **Step 5: Set Environment Variables**
```bash
# Set the correct DATABASE_URL
export DATABASE_URL="mysql+pymysql://datakru_user:DataKru2024#@localhost/datakru"

# Verify it's set
echo $DATABASE_URL
```

### **Step 6: Initialize Database**
```bash
cd /opt/datakru/datakru
source ../venv/bin/activate
DATABASE_URL="mysql+pymysql://datakru_user:DataKru2024#@localhost/datakru" python init_db.py
```

### **Step 7: Update Systemd Service**
```bash
# Edit the service file
nano /etc/systemd/system/datakru.service
```

Replace with:
```ini
[Unit]
Description=DataKru FastAPI Application
After=network.target mysql.service

[Service]
Type=simple
User=root
WorkingDirectory=/opt/datakru/datakru
Environment=PATH=/opt/datakru/venv/bin
Environment=DATABASE_URL=mysql+pymysql://datakru_user:DataKru2024#@localhost/datakru
ExecStart=/opt/datakru/venv/bin/python -m uvicorn app.main:app --host 0.0.0.0 --port 8000
Restart=always
RestartSec=10

[Install]
WantedBy=multi-user.target
```

### **Step 8: Restart Service**
```bash
systemctl daemon-reload
systemctl restart datakru
systemctl status datakru
```

### **Step 9: Test the Application**
```bash
# Test the app directly
curl http://localhost:8000

# Test registration with form data
curl -X POST http://localhost:8000/auth/register \
  -H "Content-Type: application/x-www-form-urlencoded" \
  -d "username=testuser&email=test@example.com&password=test123&confirm_password=test123"

# Test from external
curl https://datakru.com/auth/register
```

### **Step 10: Check Logs if Issues Persist**
```bash
# Check app logs
journalctl -u datakru -f

# Check Nginx logs
tail -f /var/log/nginx/error.log
```

## **Expected Results:**
- ✅ Database tables created
- ✅ Registration endpoint working
- ✅ Login functionality working
- ✅ Data processing pipeline working
- ✅ HTTPS accessible at https://datakru.com

## **Troubleshooting:**
- If database connection fails: Check MySQL service and user permissions
- If app doesn't start: Check logs with `journalctl -u datakru -f`
- If registration still fails: Check if all required packages are installed 