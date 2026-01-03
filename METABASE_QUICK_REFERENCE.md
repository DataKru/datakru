# 📋 Metabase Integration - Quick Reference

## 🎯 Overview

**Goal:** Integrate Metabase (open-source BI) into DataKru for dashboard creation and analytics.

## 📊 Architecture Summary

```
DataKru Ingestion → Data Warehouse → Metabase → Dashboards
     ↓                  ↓              ↓           ↓
  Files            MySQL/Postgres   Port 3000   Embedded
```

## 🚀 Quick Setup (5 Steps)

### 1. Deploy Metabase
```bash
docker run -d -p 3000:3000 metabase/metabase:latest
```

### 2. Configure Nginx
```nginx
server {
    listen 80;
    server_name metabase.datakru.com;
    location / {
        proxy_pass http://127.0.0.1:3000;
    }
}
```

### 3. Setup Analytics DB
```sql
CREATE DATABASE datakru_analytics;
CREATE USER 'metabase_user'@'localhost' IDENTIFIED BY 'password';
GRANT SELECT ON datakru_analytics.* TO 'metabase_user'@'localhost';
```

### 4. Connect in Metabase
- Access: http://metabase.datakru.com
- Add Database: MySQL/PostgreSQL → datakru_analytics

### 5. Integrate in DataKru
- Load data to warehouse after ingestion
- Create Metabase API service
- Embed dashboards in UI

## 📁 Key Files to Create

```
dataengineeringapp/
├── app/
│   ├── services/
│   │   ├── metabase_service.py      # Metabase API client
│   │   └── data_warehouse.py        # Warehouse loading service
│   └── routers/
│       └── dashboards.py            # Dashboard endpoints
├── templates/
│   └── dashboards.html              # Dashboard UI
└── deploy/
    └── setup-metabase.sh            # Deployment script
```

## 🔑 Key Decisions

| Decision | Option | Recommendation |
|----------|--------|----------------|
| **Database** | MySQL Schema vs PostgreSQL | Start with MySQL, migrate to PostgreSQL |
| **Deployment** | Docker vs Standalone | Docker (easier management) |
| **Auth** | Native vs SSO | SSO for seamless UX |
| **Data Strategy** | Per-upload vs Batch | Per-upload (immediate availability) |

## 📅 Implementation Timeline

- **Week 1-2:** Infrastructure setup
- **Week 3-4:** Data pipeline integration
- **Week 5-6:** Metabase API integration
- **Week 7-8:** UI integration
- **Week 9-10:** Advanced features

## 🔗 Useful Links

- **Metabase Docs:** https://www.metabase.com/docs
- **Metabase API:** https://www.metabase.com/docs/latest/api-documentation.html
- **Docker Image:** https://hub.docker.com/r/metabase/metabase

## 💡 Key Benefits

✅ Self-service dashboard creation
✅ Rich visualizations (20+ chart types)
✅ Easy sharing and collaboration
✅ Embedding in DataKru UI
✅ Open source (no licensing costs)

---

**See [METABASE_INTEGRATION_PLAN.md](./METABASE_INTEGRATION_PLAN.md) for full details**

