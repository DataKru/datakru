# 🛠️ Metabase Implementation Guide

## Quick Start Checklist

### Prerequisites
- [ ] Server access (206.189.130.253)
- [ ] Docker installed (or Java 11+)
- [ ] Database ready (MySQL or PostgreSQL)
- [ ] Nginx configured
- [ ] SSL certificate (optional but recommended)

---

## 📦 Step 1: Deploy Metabase

### Option A: Docker (Recommended)

```bash
# SSH to server
ssh root@206.189.130.253

# Create Metabase directory
mkdir -p /opt/metabase
cd /opt/metabase

# Create docker-compose.yml
cat > docker-compose.yml << 'EOF'
version: '3.8'
services:
  metabase:
    image: metabase/metabase:latest
    container_name: metabase
    ports:
      - "3000:3000"
    environment:
      MB_DB_TYPE: postgres
      MB_DB_DBNAME: metabase
      MB_DB_PORT: 5432
      MB_DB_USER: metabase
      MB_DB_PASS: metabase_password
      MB_DB_HOST: postgres
    volumes:
      - ./data:/metabase-data
    depends_on:
      - postgres
    restart: unless-stopped

  postgres:
    image: postgres:15
    container_name: metabase-postgres
    environment:
      POSTGRES_DB: metabase
      POSTGRES_USER: metabase
      POSTGRES_PASSWORD: metabase_password
    volumes:
      - ./postgres-data:/var/lib/postgresql/data
    restart: unless-stopped
EOF

# Start Metabase
docker-compose up -d

# Check logs
docker-compose logs -f metabase
```

### Option B: Standalone JAR

```bash
# Install Java
apt install openjdk-11-jre

# Download Metabase
cd /opt
wget https://downloads.metabase.com/latest/metabase.jar

# Create systemd service
cat > /etc/systemd/system/metabase.service << 'EOF'
[Unit]
Description=Metabase Application
After=network.target

[Service]
Type=simple
User=root
WorkingDirectory=/opt
ExecStart=/usr/bin/java -jar /opt/metabase.jar
Restart=always
RestartSec=10

[Install]
WantedBy=multi-user.target
EOF

# Start service
systemctl daemon-reload
systemctl enable metabase
systemctl start metabase
```

---

## 🌐 Step 2: Configure Nginx

```bash
# Create Nginx config
cat > /etc/nginx/sites-available/metabase.datakru.com << 'EOF'
server {
    listen 80;
    server_name metabase.datakru.com;

    location / {
        proxy_pass http://127.0.0.1:3000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        
        # WebSocket support
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection "upgrade";
    }
}
EOF

# Enable site
ln -s /etc/nginx/sites-available/metabase.datakru.com /etc/nginx/sites-enabled/
nginx -t
systemctl reload nginx
```

---

## 🗄️ Step 3: Setup Analytics Database

### Option A: MySQL Schema (Quick Start)

```bash
mysql -u root -p

CREATE DATABASE datakru_analytics;
CREATE USER 'metabase_user'@'localhost' IDENTIFIED BY 'secure_password';
GRANT SELECT ON datakru_analytics.* TO 'metabase_user'@'localhost';
FLUSH PRIVILEGES;
```

### Option B: PostgreSQL (Recommended)

```bash
# Install PostgreSQL
apt install postgresql postgresql-contrib

# Create database and user
sudo -u postgres psql

CREATE DATABASE datakru_warehouse;
CREATE USER metabase_user WITH PASSWORD 'secure_password';
GRANT ALL PRIVILEGES ON DATABASE datakru_warehouse TO metabase_user;
\q
```

---

## 🔌 Step 4: Connect Metabase to Database

1. Access Metabase: `http://metabase.datakru.com`
2. Complete initial setup (admin user)
3. Add Database Connection:
   - **Type:** MySQL or PostgreSQL
   - **Name:** DataKru Analytics
   - **Host:** localhost
   - **Port:** 3306 (MySQL) or 5432 (PostgreSQL)
   - **Database:** datakru_analytics or datakru_warehouse
   - **Username:** metabase_user
   - **Password:** secure_password

---

## 💻 Step 5: Python Integration

### Install Metabase API Client

```bash
pip install metabase-api
# Or use requests directly
pip install requests
```

### Create Metabase Service

```python
# app/services/metabase_service.py
import requests
from typing import Dict, List, Optional
import os

class MetabaseService:
    def __init__(self):
        self.base_url = os.getenv("METABASE_URL", "http://localhost:3000")
        self.username = os.getenv("METABASE_USERNAME", "admin@datakru.com")
        self.password = os.getenv("METABASE_PASSWORD", "admin")
        self.session_token = None
        self._authenticate()
    
    def _authenticate(self):
        """Authenticate with Metabase API"""
        response = requests.post(
            f"{self.base_url}/api/session",
            json={
                "username": self.username,
                "password": self.password
            }
        )
        if response.status_code == 200:
            self.session_token = response.json()["id"]
        else:
            raise Exception(f"Metabase authentication failed: {response.text}")
    
    def _get_headers(self) -> Dict:
        """Get request headers with auth token"""
        return {
            "X-Metabase-Session": self.session_token,
            "Content-Type": "application/json"
        }
    
    def create_database_connection(
        self, 
        name: str, 
        engine: str, 
        host: str, 
        port: int, 
        database: str, 
        username: str, 
        password: str
    ) -> Dict:
        """Create a new database connection in Metabase"""
        response = requests.post(
            f"{self.base_url}/api/database",
            headers=self._get_headers(),
            json={
                "name": name,
                "engine": engine,  # "mysql" or "postgres"
                "details": {
                    "host": host,
                    "port": port,
                    "db": database,
                    "user": username,
                    "password": password
                }
            }
        )
        if response.status_code == 200:
            return response.json()
        else:
            raise Exception(f"Failed to create database connection: {response.text}")
    
    def list_databases(self) -> List[Dict]:
        """List all database connections"""
        response = requests.get(
            f"{self.base_url}/api/database",
            headers=self._get_headers()
        )
        if response.status_code == 200:
            return response.json()["data"]
        else:
            raise Exception(f"Failed to list databases: {response.text}")
    
    def create_dashboard(self, name: str, description: str = "") -> Dict:
        """Create a new dashboard"""
        response = requests.post(
            f"{self.base_url}/api/dashboard",
            headers=self._get_headers(),
            json={
                "name": name,
                "description": description
            }
        )
        if response.status_code == 200:
            return response.json()
        else:
            raise Exception(f"Failed to create dashboard: {response.text}")
    
    def get_embedding_token(self, resource_type: str, resource_id: int) -> str:
        """Get embedding token for dashboard or question"""
        response = requests.post(
            f"{self.base_url}/api/embed/{resource_type}/{resource_id}/token",
            headers=self._get_headers()
        )
        if response.status_code == 200:
            return response.json()["token"]
        else:
            raise Exception(f"Failed to get embedding token: {response.text}")
    
    def get_embedding_url(
        self, 
        resource_type: str, 
        resource_id: int, 
        params: Optional[Dict] = None
    ) -> str:
        """Generate embedding URL for dashboard or question"""
        token = self.get_embedding_token(resource_type, resource_id)
        base_url = f"{self.base_url}/embed/{resource_type}/{resource_id}"
        if params:
            query_string = "&".join([f"{k}={v}" for k, v in params.items()])
            return f"{base_url}?{query_string}#token={token}"
        return f"{base_url}#token={token}"
```

---

## 📊 Step 6: Data Warehouse Service

```python
# app/services/data_warehouse.py
import pandas as pd
from sqlalchemy import create_engine, text
from typing import Optional
import os

class DataWarehouseService:
    def __init__(self):
        # Use existing MySQL or create new connection
        self.warehouse_url = os.getenv(
            "WAREHOUSE_DATABASE_URL",
            "mysql+pymysql://metabase_user:password@localhost/datakru_analytics"
        )
        self.engine = create_engine(self.warehouse_url)
    
    def create_user_schema(self, user_id: int):
        """Create schema for user's data"""
        schema_name = f"user_{user_id}"
        with self.engine.connect() as conn:
            conn.execute(text(f"CREATE SCHEMA IF NOT EXISTS {schema_name}"))
            conn.commit()
        return schema_name
    
    def load_dataset(
        self, 
        user_id: int, 
        dataset_id: str, 
        df: pd.DataFrame,
        table_name: Optional[str] = None
    ) -> str:
        """Load dataset to warehouse"""
        schema_name = self.create_user_schema(user_id)
        table_name = table_name or f"dataset_{dataset_id}"
        full_table_name = f"{schema_name}.{table_name}"
        
        # Load to database
        df.to_sql(
            table_name,
            self.engine,
            schema=schema_name,
            if_exists='replace',  # or 'append'
            index=False
        )
        
        return full_table_name
    
    def get_user_tables(self, user_id: int) -> List[str]:
        """Get list of tables for user"""
        schema_name = f"user_{user_id}"
        with self.engine.connect() as conn:
            result = conn.execute(
                text(f"SHOW TABLES FROM {schema_name}")
            )
            return [row[0] for row in result]
```

---

## 🔗 Step 7: Integration with Ingestion

```python
# Modify app/routers/ingestion.py

from app.services.data_warehouse import DataWarehouseService
from app.services.metabase_service import MetabaseService

warehouse_service = DataWarehouseService()
metabase_service = MetabaseService()

@router.post("/upload-file")
async def upload_file(file: UploadFile = File(...), ...):
    # ... existing upload code ...
    
    # After processing, load to warehouse
    if df is not None:
        # Load to warehouse
        table_name = warehouse_service.load_dataset(
            user_id=current_user.id,
            dataset_id=str(uuid.uuid4()),
            df=df,
            table_name=file.filename.replace('.', '_')
        )
        
        # Sync to Metabase (create connection if needed)
        # This would be done once per user, not per upload
        # metabase_service.sync_user_databases(current_user.id)
        
        return JSONResponse(content={
            "status": "success",
            "file_path": file_path,
            "warehouse_table": table_name,
            # ... existing response ...
        })
```

---

## 🎨 Step 8: Dashboard Router

```python
# app/routers/dashboards.py
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import JSONResponse
from app.routers.auth import get_current_user_from_cookie
from app.models.user import User
from app.services.metabase_service import MetabaseService

router = APIRouter()
metabase_service = MetabaseService()

@router.get("/list")
async def list_dashboards(current_user: User = Depends(get_current_user_from_cookie)):
    """List user's dashboards"""
    # Get dashboards from Metabase API
    # Filter by user or organization
    pass

@router.post("/create")
async def create_dashboard(
    name: str,
    description: str = "",
    current_user: User = Depends(get_current_user_from_cookie)
):
    """Create a new dashboard"""
    dashboard = metabase_service.create_dashboard(name, description)
    return JSONResponse(content=dashboard)

@router.get("/{dashboard_id}/embed")
async def get_dashboard_embed_url(
    dashboard_id: int,
    current_user: User = Depends(get_current_user_from_cookie)
):
    """Get embedding URL for dashboard"""
    embed_url = metabase_service.get_embedding_url(
        resource_type="dashboard",
        resource_id=dashboard_id,
        params={"theme": "transparent"}
    )
    return JSONResponse(content={"embed_url": embed_url})
```

---

## 🖼️ Step 9: Dashboard Template

```html
<!-- templates/dashboards.html -->
{% extends "base.html" %}

{% block content %}
<div class="container mt-4">
    <h1>Dashboards</h1>
    
    <div class="row mb-4">
        <div class="col-md-12">
            <a href="/dashboards/create" class="btn btn-primary">
                <i class="fas fa-plus"></i> Create New Dashboard
            </a>
        </div>
    </div>
    
    <!-- Embedded Metabase Dashboard -->
    <div class="card">
        <div class="card-body">
            <iframe 
                src="{{ embed_url }}" 
                frameborder="0" 
                width="100%" 
                height="800"
                allowtransparency>
            </iframe>
        </div>
    </div>
</div>
{% endblock %}
```

---

## 🔐 Step 10: Environment Variables

```bash
# .env file
METABASE_URL=http://localhost:3000
METABASE_USERNAME=admin@datakru.com
METABASE_PASSWORD=your_password
WAREHOUSE_DATABASE_URL=mysql+pymysql://metabase_user:password@localhost/datakru_analytics
```

---

## ✅ Testing Checklist

- [ ] Metabase accessible at metabase.datakru.com
- [ ] Database connection working
- [ ] Can create dashboard in Metabase UI
- [ ] Python API client authenticates
- [ ] Data loads to warehouse
- [ ] Dashboard embedding works
- [ ] User isolation maintained

---

## 🚀 Deployment Script

```bash
#!/bin/bash
# deploy/setup-metabase.sh

echo "🚀 Setting up Metabase for DataKru..."

# 1. Deploy Metabase
cd /opt
mkdir -p metabase
cd metabase
# ... docker-compose setup ...

# 2. Configure Nginx
# ... nginx config ...

# 3. Setup database
# ... database setup ...

# 4. Test
curl http://localhost:3000/api/health

echo "✅ Metabase setup complete!"
```

---

**Next:** Start with Phase 1 (Foundation) from the integration plan! 🎯

