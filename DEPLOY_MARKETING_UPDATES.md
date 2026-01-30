# Deploy Marketing Updates to datakru.com

Steps to deploy the marketing-ready website changes (Platform, About, Pricing, Security, Support, beta signup) to production.

---

## Option 1: Deploy via Git (Recommended)

### Step 1: Commit and push to main

```bash
cd /Users/iamaditya010/Documents/Code/dataengineeringapp

git status
git add .
git commit -m "Marketing-ready: Platform, About, Pricing, Security, Support, beta signup"
git push origin main
```

### Step 2: Deploy on server

```bash
ssh root@206.189.130.253
```

On the server:

```bash
# Production directory (datakru.com)
cd /opt/datakru/datakru
# If your setup uses /opt/datakru (no nested datakru), use: cd /opt/datakru

git pull origin main
source venv/bin/activate
pip install -r requirements.txt

# Create data dir for beta signups (required for /api/beta-signup)
mkdir -p data
chown -R www-data:www-data data 2>/dev/null || true  # if using www-data user

# Clear Python cache
rm -rf app/__pycache__ app/routers/__pycache__

# Restart production service
sudo systemctl restart datakru
sleep 3
sudo systemctl status datakru
```

### Step 3: Verify

```bash
# Health check
curl https://datakru.com/health

# New pages
curl -I https://datakru.com/platform
curl -I https://datakru.com/about
curl -I https://datakru.com/pricing
curl -I https://datakru.com/security
curl -I https://datakru.com/support
```

---

## Option 2: Deploy via SCP (no Git on server)

If production doesn’t use `git pull`, copy files directly:

```bash
cd /Users/iamaditya010/Documents/Code/dataengineeringapp

# Core app + new routes
scp app/main.py root@206.189.130.253:/opt/datakru/datakru/app/
scp app/routers/coming_soon.py root@206.189.130.253:/opt/datakru/datakru/app/routers/

# New templates
scp -r templates/pages root@206.189.130.253:/opt/datakru/datakru/templates/
scp templates/enhanced_index.html root@206.189.130.253:/opt/datakru/datakru/templates/
scp templates/coming_soon.html root@206.189.130.253:/opt/datakru/datakru/templates/

# Restart
ssh root@206.189.130.253 'cd /opt/datakru/datakru && mkdir -p data && systemctl restart datakru'
```

Note: Adjust `/opt/datakru/datakru` to `/opt/datakru` if that’s your app root.

---

## Test on dev first (recommended)

```bash
cd /Users/iamaditya010/Documents/Code/dataengineeringapp
git add .
git commit -m "Marketing-ready updates"
git push origin dev

ssh root@206.189.130.253 << 'EOF'
cd /opt/datakru/datakru_dev
git pull origin dev
source venv/bin/activate
pip install -r requirements.txt
mkdir -p data
rm -rf app/__pycache__ app/routers/__pycache__
sudo systemctl restart datakru-dev
sleep 3
sudo systemctl status datakru-dev
EOF
```

Test at: `https://dev.datakru.com/platform` (or `http://dev.datakru.com/platform`).

---

## One-liner deploy to production

```bash
cd /Users/iamaditya010/Documents/Code/dataengineeringapp && \
git add . && git commit -m "Marketing updates" && git push origin main && \
ssh root@206.189.130.253 'cd /opt/datakru/datakru && git pull origin main && source venv/bin/activate && pip install -r requirements.txt && mkdir -p data && rm -rf app/__pycache__ app/routers/__pycache__ && systemctl restart datakru && sleep 3 && systemctl status datakru'
```

---

## Troubleshooting

| Issue | Fix |
|-------|-----|
| `systemctl status datakru` fails | `journalctl -u datakru -n 50` |
| Beta signup returns 500 | Ensure `data/` exists and is writable: `mkdir -p /opt/datakru/datakru/data && chmod 755 data` |
| Wrong app path | Confirm app root: `ls /opt/datakru/` – use `datakru` or `datakru/datakru` accordingly |
| 404 on /platform | Restart service and confirm `app/main.py` has `/platform` route |

---

## Summary

- **Production**: `datakru.com` → `/opt/datakru/datakru` (or `/opt/datakru`), service `datakru`
- **Dev**: `dev.datakru.com` → `/opt/datakru/datakru_dev`, service `datakru-dev`
- Beta signups: stored in `data/beta_signups.json` on the server
