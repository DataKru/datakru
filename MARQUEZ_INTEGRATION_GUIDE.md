# DataKru Marquez Integration Guide

## Overview

This guide explains how to integrate [Marquez](https://marquezproject.ai/) with DataKru for comprehensive data lineage tracking. Marquez is an open-source metadata service that provides data lineage and job tracking capabilities.

## 🚀 Quick Start

### 1. Server Setup

```bash
# SSH into your server
ssh root@206.189.130.253

# Run the Marquez setup script
chmod +x /opt/datakru/datakru/deploy/marquez-setup.sh
/opt/datakru/datakru/deploy/marquez-setup.sh
```

### 2. Update DataKru Application

```bash
# Copy updated files to server
scp -r dataengineeringapp/app/utils/marquez_client.py root@206.189.130.253:/opt/datakru/datakru/app/utils/
scp -r dataengineeringapp/app/routers/lineage.py root@206.189.130.253:/opt/datakru/datakru/app/routers/
scp -r dataengineeringapp/templates/tools/lineage.html root@206.189.130.253:/opt/datakru/datakru/templates/tools/
scp -r dataengineeringapp/templates/auth/dashboard.html root@206.189.130.253:/opt/datakru/datakru/templates/auth/

# Restart DataKru service
sudo systemctl restart datakru
```

## 📋 Architecture

### Components

1. **Marquez API Server** (Port 5000)
   - Handles OpenLineage metadata
   - Stores job runs, datasets, and lineage information

2. **Marquez Web UI** (Port 3000)
   - Visual interface for exploring lineage
   - Job and dataset browsing

3. **PostgreSQL Database** (Port 5432)
   - Stores Marquez metadata
   - Persistent lineage data

4. **DataKru Lineage Client**
   - Python client for Marquez API
   - Tracks all DataKru operations

### Data Flow

```
DataKru Operations → Marquez Client → Marquez API → PostgreSQL
                                    ↓
                              Marquez Web UI
```

## 🔧 Configuration

### Environment Variables

Add to your DataKru environment:

```bash
# Marquez Configuration
MARQUEZ_API_URL=http://localhost:5000
MARQUEZ_UI_URL=http://localhost:3000
MARQUEZ_NAMESPACE=datakru
```

### Docker Compose

The Marquez services are managed via Docker Compose:

```yaml
version: '3.8'
services:
  marquez-db:
    image: postgres:13
    environment:
      POSTGRES_DB: marquez
      POSTGRES_USER: marquez
      POSTGRES_PASSWORD: marquez
    ports:
      - "5432:5432"
  
  marquez:
    image: marquezproject/marquez:latest
    environment:
      MARQUEZ_DB_HOST: marquez-db
      MARQUEZ_DB_NAME: marquez
    ports:
      - "5000:5000"
  
  marquez-web:
    image: marquezproject/marquez-web:latest
    environment:
      MARQUEZ_API_URL: http://marquez:5000
    ports:
      - "3000:3000"
```

## 📊 Lineage Tracking

### Supported Operations

1. **Data Ingestion**
   - File upload tracking
   - Column and row count tracking
   - Processing status

2. **Data Quality Checks**
   - Quality check execution
   - Results tracking
   - Score monitoring

3. **Data Transformations**
   - Transformation type tracking
   - Input/output mapping
   - Performance metrics

4. **Data Standardization**
   - Standardization rules
   - Field mapping
   - Format conversions

### API Endpoints

```python
# Track data ingestion
POST /api/lineage/track-ingestion
{
    "file_name": "data.csv",
    "file_size": 1024,
    "columns": ["col1", "col2"],
    "row_count": 1000
}

# Complete ingestion
POST /api/lineage/complete-ingestion
{
    "file_name": "data.csv",
    "run_id": "uuid",
    "processed_columns": ["col1", "col2"],
    "processed_row_count": 1000
}

# Track quality check
POST /api/lineage/track-quality
{
    "file_name": "data.csv",
    "quality_checks": ["completeness", "uniqueness"]
}

# Track transformation
POST /api/lineage/track-transformation
{
    "file_name": "data.csv",
    "transformation_type": "standardization"
}
```

## 🎯 Usage Examples

### 1. Upload a File

```python
# File upload automatically triggers lineage tracking
response = await upload_file(file)
# Lineage tracking starts automatically
```

### 2. Run Quality Checks

```python
# Quality checks are tracked
quality_results = await run_quality_checks(file_name)
# Lineage updated with quality results
```

### 3. View Lineage

```python
# Get lineage for a file
lineage_data = await get_lineage(file_name)
# Returns complete lineage graph
```

## 🔍 Monitoring

### Health Checks

```bash
# Check Marquez API
curl http://localhost:5000/api/v1/namespaces

# Check Marquez Web UI
curl http://localhost:3000

# Check DataKru lineage health
curl http://datakru.com/api/lineage/health
```

### Logs

```bash
# Marquez logs
docker-compose logs -f marquez

# DataKru logs
sudo journalctl -u datakru -f
```

## 🛠️ Troubleshooting

### Common Issues

1. **Marquez API Not Responding**
   ```bash
   # Check if containers are running
   docker-compose ps
   
   # Restart Marquez services
   docker-compose restart
   ```

2. **Lineage Tracking Fails**
   ```bash
   # Check DataKru logs
   sudo journalctl -u datakru -f
   
   # Verify Marquez connectivity
   curl http://localhost:5000/api/v1/namespaces
   ```

3. **Web UI Not Loading**
   ```bash
   # Check Marquez Web UI logs
   docker-compose logs marquez-web
   
   # Verify API connectivity
   curl http://localhost:3000
   ```

### Performance Tuning

1. **Database Optimization**
   ```sql
   -- Add indexes for better performance
   CREATE INDEX idx_jobs_namespace ON jobs(namespace);
   CREATE INDEX idx_datasets_namespace ON datasets(namespace);
   ```

2. **Memory Configuration**
   ```yaml
   # In docker-compose.yml
   services:
     marquez:
       environment:
         MARQUEZ_MAX_CONNECTIONS: 100
         MARQUEZ_CONNECTION_TIMEOUT: 30
   ```

## 🔐 Security

### Network Security

```bash
# Configure firewall rules
ufw allow 5000/tcp  # Marquez API
ufw allow 3000/tcp  # Marquez Web UI
ufw allow 5432/tcp  # PostgreSQL (if external access needed)
```

### Authentication

Marquez supports various authentication methods:

1. **Basic Auth** (for development)
2. **OAuth2** (for production)
3. **Custom authentication** (via plugins)

## 📈 Advanced Features

### 1. Custom Lineage Events

```python
from app.utils.marquez_client import DataKruLineageTracker

tracker = DataKruLineageTracker()

# Track custom operation
run_id = tracker.track_custom_operation(
    operation_type="custom_analysis",
    inputs=["dataset1", "dataset2"],
    outputs=["result_dataset"],
    metadata={"algorithm": "custom_ml", "version": "1.0"}
)
```

### 2. Lineage Queries

```python
# Get lineage for specific depth
lineage = tracker.get_data_lineage(file_name, depth=5)

# Get user activity
activity = tracker.get_user_activity(user_id)

# Get dataset versions
versions = tracker.get_dataset_versions(dataset_name)
```

### 3. Integration with External Tools

```python
# Apache Airflow integration
from marquez_airflow import DAG
from marquez_airflow.extractors import PostgresExtractor

# dbt integration
from marquez_dbt import DbtExtractor

# Apache Spark integration
from marquez_spark import SparkExtractor
```

## 🚀 Production Deployment

### 1. High Availability

```yaml
# Use multiple Marquez instances
services:
  marquez-1:
    image: marquezproject/marquez:latest
    environment:
      MARQUEZ_DB_HOST: postgres-cluster
  
  marquez-2:
    image: marquezproject/marquez:latest
    environment:
      MARQUEZ_DB_HOST: postgres-cluster
```

### 2. Monitoring

```yaml
# Add monitoring
services:
  prometheus:
    image: prom/prometheus
    ports:
      - "9090:9090"
  
  grafana:
    image: grafana/grafana
    ports:
      - "3001:3000"
```

### 3. Backup Strategy

```bash
# Database backup
pg_dump -h localhost -U marquez marquez > backup.sql

# Automated backup script
#!/bin/bash
DATE=$(date +%Y%m%d_%H%M%S)
pg_dump -h localhost -U marquez marquez > /backups/marquez_$DATE.sql
```

## 📚 Resources

- [Marquez Documentation](https://marquezproject.ai/docs/)
- [OpenLineage Specification](https://openlineage.io/)
- [Marquez GitHub](https://github.com/MarquezProject/marquez)
- [DataKru Documentation](https://datakru.com/docs)

## 🤝 Support

For issues with Marquez integration:

1. Check the logs: `docker-compose logs -f`
2. Verify connectivity: `curl http://localhost:5000/api/v1/namespaces`
3. Check DataKru integration: `curl http://datakru.com/api/lineage/health`
4. Review this guide for common solutions

---

**Note**: This integration provides comprehensive data lineage tracking for all DataKru operations, enabling better data governance and understanding of data flow across your organization. 