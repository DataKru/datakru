-- =============================================================================
-- DataKru + Metabase Integration Tables
-- =============================================================================
-- This script creates the database structure for seamless integration
-- Run this on your MySQL server: mysql -u root -p < setup-integration-tables.sql
-- =============================================================================

-- =============================================================================
-- 1) MASTER DATAKRU DATABASE (Main Application)
-- =============================================================================
-- This should already exist, but let's ensure the analytics tracking table exists

USE datakru;

-- User analytics tracking (tracks all user actions)
CREATE TABLE IF NOT EXISTS user_activity_log (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NOT NULL,
    action_type VARCHAR(50) NOT NULL,  -- 'upload', 'analyze', 'eda', 'visualize', 'download'
    resource_type VARCHAR(50),          -- 'file', 'table', 'chart', 'report'
    resource_name VARCHAR(255),
    resource_size_bytes BIGINT DEFAULT 0,
    metadata JSON,                       -- Additional context
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    
    INDEX idx_user_id (user_id),
    INDEX idx_action_type (action_type),
    INDEX idx_created_at (created_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- User uploaded datasets (metadata about files they upload)
CREATE TABLE IF NOT EXISTS user_datasets (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NOT NULL,
    dataset_name VARCHAR(255) NOT NULL,
    original_filename VARCHAR(255),
    file_path VARCHAR(500),
    file_type VARCHAR(50),               -- 'csv', 'json', 'excel', 'parquet'
    file_size_bytes BIGINT DEFAULT 0,
    row_count INT DEFAULT 0,
    column_count INT DEFAULT 0,
    columns_metadata JSON,               -- Column names, types, etc.
    is_active BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    
    INDEX idx_user_id (user_id),
    INDEX idx_dataset_name (dataset_name),
    INDEX idx_created_at (created_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- User analysis results (EDA, profiling, etc.)
CREATE TABLE IF NOT EXISTS analysis_results (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NOT NULL,
    dataset_id BIGINT,
    analysis_type VARCHAR(50) NOT NULL,  -- 'eda', 'profile', 'summary', 'correlation'
    result_summary JSON,                  -- Quick summary for display
    result_full JSON,                     -- Full analysis results
    status VARCHAR(20) DEFAULT 'completed', -- 'pending', 'running', 'completed', 'failed'
    execution_time_ms INT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    
    INDEX idx_user_id (user_id),
    INDEX idx_dataset_id (dataset_id),
    INDEX idx_analysis_type (analysis_type),
    
    FOREIGN KEY (dataset_id) REFERENCES user_datasets(id) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Metabase user sync table (links DataKru users to Metabase users)
CREATE TABLE IF NOT EXISTS metabase_user_sync (
    id INT AUTO_INCREMENT PRIMARY KEY,
    datakru_user_id INT NOT NULL UNIQUE,
    metabase_user_id INT,
    metabase_email VARCHAR(255),
    sync_status VARCHAR(20) DEFAULT 'pending', -- 'pending', 'synced', 'failed'
    last_synced_at TIMESTAMP NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    
    INDEX idx_datakru_user_id (datakru_user_id),
    INDEX idx_metabase_user_id (metabase_user_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;


-- =============================================================================
-- 2) METABASE DATABASE (Already exists, managed by Metabase)
-- =============================================================================
-- The 'metabase' database is managed by Metabase itself.
-- We don't create tables here, just ensure permissions.

-- Grant read access to metabase_user for DataKru tables
GRANT SELECT ON datakru.* TO 'metabase_user'@'localhost';


-- =============================================================================
-- 3) SHARED ANALYTICS DATABASE (For Metabase Visualizations)
-- =============================================================================
-- This database is specifically for data that will be visualized in Metabase

CREATE DATABASE IF NOT EXISTS datakru_analytics 
    CHARACTER SET utf8mb4 
    COLLATE utf8mb4_unicode_ci;

USE datakru_analytics;

-- Aggregated user statistics (updated periodically)
CREATE TABLE IF NOT EXISTS user_stats_daily (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    stat_date DATE NOT NULL,
    user_id INT NOT NULL,
    uploads_count INT DEFAULT 0,
    analyses_count INT DEFAULT 0,
    visualizations_count INT DEFAULT 0,
    total_data_size_bytes BIGINT DEFAULT 0,
    active_datasets INT DEFAULT 0,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    
    UNIQUE KEY uk_date_user (stat_date, user_id),
    INDEX idx_stat_date (stat_date),
    INDEX idx_user_id (user_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Platform-wide metrics (for admin dashboards)
CREATE TABLE IF NOT EXISTS platform_metrics_daily (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    metric_date DATE NOT NULL,
    total_users INT DEFAULT 0,
    active_users INT DEFAULT 0,
    new_users INT DEFAULT 0,
    total_uploads INT DEFAULT 0,
    total_analyses INT DEFAULT 0,
    total_data_size_bytes BIGINT DEFAULT 0,
    avg_session_duration_seconds INT DEFAULT 0,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    
    UNIQUE KEY uk_metric_date (metric_date),
    INDEX idx_metric_date (metric_date)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Sample data for testing (will be replaced with real data)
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
    INDEX idx_category (product_category),
    INDEX idx_region (region)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Insert sample sales data for testing visualizations
INSERT INTO sample_sales_data (sale_date, product_category, product_name, quantity, unit_price, total_amount, region, sales_rep) VALUES
('2024-12-01', 'Electronics', 'Laptop Pro', 5, 999.99, 4999.95, 'North', 'Alice'),
('2024-12-01', 'Electronics', 'Wireless Mouse', 20, 29.99, 599.80, 'South', 'Bob'),
('2024-12-02', 'Software', 'DataKru Pro License', 10, 199.00, 1990.00, 'East', 'Charlie'),
('2024-12-02', 'Electronics', 'Monitor 27"', 8, 349.99, 2799.92, 'West', 'Alice'),
('2024-12-03', 'Services', 'Data Consulting', 2, 2500.00, 5000.00, 'North', 'Diana'),
('2024-12-03', 'Software', 'Analytics Suite', 15, 99.00, 1485.00, 'South', 'Bob'),
('2024-12-04', 'Electronics', 'Keyboard Mechanical', 25, 79.99, 1999.75, 'East', 'Charlie'),
('2024-12-04', 'Services', 'Training Workshop', 1, 5000.00, 5000.00, 'West', 'Diana'),
('2024-12-05', 'Software', 'DataKru Pro License', 12, 199.00, 2388.00, 'North', 'Alice'),
('2024-12-05', 'Electronics', 'Laptop Pro', 3, 999.99, 2999.97, 'South', 'Bob'),
('2024-12-06', 'Electronics', 'USB Hub', 50, 24.99, 1249.50, 'East', 'Charlie'),
('2024-12-06', 'Services', 'Custom Integration', 1, 10000.00, 10000.00, 'West', 'Diana'),
('2024-12-07', 'Software', 'Analytics Suite', 20, 99.00, 1980.00, 'North', 'Alice'),
('2024-12-07', 'Electronics', 'Webcam HD', 30, 49.99, 1499.70, 'South', 'Bob');

-- Insert sample platform metrics
INSERT INTO platform_metrics_daily (metric_date, total_users, active_users, new_users, total_uploads, total_analyses, total_data_size_bytes) VALUES
('2024-12-01', 100, 45, 5, 120, 89, 1073741824),
('2024-12-02', 105, 52, 5, 145, 98, 1180000000),
('2024-12-03', 108, 48, 3, 132, 76, 1250000000),
('2024-12-04', 112, 55, 4, 167, 112, 1400000000),
('2024-12-05', 118, 62, 6, 189, 134, 1550000000),
('2024-12-06', 123, 58, 5, 156, 98, 1680000000),
('2024-12-07', 130, 71, 7, 210, 145, 1850000000);


-- =============================================================================
-- PERMISSIONS
-- =============================================================================

-- Grant metabase_user full access to analytics database
GRANT ALL PRIVILEGES ON datakru_analytics.* TO 'metabase_user'@'localhost';

-- Grant datakru application user access
-- (Replace 'datakru_app' with your actual app user if different)
-- GRANT ALL PRIVILEGES ON datakru.* TO 'datakru_app'@'localhost';
-- GRANT SELECT, INSERT, UPDATE ON datakru_analytics.* TO 'datakru_app'@'localhost';

FLUSH PRIVILEGES;

-- =============================================================================
-- VERIFICATION QUERIES
-- =============================================================================

-- Show all databases
SELECT '=== DATABASES ===' as info;
SHOW DATABASES LIKE 'datakru%';
SHOW DATABASES LIKE 'metabase';

-- Show tables in each database
SELECT '=== DATAKRU TABLES ===' as info;
SELECT TABLE_NAME, TABLE_ROWS, DATA_LENGTH 
FROM information_schema.TABLES 
WHERE TABLE_SCHEMA = 'datakru' 
ORDER BY TABLE_NAME;

SELECT '=== DATAKRU_ANALYTICS TABLES ===' as info;
SELECT TABLE_NAME, TABLE_ROWS, DATA_LENGTH 
FROM information_schema.TABLES 
WHERE TABLE_SCHEMA = 'datakru_analytics' 
ORDER BY TABLE_NAME;

SELECT '=== SAMPLE DATA CHECK ===' as info;
SELECT COUNT(*) as sales_records FROM datakru_analytics.sample_sales_data;
SELECT COUNT(*) as metrics_records FROM datakru_analytics.platform_metrics_daily;
