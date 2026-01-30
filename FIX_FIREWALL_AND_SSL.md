# Fix: Firewall and SSL Issues

## Issue 1: Port 8001 Blocked by Firewall

The service is running, but external connections are blocked.

### Solution: Open Port 8001 in Firewall

```bash
# On server
ufw allow 8001/tcp
ufw reload

# Verify firewall status
ufw status
```

### OR Better: Use Nginx on Port 80 (Already Open)

Instead of accessing port 8001 directly, use Nginx on port 80:

**Access via:** `http://dev.datakru.com/tools/testing` (HTTP, not HTTPS)

## Issue 2: HTTPS Certificate Error

You're trying to access via HTTPS, but no SSL certificate is configured.

### Solution 1: Use HTTP Instead (Quick Fix)

**Access via:** `http://dev.datakru.com/tools/testing` (note: `http://` not `https://`)

### Solution 2: Set Up SSL Certificate (Proper Fix)

```bash
# On server - install certbot if not installed
apt update
apt install certbot python3-certbot-nginx -y

# Get SSL certificate for dev.datakru.com
certbot --nginx -d dev.datakru.com

# Follow prompts:
# - Enter email
# - Agree to terms
# - Choose whether to redirect HTTP to HTTPS (recommended: Yes)
```

After SSL setup, you can access via: `https://dev.datakru.com/tools/testing`

## Quick Fix Commands

```bash
# On server - open port 8001
ufw allow 8001/tcp
ufw reload

# Test direct access
curl http://206.189.130.253:8001/health

# Test via Nginx (port 80)
curl http://dev.datakru.com/health
```

## Recommended Access Methods

1. **Via Nginx (HTTP):** `http://dev.datakru.com/tools/testing` ✅ Best
2. **Direct IP (HTTP):** `http://206.189.130.253:8001/tools/testing` ✅ Works after firewall fix
3. **Via Nginx (HTTPS):** `https://dev.datakru.com/tools/testing` ✅ After SSL setup
