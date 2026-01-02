# Cloud Database Setup Guide

## Overview

This guide helps you set up a cloud MySQL database that can be accessed from:
- ✅ Your DataKru server
- ✅ Metabase (for visualizations)
- ✅ Postman (for API testing)
- ✅ Any external tool

## Quick Start

### Option 1: Use Connection String Generator

```bash
cd deploy
python3 generate-connection-string.py
```

Enter your cloud database details and it will generate:
- JDBC connection string (for Metabase)
- Command line connection string
- Python SQLAlchemy string
- Node.js connection string

### Option 2: Use Setup Script

```bash
chmod +x deploy/setup-cloud-database.sh
./deploy/setup-cloud-database.sh
```

This interactive script will:
1. Ask for your cloud provider (DigitalOcean, AWS RDS, etc.)
2. Collect database credentials
3. Test the connection
4. Create tables
5. Generate connection strings

## Cloud Database Providers

### 1. DigitalOcean Managed Database

**Setup:**
1. Go to DigitalOcean → Databases → Create Database
2. Choose MySQL
3. Select region (same as your droplet for lower latency)
4. Create database and user
5. Note the connection details

**Connection Details:**
- Host: `db-mysql-blr1-12345.db.ondigitalocean.com`
- Port: `25060` (default for DO)
- Database: `datakru_cloud`
- Username: `doadmin`
- Password: (from DO dashboard)

**JDBC Connection String:**
```
jdbc:mysql://db-mysql-blr1-12345.db.ondigitalocean.com:25060/datakru_cloud?user=doadmin&password=YOUR_PASSWORD&useSSL=true&requireSSL=true
```

### 2. AWS RDS MySQL

**Setup:**
1. Go to AWS RDS → Create Database
2. Choose MySQL
3. Configure instance (db.t3.micro for testing)
4. Set master username and password
5. Enable public access (for Postman testing)
6. Note the endpoint

**Connection Details:**
- Host: `datakru-db.abc123.us-east-1.rds.amazonaws.com`
- Port: `3306`
- Database: `datakru_cloud`
- Username: `admin`
- Password: (your RDS password)

**JDBC Connection String:**
```
jdbc:mysql://datakru-db.abc123.us-east-1.rds.amazonaws.com:3306/datakru_cloud?user=admin&password=YOUR_PASSWORD&useSSL=true&requireSSL=true
```

### 3. Generic Cloud MySQL

Any MySQL-compatible cloud database works:
- Google Cloud SQL
- Azure Database for MySQL
- PlanetScale
- Aiven
- etc.

## Adding to Metabase

### Method 1: Using Connection String (Recommended)

1. Open Metabase: `http://206.189.130.253:3001`
2. Go to **⚙️ Admin** → **Databases** → **Add database**
3. Select **MySQL**
4. In the **Connection string** field, paste your JDBC string:
   ```
   jdbc:mysql://your-host:port/database?user=username&password=password&useSSL=true&requireSSL=true
   ```
5. Click **Test connection**
6. If successful, click **Save**

### Method 2: Using Individual Fields

1. Open Metabase → **Add database**
2. Fill in:
   - **Display name**: DataKru Cloud
   - **Host**: your-cloud-db-host.com
   - **Port**: 3306 (or your port)
   - **Database name**: datakru_cloud
   - **Username**: your_username
   - **Password**: your_password
3. Enable **Use SSL** if your provider requires it
4. Click **Test connection** → **Save**

### Method 3: Using API

```bash
curl -X POST http://206.189.130.253:8000/api/metabase/add-database \
  -H "Content-Type: application/json" \
  -d '{
    "name": "DataKru Cloud",
    "engine": "mysql",
    "connection_string": "jdbc:mysql://host:port/db?user=user&password=pass&useSSL=true",
    "use_ssl": true
  }'
```

Or with individual parameters:

```bash
curl -X POST "http://206.189.130.253:8000/api/metabase/add-database" \
  -H "Content-Type: application/json" \
  -d '{
    "name": "DataKru Cloud",
    "engine": "mysql",
    "host": "your-host.com",
    "port": 3306,
    "dbname": "datakru_cloud",
    "user": "username",
    "password": "password",
    "use_ssl": true
  }'
```

## Testing from Postman

### Import Postman Collection

1. Open Postman
2. Click **Import**
3. Select `deploy/DataKru_Metabase_API.postman_collection.json`
4. Update variables:
   - `base_url`: `http://206.189.130.253:8000`
   - `cloud_db_host`: Your cloud database host
   - `cloud_db_port`: Your database port

### Test Database Connection

**Note:** MySQL doesn't have a REST API, so you can't test it directly from Postman. Instead:

1. **Test via DataKru API:**
   ```bash
   GET {{base_url}}/api/metabase/databases
   ```
   This lists all databases connected to Metabase.

2. **Test via Metabase API:**
   ```bash
   # First, get Metabase session
   POST http://206.189.130.253:3001/api/session
   Body: {
     "username": "your_email",
     "password": "your_password"
   }
   
   # Then test database
   GET http://206.189.130.253:3001/api/database
   Header: X-Metabase-Session: <session_token>
   ```

3. **Test via MySQL Command Line:**
   ```bash
   mysql -h your-cloud-host.com -P 3306 -u username -p database_name
   ```

## Security Best Practices

1. **Use SSL/TLS**: Always enable SSL for cloud databases
2. **Firewall Rules**: Restrict access to specific IPs if possible
3. **Strong Passwords**: Use complex passwords
4. **Separate Users**: Create different users for different purposes
5. **Environment Variables**: Never hardcode credentials

## Troubleshooting

### Connection Refused
- Check firewall rules
- Verify host and port
- Ensure database allows connections from your IP

### SSL Errors
- Enable SSL in connection string: `useSSL=true&requireSSL=true`
- Some providers require SSL certificates

### Authentication Failed
- Verify username and password
- Check if user has proper permissions
- Some cloud providers use different authentication methods

### Timeout Errors
- Check network connectivity
- Verify database is running
- Check if port is correct

## Example: Complete Setup

```bash
# 1. Generate connection string
python3 deploy/generate-connection-string.py

# 2. Add to Metabase (using connection string)
# Copy JDBC string from step 1
# Paste in Metabase → Add database → Connection string

# 3. Test from command line
mysql -h your-host.com -P 3306 -u username -p datakru_cloud

# 4. Test from DataKru API
curl http://206.189.130.253:8000/api/metabase/databases

# 5. Create visualization in Metabase
# Go to Metabase → + New → Question → DataKru Cloud → sample_sales_data
```

## Next Steps

1. ✅ Set up cloud database
2. ✅ Add to Metabase
3. ✅ Test connection
4. ✅ Create sample visualizations
5. ✅ Integrate with DataKru frontend
