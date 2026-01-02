#!/bin/bash
# =============================================================================
# Setup Cloud Database for DataKru + Metabase
# =============================================================================
# This script helps set up a cloud MySQL database that can be accessed
# from both your server and Postman (via public endpoint)
# =============================================================================

set -e

echo "=============================================="
echo "Cloud Database Setup for DataKru"
echo "=============================================="
echo ""
echo "Choose your cloud provider:"
echo "  1) DigitalOcean Managed Database"
echo "  2) AWS RDS MySQL"
echo "  3) Generic MySQL (any cloud provider)"
echo "  4) Use existing local MySQL (skip cloud setup)"
echo ""
read -p "Enter choice [1-4]: " choice

case $choice in
    1)
        echo ""
        echo "=== DigitalOcean Managed Database Setup ==="
        echo ""
        read -p "Database Host (e.g., db-mysql-blr1-12345.db.ondigitalocean.com): " DB_HOST
        read -p "Database Port [25060]: " DB_PORT
        DB_PORT=${DB_PORT:-25060}
        read -p "Database Name [datakru_cloud]: " DB_NAME
        DB_NAME=${DB_NAME:-datakru_cloud}
        read -p "Username: " DB_USER
        read -s -p "Password: " DB_PASS
        echo ""
        ;;
    2)
        echo ""
        echo "=== AWS RDS MySQL Setup ==="
        echo ""
        read -p "RDS Endpoint (e.g., datakru-db.abc123.us-east-1.rds.amazonaws.com): " DB_HOST
        read -p "Database Port [3306]: " DB_PORT
        DB_PORT=${DB_PORT:-3306}
        read -p "Database Name [datakru_cloud]: " DB_NAME
        DB_NAME=${DB_NAME:-datakru_cloud}
        read -p "Username: " DB_USER
        read -s -p "Password: " DB_PASS
        echo ""
        ;;
    3)
        echo ""
        echo "=== Generic MySQL Cloud Database ==="
        echo ""
        read -p "Database Host: " DB_HOST
        read -p "Database Port [3306]: " DB_PORT
        DB_PORT=${DB_PORT:-3306}
        read -p "Database Name [datakru_cloud]: " DB_NAME
        DB_NAME=${DB_NAME:-datakru_cloud}
        read -p "Username: " DB_USER
        read -s -p "Password: " DB_PASS
        echo ""
        ;;
    4)
        echo "Skipping cloud database setup..."
        exit 0
        ;;
    *)
        echo "Invalid choice"
        exit 1
        ;;
esac

# Test connection
echo ""
echo "Testing connection to cloud database..."
if mysql -h "$DB_HOST" -P "$DB_PORT" -u "$DB_USER" -p"$DB_PASS" -e "SELECT 1;" 2>/dev/null; then
    echo "✓ Connection successful!"
else
    echo "✗ Connection failed. Please check credentials."
    exit 1
fi

# Create database if it doesn't exist
echo "Creating database $DB_NAME if it doesn't exist..."
mysql -h "$DB_HOST" -P "$DB_PORT" -u "$DB_USER" -p"$DB_PASS" -e "CREATE DATABASE IF NOT EXISTS $DB_NAME CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;" 2>/dev/null

# Create tables
echo "Creating tables..."
mysql -h "$DB_HOST" -P "$DB_PORT" -u "$DB_USER" -p"$DB_PASS" "$DB_NAME" << 'SQL'
-- User analytics tracking
CREATE TABLE IF NOT EXISTS user_activity_log (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NOT NULL,
    action_type VARCHAR(50) NOT NULL,
    resource_type VARCHAR(50),
    resource_name VARCHAR(255),
    resource_size_bytes BIGINT DEFAULT 0,
    metadata JSON,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_user_id (user_id),
    INDEX idx_action_type (action_type),
    INDEX idx_created_at (created_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- User datasets
CREATE TABLE IF NOT EXISTS user_datasets (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NOT NULL,
    dataset_name VARCHAR(255) NOT NULL,
    original_filename VARCHAR(255),
    file_path VARCHAR(500),
    file_type VARCHAR(50),
    file_size_bytes BIGINT DEFAULT 0,
    row_count INT DEFAULT 0,
    column_count INT DEFAULT 0,
    columns_metadata JSON,
    is_active BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    INDEX idx_user_id (user_id),
    INDEX idx_dataset_name (dataset_name)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Sample data for testing
CREATE TABLE IF NOT EXISTS sample_sales_data (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    sale_date DATE NOT NULL,
    product_category VARCHAR(100),
    product_name VARCHAR(255),
    quantity INT,
    unit_price DECIMAL(10,2),
    total_amount DECIMAL(12,2),
    region VARCHAR(100),
    sales_rep VARCHAR(100),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_sale_date (sale_date),
    INDEX idx_category (product_category)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Insert sample data
INSERT INTO sample_sales_data (sale_date, product_category, product_name, quantity, unit_price, total_amount, region, sales_rep) VALUES
('2024-12-01', 'Electronics', 'Laptop Pro', 5, 999.99, 4999.95, 'North', 'Alice'),
('2024-12-01', 'Electronics', 'Wireless Mouse', 20, 29.99, 599.80, 'South', 'Bob'),
('2024-12-02', 'Software', 'DataKru Pro License', 10, 199.00, 1990.00, 'East', 'Charlie'),
('2024-12-02', 'Electronics', 'Monitor 27"', 8, 349.99, 2799.92, 'West', 'Alice'),
('2024-12-03', 'Services', 'Data Consulting', 2, 2500.00, 5000.00, 'North', 'Diana');
SQL

echo "✓ Tables created successfully!"

# Generate connection strings
echo ""
echo "=============================================="
echo "Connection Strings Generated"
echo "=============================================="
echo ""

# JDBC Connection String (for Metabase)
JDBC_STRING="jdbc:mysql://${DB_HOST}:${DB_PORT}/${DB_NAME}?user=${DB_USER}&password=${DB_PASS}&useSSL=true&requireSSL=true"
echo "JDBC Connection String (for Metabase):"
echo "$JDBC_STRING"
echo ""

# MySQL Connection String (for command line)
MYSQL_STRING="mysql -h ${DB_HOST} -P ${DB_PORT} -u ${DB_USER} -p${DB_PASS} ${DB_NAME}"
echo "MySQL Command Line:"
echo "$MYSQL_STRING"
echo ""

# Save to file
CONFIG_FILE="/tmp/cloud-db-config.txt"
cat > "$CONFIG_FILE" << EOF
# Cloud Database Configuration
# Generated: $(date)

DB_HOST=$DB_HOST
DB_PORT=$DB_PORT
DB_NAME=$DB_NAME
DB_USER=$DB_USER
DB_PASS=$DB_PASS

# JDBC Connection String (for Metabase)
JDBC_STRING=$JDBC_STRING

# MySQL Command Line
MYSQL_CMD=$MYSQL_STRING

# For Postman/API Testing
POSTMAN_URL=https://${DB_HOST}:${DB_PORT}
POSTMAN_AUTH=Basic $(echo -n "${DB_USER}:${DB_PASS}" | base64)
EOF

echo "Configuration saved to: $CONFIG_FILE"
echo ""
echo "Next steps:"
echo "  1. Add this database to Metabase using the JDBC connection string"
echo "  2. Test from Postman using the connection details above"
echo "  3. Update DataKru environment variables with these credentials"
echo ""
