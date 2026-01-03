# 🚀 Deploy Metabase Visualization Feature

## 📋 Overview

This guide shows you how to deploy the new **Data Visualization** card to your DataKru dashboard.

## 📁 Files Changed

1. `templates/auth/dashboard.html` - Added visualization card and Quick Actions button
2. `app/routers/web_pages.py` - Added `/tools/visualization` route

## 🚀 Quick Deploy (Automated)

### Option 1: Use the Deployment Script

```bash
# Make script executable
chmod +x deploy-metabase-visualization.sh

# Run deployment
./deploy-metabase-visualization.sh
```

The script will:
- ✅ Copy files to production server
- ✅ Restart DataKru service
- ✅ Verify deployment

## 📝 Manual Deploy Steps

### Step 1: Copy Files to Server

```bash
# Copy dashboard template
scp templates/auth/dashboard.html root@206.189.130.253:/opt/datakru/datakru/templates/auth/

# Copy web_pages router
scp app/routers/web_pages.py root@206.189.130.253:/opt/datakru/datakru/app/routers/
```

### Step 2: Restart DataKru Service

```bash
# SSH into server
ssh root@206.189.130.253

# Restart service
systemctl restart datakru

# Check status
systemctl status datakru

# Check logs if needed
journalctl -u datakru -n 50
```

### Step 3: Verify Deployment

```bash
# Test the route (should redirect to Metabase)
curl -I http://206.189.130.253/tools/visualization

# Or test from browser
# Visit: https://datakru.com/auth/dashboard
# Look for "Data Visualization" card
```

## 🧪 Deploy to Dev First (Recommended)

If you want to test on dev environment first:

```bash
# Deploy to dev
scp templates/auth/dashboard.html root@206.189.130.253:/opt/datakru/datakru_dev/templates/auth/
scp app/routers/web_pages.py root@206.189.130.253:/opt/datakru/datakru_dev/app/routers/

# Restart dev service
ssh root@206.189.130.253 'systemctl restart datakru-dev'

# Test at: http://dev.datakru.com/auth/dashboard
```

## ✅ Verification Checklist

After deployment, verify:

- [ ] DataKru service is running
- [ ] Dashboard loads without errors
- [ ] "Data Visualization" card appears in "Available Data Tools"
- [ ] "Data Visualization" button appears in "Quick Actions"
- [ ] Clicking "Access Tool" opens Metabase in new tab
- [ ] Route `/tools/visualization` redirects to Metabase

## 🔧 Troubleshooting

### Service Won't Start

```bash
# Check logs
journalctl -u datakru -n 100

# Check for Python errors
ssh root@206.189.130.253 'cd /opt/datakru/datakru && python -m uvicorn app.main:app --check'
```

### Route Not Working

```bash
# Test route directly
curl -v http://206.189.130.253/tools/visualization

# Check if route is registered
ssh root@206.189.130.253 'grep -r "visualization" /opt/datakru/datakru/app/routers/'
```

### Metabase Not Opening

1. Check if Metabase is running:
   ```bash
   ssh root@206.189.130.253 'docker ps | grep metabase'
   ```

2. Check Metabase URL:
   ```bash
   ssh root@206.189.130.253 'grep METABASE_URL /opt/datakru/datakru/.env'
   ```

3. Test Metabase directly:
   ```bash
   curl http://206.189.130.253:3001/api/health
   ```

## 📊 Environment Variables

Make sure `METABASE_URL` is set (optional, defaults to `http://206.189.130.253:3001`):

```bash
# Add to .env file on server
echo "METABASE_URL=http://206.189.130.253:3001" >> /opt/datakru/datakru/.env

# Or if using domain:
echo "METABASE_URL=http://metabase.datakru.com" >> /opt/datakru/datakru/.env

# Restart service
systemctl restart datakru
```

## 🎯 What Users Will See

1. **New Card**: "Data Visualization" card with chart-pie icon
2. **Quick Action**: Button in Quick Actions section
3. **New Tab**: Clicking opens Metabase in a new browser tab
4. **Seamless**: Works just like Data Lineage feature

## 📝 Rollback (If Needed)

If you need to rollback:

```bash
# Restore from git (if using version control)
ssh root@206.189.130.253 'cd /opt/datakru/datakru && git checkout HEAD -- templates/auth/dashboard.html app/routers/web_pages.py'

# Or manually remove the visualization card from dashboard.html
# And remove the /visualization route from web_pages.py

# Restart service
systemctl restart datakru
```

## 🎉 Success!

Once deployed, users can:
- ✅ See the new "Data Visualization" card
- ✅ Click to open Metabase dashboards
- ✅ Create and view analytics in Metabase
- ✅ Access from the main DataKru dashboard

---

**Need Help?** Check logs: `journalctl -u datakru -f`

