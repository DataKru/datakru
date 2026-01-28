# Fix: Service Failing to Start

## Issue
The `datakru-dev` service is failing to start with exit code 1.

## Debug Steps

### Step 1: Check Full Error Logs

```bash
# On server
journalctl -u datakru-dev -n 200 --no-pager

# Or view in real-time
journalctl -u datakru-dev -f
```

### Step 2: Test Manually

```bash
# On server
cd /opt/datakru/datakru_dev
source venv/bin/activate

# Try to start manually to see full error
python -m uvicorn app.main:app --host 0.0.0.0 --port 8001
```

This will show the actual error that's preventing startup.

## Common Issues and Fixes

### Issue 1: Missing Dependencies

```bash
cd /opt/datakru/datakru_dev
source venv/bin/activate
pip install -r requirements.txt
```

### Issue 2: Import Errors

Check if all modules are installed:
```bash
cd /opt/datakru/datakru_dev
source venv/bin/activate
python -c "import app.main"
```

### Issue 3: Database Connection Issues

Check .env file:
```bash
cat /opt/datakru/datakru_dev/.env
```

Verify database exists:
```bash
mysql -u datakru_dev_user -p datakru_dev
# Password: DataKru2024#Dev
```

### Issue 4: Port Already in Use

```bash
netstat -tulpn | grep 8001
# If something is using it, kill it or change port
```

### Issue 5: Python Path Issues

Make sure the service uses the correct Python:
```bash
# Check if venv Python exists
ls -la /opt/datakru/datakru_dev/venv/bin/python

# Test it
/opt/datakru/datakru_dev/venv/bin/python --version
```

## Quick Fix: Restart Service After Fixes

```bash
systemctl restart datakru-dev
sleep 5
systemctl status datakru-dev
```
