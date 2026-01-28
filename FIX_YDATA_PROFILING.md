# Fix: ydata-profiling Version Error

## Issue
Server is trying to install `ydata-profiling==4.6.1` which is not available for Python 3.12.

## Solution

The local `requirements.txt` already has the correct version (`ydata-profiling>=4.17.0`), but the server has an outdated version.

### Option 1: Pull Latest Requirements (Recommended)

```bash
# On server
cd /opt/datakru/datakru_dev

# Pull latest changes
git pull origin dev

# Then install
source venv/bin/activate
pip install -r requirements.txt
```

### Option 2: Manual Fix on Server

```bash
# On server
cd /opt/datakru/datakru_dev

# Edit requirements.txt
nano requirements.txt
# OR
vi requirements.txt

# Find the line:
# ydata-profiling==4.6.1

# Change it to:
# ydata-profiling>=4.17.0

# Save and install
source venv/bin/activate
pip install -r requirements.txt
```

### Option 3: Quick Fix Command

```bash
# On server
cd /opt/datakru/datakru_dev
source venv/bin/activate

# Update just this package
pip install "ydata-profiling>=4.17.0"

# Then continue with rest of installation
pip install -r requirements.txt
```

## Why This Happened

The server cloned an older version of the repository before we updated `requirements.txt` for Python 3.12/3.13 compatibility.

## Verify Fix

After fixing, verify installation:

```bash
pip list | grep ydata-profiling
# Should show version 4.17.0 or higher
```
