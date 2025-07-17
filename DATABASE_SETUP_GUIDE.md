# DataKru Database Setup & Initialization Guide

## 🗄️ Database Creation Process

The DataKru application uses a **two-stage database initialization process** in Kubernetes to ensure a robust and properly configured database setup.

## 📋 Database Creation Flow

### Stage 1: MySQL Container Setup
1. **MySQL Container Deployment** (`mysql-deployment.yaml`)
   - Deploys MySQL 8.0 container
   - Uses persistent volume for data storage
   - Configures environment variables from secrets

2. **Automatic Database Creation**
   - MySQL automatically creates the database specified in `MYSQL_DATABASE` environment variable
   - Creates the database user with specified credentials
   - Database name: `dataengineering_db`
   - User: `dataeng_user`

### Stage 2: Application Schema Setup
Two methods are used to ensure complete initialization:

#### Method 1: SQL Init Script (Primary)
- **File**: `k8s/mysql-configmap.yaml`
- **Location**: Mounted to `/docker-entrypoint-initdb.d/` in MySQL container
- **Execution**: Runs automatically when MySQL starts for the first time
- **Purpose**: 
  - Creates application tables (`users`, `data_pipelines`, `data_sources`)
  - Inserts default users with bcrypt-hashed passwords
  - Sets up proper permissions

#### Method 2: Python Init Job (Backup/Alternative)
- **File**: `k8s/db-init-job.yaml`
- **Execution**: Runs as a Kubernetes Job after MySQL is ready
- **Purpose**:
  - Uses SQLAlchemy models to create tables
  - Provides more flexible initialization
  - Can handle complex data relationships

## 🔑 Default Users Created

The database is initialized with these default users:

| Username | Password | Email | Role | Access Level |
|----------|----------|-------|------|--------------|
| `admin` | `admin123` | admin@datakru.com | Administrator | Full access to all features |
| `testuser` | `testuser123` | test@datakru.com | Regular User | Standard user access |

> **⚠️ Security Note**: Change these default passwords immediately in production!

## 📊 Database Schema

### Core Tables Created:

#### `users` Table
```sql
CREATE TABLE users (
    id INT AUTO_INCREMENT PRIMARY KEY,
    username VARCHAR(50) UNIQUE NOT NULL,
    email VARCHAR(100) UNIQUE NOT NULL,
    hashed_password VARCHAR(255) NOT NULL,
    full_name VARCHAR(100),
    is_active BOOLEAN DEFAULT TRUE,
    is_admin BOOLEAN DEFAULT FALSE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
);
```

#### `data_pipelines` Table
```sql
CREATE TABLE data_pipelines (
    id INT AUTO_INCREMENT PRIMARY KEY,
    name VARCHAR(100) NOT NULL,
    description TEXT,
    config JSON,
    created_by INT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    FOREIGN KEY (created_by) REFERENCES users(id)
);
```

#### `data_sources` Table
```sql
CREATE TABLE data_sources (
    id INT AUTO_INCREMENT PRIMARY KEY,
    name VARCHAR(100) NOT NULL,
    type VARCHAR(50) NOT NULL,
    connection_string TEXT,
    created_by INT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (created_by) REFERENCES users(id)
);
```

## 🚀 Deployment Process

### Automatic Initialization (Recommended)
When you run the main deployment script, database initialization happens automatically:

```bash
./deploy/deploy-to-k8s.sh
```

This script:
1. Creates the MySQL ConfigMap with init script
2. Deploys MySQL with the initialization script mounted
3. Waits for MySQL to be ready
4. Runs the Python initialization job
5. Deploys the application

### Manual Database Initialization
If you need to reinitialize the database or run it manually:

```bash
# Manual database initialization
./deploy/init-database.sh
```

This script:
- Checks MySQL status
- Runs the initialization job
- Shows completion status and logs
- Optionally tests the database connection

## 🔧 Database Configuration

### Connection Details
- **Host**: `mysql-service` (internal Kubernetes service)
- **Port**: `3306`
- **Database**: `dataengineering_db`
- **User**: `dataeng_user`
- **Password**: Stored in Kubernetes secret (`mysql-secret`)

### Environment Variables
The application uses these environment variables for database connection:

```bash
DATABASE_URL=mysql+pymysql://dataeng_user:password@mysql-service:3306/dataengineering_db
```

### Storage
- **Persistent Volume**: 10GB block storage
- **Storage Class**: `do-block-storage` (DigitalOcean)
- **Mount Path**: `/var/lib/mysql` in MySQL container

## 🛠️ Database Management

### Connect to MySQL directly
```bash
# Get MySQL password
MYSQL_PASSWORD=$(kubectl get secret mysql-secret -n datakru -o jsonpath='{.data.password}' | base64 -d)

# Connect to MySQL
kubectl exec -it deployment/mysql -n datakru -- mysql -u dataeng_user -p$MYSQL_PASSWORD dataengineering_db
```

### View Database Status
```bash
# Check MySQL pod
kubectl get pods -n datakru -l app=mysql

# View MySQL logs
kubectl logs deployment/mysql -n datakru

# Check initialization job
kubectl get jobs -n datakru
kubectl logs job/datakru-db-init -n datakru
```

### Backup Database
```bash
# Create backup
kubectl exec deployment/mysql -n datakru -- mysqldump -u dataeng_user -p$MYSQL_PASSWORD dataengineering_db > backup.sql

# Restore backup
kubectl exec -i deployment/mysql -n datakru -- mysql -u dataeng_user -p$MYSQL_PASSWORD dataengineering_db < backup.sql
```

## 🔐 Security Considerations

### Password Security
- Default passwords are for initial setup only
- Change passwords immediately after deployment
- Use strong passwords in production
- Consider using external secret management

### Database Access
- Database is not exposed externally
- Only accessible from within the Kubernetes cluster
- Application connects using internal service names
- Network policies can further restrict access

### Data Encryption
- Data at rest: Encrypted by DigitalOcean block storage
- Data in transit: Encrypted connections between pods
- Consider enabling MySQL SSL for additional security

## 🚨 Troubleshooting

### Database Not Starting
```bash
# Check MySQL pod status
kubectl describe pod -l app=mysql -n datakru

# Check persistent volume
kubectl get pv,pvc -n datakru

# Check MySQL logs
kubectl logs deployment/mysql -n datakru
```

### Initialization Failed
```bash
# Check init job status
kubectl describe job datakru-db-init -n datakru

# View init job logs
kubectl logs job/datakru-db-init -n datakru

# Re-run initialization
kubectl delete job datakru-db-init -n datakru
./deploy/init-database.sh
```

### Connection Issues
```bash
# Test MySQL connectivity
kubectl exec -it deployment/mysql -n datakru -- mysql -u root -p

# Check service endpoints
kubectl get endpoints mysql-service -n datakru

# Test from app pod
kubectl exec -it deployment/datakru-app -n datakru -- nc -z mysql-service 3306
```

### Reset Database
```bash
# ⚠️ WARNING: This will delete all data!
kubectl delete pvc mysql-pvc -n datakru
kubectl delete deployment mysql -n datakru
./deploy/deploy-to-k8s.sh
```

## 📈 Scaling Considerations

### Read Replicas
For high-traffic applications, consider:
- MySQL read replicas
- DigitalOcean Managed MySQL cluster
- Connection pooling

### Backup Strategy
- Automated daily backups
- Point-in-time recovery
- Cross-region backup storage
- Backup verification tests

## 🔄 Updates and Migrations

### Schema Updates
1. Create migration scripts
2. Test in development
3. Run migrations as Kubernetes Jobs
4. Update application simultaneously

### Data Migrations
1. Create data migration jobs
2. Use init containers for dependencies
3. Implement rollback procedures
4. Monitor migration progress

---

**Database Ready**: Your DataKru application database is now fully configured and ready for production use! 🎉 