# 🔄 Metabase Setup with DataKru MySQL Database

## ✅ Unified Database Strategy

Instead of using separate PostgreSQL, we're using **DataKru's existing MySQL database** for seamless integration:

- **Same MySQL Instance**: All data in one place
- **Same Credentials**: `datakru_user` / `DataKru2024#`
- **Seamless Flow**: Data flows directly from ingestion → warehouse → Metabase

## 📊 Database Structure

```
MySQL Instance (localhost:3306)
├── datakru                    # DataKru application database
├── metabase                   # Metabase metadata (dashboards, users, etc.)
├── user_1_data                # User 1's ingested data
├── user_2_data                # User 2's ingested data
└── ...
```

## 🚀 Setup Steps

### Step 1: Create Metabase Database

```bash
mysql -u datakru_user -pDataKru2024# << 'EOF'
CREATE DATABASE IF NOT EXISTS metabase;
GRANT ALL PRIVILEGES ON metabase.* TO 'datakru_user'@'localhost';
FLUSH PRIVILEGES;
EOF
```

### Step 2: Update Metabase Configuration

```bash
cd /opt/metabase

cat > docker-compose.yml << 'EOF'
version: '3.8'

services:
  metabase:
    image: metabase/metabase:latest
    container_name: metabase
    ports:
      - "3001:3000"
    environment:
      MB_DB_TYPE: mysql
      MB_DB_DBNAME: metabase
      MB_DB_PORT: 3306
      MB_DB_USER: datakru_user
      MB_DB_PASS: DataKru2024#
      MB_DB_HOST: host.docker.internal
      MB_EMOJI_IN_LOGS: true
    volumes:
      - ./data:/metabase-data
    extra_hosts:
      - "host.docker.internal:host-gateway"
    restart: unless-stopped
EOF

docker-compose down
docker-compose up -d
```

### Step 3: Update DataKru Environment

Add to DataKru `.env`:
```env
WAREHOUSE_DATABASE_URL=mysql+pymysql://datakru_user:DataKru2024#@localhost/datakru
```

## 🔗 Data Flow

```
1. User uploads data via DataKru
   ↓
2. Data processed and loaded to: user_{id}_data database
   ↓
3. Metabase connects to: user_{id}_data database
   ↓
4. User creates dashboards in Metabase
   ↓
5. Dashboards embedded in DataKru UI
```

## ✅ Benefits

- ✅ **Unified Infrastructure**: One MySQL instance
- ✅ **Same Credentials**: Easy to manage
- ✅ **Seamless Integration**: Data flows naturally
- ✅ **User Isolation**: Each user has their own database
- ✅ **Easy Backup**: One database server to backup

## 📝 Connection Details

**Metabase Metadata:**
- Database: `metabase`
- User: `datakru_user`
- Password: `DataKru2024#`

**User Data Warehouse:**
- Database: `user_{user_id}_data`
- User: `datakru_user`
- Password: `DataKru2024#`

**DataKru Application:**
- Database: `datakru`
- User: `datakru_user`
- Password: `DataKru2024#`

---

**Everything uses the same MySQL with the same credentials! 🎉**

