#!/bin/bash

# Setup Dev Database for DataKru
# This script creates the dev database and user

set -e

echo "🔧 Setting up DataKru Dev Database..."
echo "======================================"

# Database configuration
DB_NAME="datakru_dev"
DB_USER="datakru_dev_user"
DB_PASSWORD="DataKru2024#Dev"

# Check if MySQL is running
if ! systemctl is-active --quiet mysql; then
    echo "⚠️  MySQL is not running. Starting MySQL..."
    systemctl start mysql
    systemctl enable mysql
fi

# Access MySQL and create database
echo "📊 Creating dev database and user..."
mysql -u root -p << EOF
CREATE DATABASE IF NOT EXISTS ${DB_NAME};
CREATE USER IF NOT EXISTS '${DB_USER}'@'localhost' IDENTIFIED BY '${DB_PASSWORD}';
GRANT ALL PRIVILEGES ON ${DB_NAME}.* TO '${DB_USER}'@'localhost';
FLUSH PRIVILEGES;
EOF

if [ $? -eq 0 ]; then
    echo "✅ Dev database '${DB_NAME}' created successfully"
    echo "✅ Dev user '${DB_USER}' created successfully"
    echo ""
    echo "📝 Database Details:"
    echo "   Database: ${DB_NAME}"
    echo "   User: ${DB_USER}"
    echo "   Password: ${DB_PASSWORD}"
    echo "   Connection: mysql+pymysql://${DB_USER}:${DB_PASSWORD}@localhost/${DB_NAME}"
else
    echo "❌ Failed to create dev database"
    exit 1
fi

echo ""
echo "🎉 Dev database setup completed!"

