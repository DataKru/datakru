# 📊 Metabase Integration Plan for DataKru

## 🎯 Executive Summary

This document outlines the comprehensive plan to integrate **Metabase** (open-source BI tool) into DataKru, enabling users to create powerful dashboards and visualizations from their ingested data.

## 📋 Table of Contents

1. [Current State Analysis](#current-state-analysis)
2. [Metabase Overview](#metabase-overview)
3. [Integration Architecture](#integration-architecture)
4. [Data Strategy](#data-strategy)
5. [Deployment Plan](#deployment-plan)
6. [User Workflow](#user-workflow)
7. [Implementation Phases](#implementation-phases)
8. [Technical Requirements](#technical-requirements)
9. [Security Considerations](#security-considerations)
10. [Next Steps](#next-steps)

---

## 🔍 Current State Analysis

### DataKru Current Features

✅ **Data Ingestion**
- File uploads (CSV, Excel, Parquet, JSON)
- API connections
- SQL database connections (PostgreSQL, MySQL, SQL Server)

✅ **Data Processing**
- Data quality checks
- Data standardization
- Data transformation
- Data mapping

✅ **Data Analysis**
- Automated EDA (Exploratory Data Analysis)
- Statistical insights
- Data profiling

✅ **Data Storage**
- User-specific file storage: `uploads/user_{user_id}/`
- MySQL database for application metadata
- Processed data saved as CSV files

✅ **Visualization**
- Plotly charts for EDA
- Basic interactive visualizations

### Current Limitations

❌ **No Centralized Data Warehouse**
- Data stored in files, not queryable database
- No unified data access layer

❌ **Limited Dashboard Capabilities**
- Basic Plotly visualizations
- No dashboard builder
- No cross-dataset analysis

❌ **No Self-Service BI**
- Users can't create custom dashboards
- No drag-and-drop query builder
- Limited visualization options

---

## 📊 Metabase Overview

### What is Metabase?

**Metabase** is an open-source business intelligence tool that allows users to:
- Connect to databases and query data
- Create dashboards with drag-and-drop interface
- Build visualizations (charts, tables, maps)
- Share dashboards with teams
- Set up alerts and subscriptions
- Embed dashboards in other applications

### Key Features

✅ **Database Connections**
- MySQL, PostgreSQL, SQL Server, MongoDB, etc.
- Can connect to multiple databases
- Supports read replicas

✅ **Query Builder**
- Visual query builder (no SQL required)
- Native SQL editor for advanced users
- Saved questions (reusable queries)

✅ **Dashboards**
- Drag-and-drop dashboard builder
- Multiple visualization types
- Interactive filters
- Auto-refresh capabilities

✅ **Embedding**
- Embed dashboards in web applications
- SSO integration
- API access

✅ **User Management**
- Role-based access control
- Data permissions
- User groups

---

## 🏗️ Integration Architecture

### High-Level Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                    DataKru Application                      │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐    │
│  │   Ingestion  │  │  Processing  │  │   Analysis   │    │
│  └──────┬───────┘  └──────┬───────┘  └──────┬───────┘    │
│         │                  │                  │             │
│         └──────────────────┼──────────────────┘             │
│                            │                                 │
│                    ┌───────▼────────┐                        │
│                    │  Data Warehouse │                        │
│                    │   (MySQL/Postgres)│                      │
│                    └───────┬────────┘                        │
└────────────────────────────┼─────────────────────────────────┘
                             │
                    ┌────────▼─────────┐
                    │   Metabase       │
                    │  (Port 3000)     │
                    └──────────────────┘
                             │
                    ┌────────▼─────────┐
                    │   Dashboards     │
                    │   & Analytics    │
                    └──────────────────┘
```

### Component Architecture

#### 1. **Data Warehouse Layer**
```
Purpose: Centralized storage for ingested data
Technology: MySQL (existing) or PostgreSQL (recommended)
Structure:
  - Schema per user: user_{user_id}
  - Tables per dataset: dataset_{dataset_id}
  - Metadata tables: datasets, dashboards, connections
```

#### 2. **Data Pipeline**
```
Ingestion → Processing → Warehouse → Metabase
  ↓           ↓            ↓           ↓
 Files    Transform    Load to DB   Query & Viz
```

#### 3. **Metabase Instance**
```
Deployment: Docker container or standalone
Port: 3000 (internal), proxied via Nginx
Database: PostgreSQL (Metabase metadata)
Connections: MySQL warehouse + external DBs
```

#### 4. **Integration Layer**
```
DataKru API → Metabase API
  - Create dashboards programmatically
  - Manage connections
  - User synchronization
  - Embedding tokens
```

---

## 💾 Data Strategy

### Option 1: Use Existing MySQL (Quick Start)

**Pros:**
- ✅ Already set up
- ✅ No additional infrastructure
- ✅ Fast to implement

**Cons:**
- ❌ Mixed application and analytics data
- ❌ Performance concerns
- ❌ Scaling limitations

**Implementation:**
```sql
-- Create analytics schema
CREATE DATABASE datakru_analytics;

-- Per-user schemas
CREATE SCHEMA user_1;
CREATE SCHEMA user_2;
```

### Option 2: Separate Analytics Database (Recommended)

**Pros:**
- ✅ Isolated from application data
- ✅ Optimized for analytics
- ✅ Better performance
- ✅ Can use PostgreSQL (better for analytics)

**Cons:**
- ❌ Additional infrastructure
- ❌ Data sync complexity

**Implementation:**
```sql
-- PostgreSQL for analytics
CREATE DATABASE datakru_warehouse;

-- User-specific schemas
CREATE SCHEMA user_1;
CREATE SCHEMA user_2;
```

### Option 3: Data Lake Approach (Future)

**Pros:**
- ✅ Handles large datasets
- ✅ Supports multiple formats
- ✅ Scalable

**Cons:**
- ❌ Complex setup
- ❌ Requires additional tools

### Recommended: Hybrid Approach

**Phase 1:** Use existing MySQL with separate schema
**Phase 2:** Migrate to PostgreSQL for analytics
**Phase 3:** Add data lake for large datasets

---

## 🚀 Deployment Plan

### Phase 1: Infrastructure Setup

#### 1.1 Database Setup
```bash
# Option A: Use existing MySQL
mysql -u root -p
CREATE DATABASE datakru_analytics;
CREATE USER 'metabase_user'@'localhost' IDENTIFIED BY 'password';
GRANT SELECT ON datakru_analytics.* TO 'metabase_user'@'localhost';

# Option B: Setup PostgreSQL (recommended)
sudo apt install postgresql
sudo -u postgres createdb datakru_warehouse
sudo -u postgres createuser metabase_user
```

#### 1.2 Metabase Deployment

**Option A: Docker (Recommended)**
```bash
docker run -d \
  -p 3000:3000 \
  -e MB_DB_TYPE=postgres \
  -e MB_DB_DBNAME=metabase \
  -e MB_DB_PORT=5432 \
  -e MB_DB_USER=metabase \
  -e MB_DB_PASS=password \
  -e MB_DB_HOST=localhost \
  --name metabase \
  metabase/metabase:latest
```

**Option B: Standalone JAR**
```bash
wget https://downloads.metabase.com/latest/metabase.jar
java -jar metabase.jar
```

#### 1.3 Nginx Configuration
```nginx
# /etc/nginx/sites-available/metabase.datakru.com
server {
    listen 80;
    server_name metabase.datakru.com;

    location / {
        proxy_pass http://127.0.0.1:3000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    }
}
```

### Phase 2: Data Pipeline Integration

#### 2.1 Data Loading Service
```python
# app/services/data_warehouse.py
class DataWarehouseService:
    def load_to_warehouse(self, user_id, dataset_id, df):
        """Load processed data to warehouse"""
        # Create table if not exists
        # Insert/update data
        # Update metadata
        pass
```

#### 2.2 Metabase Connection Manager
```python
# app/services/metabase_service.py
class MetabaseService:
    def create_database_connection(self, user_id, db_config):
        """Create Metabase database connection"""
        pass
    
    def sync_user_databases(self, user_id):
        """Sync user's databases to Metabase"""
        pass
```

### Phase 3: UI Integration

#### 3.1 Dashboard Embedding
```html
<!-- Embed Metabase dashboard in DataKru -->
<iframe src="https://metabase.datakru.com/embed/dashboard/123#theme=transparent" 
        frameborder="0" 
        width="100%" 
        height="800">
</iframe>
```

#### 3.2 Navigation Integration
```python
# Add to DataKru navigation
@app.get("/dashboards")
async def dashboards_page():
    """Redirect to Metabase or show embedded view"""
    return templates.TemplateResponse("dashboards.html", {...})
```

---

## 👥 User Workflow

### Current Workflow
```
1. Upload Data → 2. Process → 3. Quality Check → 4. EDA → 5. View Results
```

### Enhanced Workflow with Metabase
```
1. Upload Data 
   ↓
2. Process & Load to Warehouse
   ↓
3. Quality Check
   ↓
4. EDA (Basic Analysis)
   ↓
5. Create Dashboard in Metabase ✨ NEW
   ↓
6. Share & Collaborate ✨ NEW
```

### User Journey

#### Step 1: Data Ingestion
- User uploads data via DataKru
- Data is processed and validated
- **NEW:** Data is automatically loaded to warehouse

#### Step 2: Dashboard Creation
- User navigates to "Dashboards" section
- **NEW:** Sees list of their datasets
- **NEW:** Clicks "Create Dashboard"
- **NEW:** Redirected to Metabase (or embedded view)
- **NEW:** Uses Metabase UI to create visualizations

#### Step 3: Dashboard Management
- **NEW:** Dashboards saved in Metabase
- **NEW:** Can be shared with team
- **NEW:** Can be embedded in DataKru
- **NEW:** Can set up alerts

---

## 📅 Implementation Phases

### Phase 1: Foundation (Week 1-2)
**Goal:** Set up infrastructure and basic integration

**Tasks:**
- [ ] Set up analytics database (MySQL schema or PostgreSQL)
- [ ] Deploy Metabase instance
- [ ] Configure Nginx for Metabase subdomain
- [ ] Set up SSL certificate for metabase.datakru.com
- [ ] Create initial Metabase admin user
- [ ] Test database connections

**Deliverables:**
- ✅ Metabase accessible at metabase.datakru.com
- ✅ Database connection working
- ✅ Basic authentication setup

### Phase 2: Data Pipeline (Week 3-4)
**Goal:** Automatically load ingested data to warehouse

**Tasks:**
- [ ] Create data warehouse service
- [ ] Modify ingestion pipeline to load to warehouse
- [ ] Create user-specific schemas/tables
- [ ] Implement data sync mechanism
- [ ] Add metadata tracking

**Deliverables:**
- ✅ Ingested data automatically in warehouse
- ✅ User data isolation maintained
- ✅ Metadata tracking working

### Phase 3: Metabase Integration (Week 5-6)
**Goal:** Connect DataKru to Metabase API

**Tasks:**
- [ ] Implement Metabase API client
- [ ] Create database connections programmatically
- [ ] Sync user databases to Metabase
- [ ] Implement SSO or user mapping
- [ ] Create dashboard templates

**Deliverables:**
- ✅ Metabase API integration working
- ✅ Users can see their data in Metabase
- ✅ Basic dashboard creation possible

### Phase 4: UI Integration (Week 7-8)
**Goal:** Seamless user experience

**Tasks:**
- [ ] Add "Dashboards" section to DataKru UI
- [ ] Implement dashboard embedding
- [ ] Create dashboard listing page
- [ ] Add "Create Dashboard" buttons
- [ ] Implement dashboard sharing

**Deliverables:**
- ✅ Users can access dashboards from DataKru
- ✅ Embedded dashboards working
- ✅ Seamless navigation

### Phase 5: Advanced Features (Week 9-10)
**Goal:** Enhanced functionality

**Tasks:**
- [ ] Dashboard templates for common use cases
- [ ] Automated dashboard creation
- [ ] Alert integration
- [ ] Dashboard scheduling
- [ ] Advanced permissions

**Deliverables:**
- ✅ Template dashboards available
- ✅ Alerts working
- ✅ Full feature set

---

## 🛠️ Technical Requirements

### Infrastructure

**Server Requirements:**
- CPU: 2+ cores
- RAM: 4GB+ (8GB recommended)
- Storage: 50GB+ for data warehouse
- Network: Port 3000 for Metabase

**Software Requirements:**
- Docker (for Metabase) OR Java 11+ (for standalone)
- PostgreSQL (for Metabase metadata) OR MySQL
- Nginx (for reverse proxy)
- SSL certificate (Let's Encrypt)

### Dependencies

**Python Packages:**
```python
# Add to requirements.txt
metabase-api==0.1.0  # Metabase Python client
psycopg2-binary==2.9.9  # PostgreSQL driver (if using)
sqlalchemy==2.0.0  # Already have
pandas==2.0.0  # Already have
```

**System Packages:**
```bash
# Ubuntu/Debian
sudo apt install docker.io postgresql nginx certbot
```

### API Endpoints

**New DataKru Endpoints:**
```python
# app/routers/dashboards.py

POST /api/dashboards/create
GET  /api/dashboards/list
GET  /api/dashboards/{dashboard_id}
POST /api/dashboards/{dashboard_id}/share
DELETE /api/dashboards/{dashboard_id}

POST /api/metabase/connect-database
GET  /api/metabase/databases
POST /api/metabase/sync-user-data
```

---

## 🔒 Security Considerations

### Authentication & Authorization

**Option 1: Metabase Native Auth**
- Users log in separately to Metabase
- DataKru creates Metabase users
- User mapping required

**Option 2: SSO Integration (Recommended)**
- Use DataKru session tokens
- Metabase SSO plugin
- Single sign-on experience

**Option 3: Embedding with Signed URLs**
- Generate signed embedding URLs
- No separate login required
- Most seamless UX

### Data Isolation

**User Data Separation:**
- Each user's data in separate schema
- Metabase permissions per schema
- No cross-user data access

**Database Connections:**
- User-specific database connections
- Credentials stored securely
- Connection pooling per user

### Network Security

**Internal Communication:**
- Metabase only accessible internally
- Nginx reverse proxy
- SSL/TLS encryption

**API Security:**
- API keys for Metabase API
- Rate limiting
- Request validation

---

## 📊 Dashboard Creation Strategy

### Step 1: Data Preparation

**After Ingestion:**
```python
# Automatically load to warehouse
def load_to_warehouse(user_id, dataset_id, df):
    # 1. Create table in user schema
    # 2. Load data
    # 3. Create indexes
    # 4. Update metadata
    # 5. Sync to Metabase
```

### Step 2: Metabase Connection

**Automatic Connection Creation:**
```python
# Create Metabase database connection for user
def create_metabase_connection(user_id):
    connection_config = {
        "name": f"DataKru - User {user_id}",
        "engine": "mysql",  # or postgres
        "details": {
            "host": "localhost",
            "port": 3306,
            "db": f"user_{user_id}",
            "user": "metabase_user",
            "password": "..."
        }
    }
    metabase_api.create_database(connection_config)
```

### Step 3: Dashboard Templates

**Pre-built Templates:**
- Data Quality Dashboard
- EDA Summary Dashboard
- Time Series Analysis
- Comparison Dashboard

**Template Structure:**
```json
{
  "name": "Data Quality Dashboard",
  "questions": [
    {"type": "scalar", "query": "SELECT COUNT(*) FROM dataset"},
    {"type": "table", "query": "SELECT * FROM quality_metrics"},
    {"type": "bar", "query": "SELECT column, null_count FROM quality_metrics"}
  ]
}
```

### Step 4: User Dashboard Creation

**Guided Flow:**
1. User selects dataset
2. System suggests dashboard template
3. User customizes in Metabase
4. Dashboard saved and embedded in DataKru

---

## 🎯 Next Steps

### Immediate Actions (This Week)

1. **Decision Making:**
   - [ ] Choose database strategy (MySQL schema vs PostgreSQL)
   - [ ] Decide on deployment method (Docker vs Standalone)
   - [ ] Plan subdomain (metabase.datakru.com)

2. **Infrastructure:**
   - [ ] Set up analytics database
   - [ ] Deploy Metabase instance
   - [ ] Configure Nginx
   - [ ] Set up SSL

3. **Testing:**
   - [ ] Test Metabase installation
   - [ ] Test database connections
   - [ ] Test basic dashboard creation

### Development Tasks (Next 2 Weeks)

1. **Data Pipeline:**
   - [ ] Create data warehouse service
   - [ ] Modify ingestion to load to warehouse
   - [ ] Implement data sync

2. **Integration:**
   - [ ] Implement Metabase API client
   - [ ] Create connection management
   - [ ] Implement user sync

3. **UI:**
   - [ ] Design dashboard page
   - [ ] Implement embedding
   - [ ] Add navigation

### Documentation Needed

- [ ] Metabase setup guide
- [ ] API documentation
- [ ] User guide for dashboard creation
- [ ] Admin guide for management

---

## 📝 Summary

### Benefits of Metabase Integration

✅ **Self-Service BI:** Users create their own dashboards
✅ **Rich Visualizations:** 20+ chart types
✅ **Easy Sharing:** Share dashboards with team
✅ **Embedding:** Seamless integration with DataKru
✅ **Open Source:** No licensing costs
✅ **Scalable:** Handles large datasets

### Key Decisions

1. **Database:** Start with MySQL schema, migrate to PostgreSQL later
2. **Deployment:** Docker for easy management
3. **Authentication:** SSO integration for seamless UX
4. **Data Strategy:** Automatic warehouse loading after ingestion

### Success Metrics

- Users creating dashboards
- Dashboard views and shares
- Time to create first dashboard
- User satisfaction scores

---

**Ready to build the next version of DataKru with powerful BI capabilities! 🚀**

