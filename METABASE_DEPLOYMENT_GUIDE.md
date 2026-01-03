# 🚀 Metabase Deployment Guide

## Quick Start

### Step 1: Copy Scripts to Server

```bash
cd /Users/iamaditya010/Documents/Code/dataengineeringapp
scp -r deploy/setup-*.sh root@206.189.130.253:/tmp/
```

### Step 2: Run Complete Setup

```bash
ssh root@206.189.130.253 'cd /tmp && chmod +x setup-*.sh && bash setup-metabase-complete.sh'
```

This will:
1. ✅ Set up PostgreSQL warehouse database
2. ✅ Deploy Metabase with Docker
3. ✅ Configure Nginx for metabase.datakru.com
4. ✅ Test all connections

## Manual Step-by-Step

### 1. Setup PostgreSQL Warehouse

```bash
ssh root@206.189.130.253
bash /tmp/setup-postgres-warehouse.sh
```

**Expected Output:**
- Database: `datakru_warehouse`
- User: `datakru_warehouse_user`
- Password: `DataKru2024#Warehouse`

### 2. Deploy Metabase

```bash
bash /tmp/setup-metabase.sh
```

**Expected Output:**
- Metabase running on port 3000
- Accessible at http://localhost:3000

### 3. Configure Nginx

```bash
bash /tmp/setup-metabase-nginx.sh
```

**Expected Output:**
- Nginx configured for metabase.datakru.com
- Ready for DNS setup

### 4. Add DNS Record

In Hostinger DNS:
- **Type:** A
- **Name:** metabase
- **Value:** 206.189.130.253
- **TTL:** 3600

### 5. Complete Metabase Initial Setup

1. Access: http://metabase.datakru.com (or http://206.189.130.253:3000)
2. Complete initial setup:
   - Create admin user
   - Set organization name
   - Choose data collection preference

### 6. Connect Warehouse Database

In Metabase:
1. Go to **Admin** → **Databases**
2. Click **Add Database**
3. Select **PostgreSQL**
4. Enter connection details:
   - **Name:** DataKru Warehouse
   - **Host:** localhost
   - **Port:** 5432
   - **Database name:** datakru_warehouse
   - **Username:** datakru_warehouse_user
   - **Password:** DataKru2024#Warehouse
5. Click **Save**

### 7. Update DataKru Environment

Add to `.env` file on server:

```bash
# Warehouse connection
WAREHOUSE_DATABASE_URL=postgresql://datakru_warehouse_user:DataKru2024#Warehouse@localhost:5432/datakru_warehouse

# Metabase connection
METABASE_URL=http://localhost:3000
METABASE_USERNAME=admin@datakru.com
METABASE_PASSWORD=your_metabase_password
```

### 8. Restart DataKru Service

```bash
systemctl restart datakru
```

## Verification

### Check PostgreSQL

```bash
sudo -u postgres psql -d datakru_warehouse -c "SELECT version();"
```

### Check Metabase

```bash
curl http://localhost:3000/api/health
```

### Check Docker

```bash
docker ps | grep metabase
```

### Check Nginx

```bash
nginx -t
systemctl status nginx
```

## Troubleshooting

### Metabase Not Starting

```bash
cd /opt/metabase
docker-compose logs -f metabase
```

### PostgreSQL Connection Issues

```bash
sudo -u postgres psql -c "\l"  # List databases
sudo -u postgres psql -d datakru_warehouse -c "SELECT 1;"  # Test connection
```

### Nginx Issues

```bash
nginx -t  # Test configuration
tail -f /var/log/nginx/error.log  # Check error logs
```

## Next Steps

1. ✅ Test data ingestion loads to warehouse
2. ✅ Verify tables appear in Metabase
3. ✅ Create first dashboard
4. ✅ Test embedding in DataKru UI

---

**Ready to create dashboards! 🎉**

