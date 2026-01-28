# ⚡ Quick Setup: Dev Environment

## 🎯 One-Time Setup (Run Once)

### Step 1: Local - Create Dev Branch

```bash
cd /Users/iamaditya010/Documents/Code/dataengineeringapp

# Create and switch to dev branch
git checkout -b dev

# Push to remote
git push -u origin dev
```

### Step 2: Copy Scripts to Server

```bash
cd /Users/iamaditya010/Documents/Code/dataengineeringapp

# Copy setup scripts
scp deploy/setup-dev-*.sh deploy/setup-dev-complete.sh root@206.189.130.253:/tmp/
```

### Step 3: Run Setup on Server

```bash
# SSH to server
ssh root@206.189.130.253

# Make executable and run
chmod +x /tmp/setup-dev-*.sh
bash /tmp/setup-dev-complete.sh
```

**Note:** You'll be prompted for MySQL root password during database setup.

### Step 4: Clone Repository to Dev Directory

```bash
# Still on server
cd /opt/datakru
rm -rf datakru_dev  # Remove if exists from setup script
git clone -b dev https://github.com/DataKru/datakru.git datakru_dev

# Or if repo URL is different, adjust accordingly
```

### Step 5: Install Dependencies

```bash
# Still on server
cd /opt/datakru/datakru_dev

# Create venv
python3 -m venv venv
source venv/bin/activate

# Install dependencies
pip install --upgrade pip
pip install -r requirements.txt

# Create directories
mkdir -p uploads static/reports config logs
```

### Step 6: Run Migrations

```bash
# Still on server
cd /opt/datakru/datakru_dev
source venv/bin/activate

# Run Testing Platform migration
python migrations/create_testing_tables.py
```

### Step 7: Start Service

```bash
# Still on server
systemctl start datakru-dev
systemctl enable datakru-dev
systemctl status datakru-dev
```

### Step 8: Configure DNS

Add A record in Hostinger:
- **Type:** A
- **Name:** dev
- **Value:** 206.189.130.253
- **TTL:** 3600

---

## 🔄 Regular Deployment (After First Setup)

### Deploy Testing Platform to Dev

```bash
cd /Users/iamaditya010/Documents/Code/dataengineeringapp

# Check status
git status

# Switch to dev branch
git checkout dev

# Add and commit
git add .
git commit -m "Update Testing Platform"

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

## ✅ Verify Setup

```bash
# Test health
curl http://206.189.130.253:8001/health

# Check service
ssh root@206.189.130.253 'systemctl status datakru-dev'

# View logs
ssh root@206.189.130.253 'journalctl -u datakru-dev -n 50'
```

---

## 🌐 Access URLs

- **Dev Environment:** `http://dev.datakru.com` (after DNS)
- **Direct IP:** `http://206.189.130.253:8001`
- **Testing Platform:** `http://dev.datakru.com/tools/testing`

---

**That's it! 🎉**
