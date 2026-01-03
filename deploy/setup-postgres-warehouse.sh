#!/bin/bash

# Setup PostgreSQL Data Warehouse for DataKru
# This script sets up PostgreSQL for analytics data warehouse

set -e

echo "🗄️  Setting up PostgreSQL Data Warehouse..."
echo "==========================================="

# Configuration
DB_NAME="datakru_warehouse"
DB_USER="datakru_warehouse_user"
DB_PASSWORD="DataKru2024#Warehouse"
METABASE_USER="metabase_user"
METABASE_PASSWORD="DataKru2024#Metabase"

# Check if PostgreSQL is installed
if ! command -v psql &> /dev/null; then
    echo "📦 Installing PostgreSQL..."
    
    # Fix repository issues if needed
    echo "🔧 Checking and fixing repository configuration..."
    sed -i 's/oracular/noble/g' /etc/apt/sources.list /etc/apt/sources.list.d/*.list 2>/dev/null || true
    
    # Update package lists (ignore errors for now)
    apt update 2>/dev/null || true
    
    # Try to install PostgreSQL
    if ! apt install -y postgresql postgresql-contrib 2>/dev/null; then
        echo "⚠️  Standard installation failed, trying alternative method..."
        # Try installing from default repositories
        DEBIAN_FRONTEND=noninteractive apt-get update -qq || true
        DEBIAN_FRONTEND=noninteractive apt-get install -y postgresql postgresql-contrib || {
            echo "❌ Failed to install PostgreSQL. Please install manually:"
            echo "   apt update && apt install -y postgresql postgresql-contrib"
            exit 1
        }
    fi
    
    systemctl start postgresql
    systemctl enable postgresql
else
    echo "✅ PostgreSQL is already installed"
fi

# Ensure PostgreSQL is running
if ! systemctl is-active --quiet postgresql; then
    echo "🚀 Starting PostgreSQL..."
    systemctl start postgresql
fi

# Create database and users
echo "📊 Creating database and users..."
sudo -u postgres psql << EOF
-- Create main warehouse database
SELECT 'CREATE DATABASE ${DB_NAME}'
WHERE NOT EXISTS (SELECT FROM pg_database WHERE datname = '${DB_NAME}')\gexec

-- Create warehouse user
DO \$\$
BEGIN
    IF NOT EXISTS (SELECT FROM pg_user WHERE usename = '${DB_USER}') THEN
        CREATE USER ${DB_USER} WITH PASSWORD '${DB_PASSWORD}';
    END IF;
END
\$\$;

-- Grant privileges
GRANT ALL PRIVILEGES ON DATABASE ${DB_NAME} TO ${DB_USER};
ALTER DATABASE ${DB_NAME} OWNER TO ${DB_USER};

-- Create Metabase database (for Metabase metadata)
SELECT 'CREATE DATABASE metabase'
WHERE NOT EXISTS (SELECT FROM pg_database WHERE datname = 'metabase')\gexec

-- Create Metabase user
DO \$\$
BEGIN
    IF NOT EXISTS (SELECT FROM pg_user WHERE usename = '${METABASE_USER}') THEN
        CREATE USER ${METABASE_USER} WITH PASSWORD '${METABASE_PASSWORD}';
    END IF;
END
\$\$;

-- Grant privileges for Metabase
GRANT ALL PRIVILEGES ON DATABASE metabase TO ${METABASE_USER};
ALTER DATABASE metabase OWNER TO ${METABASE_USER};

-- Enable extensions
\c ${DB_NAME}
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";
CREATE EXTENSION IF NOT EXISTS "pg_trgm";

\c metabase
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";

\q
EOF

# Configure PostgreSQL for remote connections (if needed)
echo "🔧 Configuring PostgreSQL..."
PG_VERSION=$(psql --version | grep -oP '\d+' | head -1)
PG_CONF="/etc/postgresql/${PG_VERSION}/main/postgresql.conf"
PG_HBA="/etc/postgresql/${PG_VERSION}/main/pg_hba.conf"

# Allow local connections
if ! grep -q "listen_addresses = 'localhost'" "$PG_CONF"; then
    echo "listen_addresses = 'localhost'" >> "$PG_CONF"
fi

# Configure authentication (local connections)
if ! grep -q "^local.*all.*all.*md5" "$PG_HBA"; then
    echo "local   all             all                                     md5" >> "$PG_HBA"
fi

# Restart PostgreSQL
systemctl restart postgresql

# Test connection
echo "🧪 Testing database connection..."
sudo -u postgres psql -d ${DB_NAME} -c "SELECT version();" > /dev/null

if [ $? -eq 0 ]; then
    echo "✅ PostgreSQL warehouse setup completed successfully!"
    echo ""
    echo "📝 Database Details:"
    echo "   Warehouse Database: ${DB_NAME}"
    echo "   Warehouse User: ${DB_USER}"
    echo "   Warehouse Password: ${DB_PASSWORD}"
    echo "   Connection: postgresql://${DB_USER}:${DB_PASSWORD}@localhost:5432/${DB_NAME}"
    echo ""
    echo "   Metabase Database: metabase"
    echo "   Metabase User: ${METABASE_USER}"
    echo "   Metabase Password: ${METABASE_PASSWORD}"
    echo "   Connection: postgresql://${METABASE_USER}:${METABASE_PASSWORD}@localhost:5432/metabase"
else
    echo "❌ Database connection test failed"
    exit 1
fi

echo ""
echo "🎉 PostgreSQL warehouse setup complete!"

