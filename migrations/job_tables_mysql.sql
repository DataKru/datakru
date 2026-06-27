-- MySQL DDL for unified jobs (no self-FK on parent_job_id).
-- Run via: migrations/run_job_tables_mysql.py (uses MYSQL_* / DATABASE_URL)

SET FOREIGN_KEY_CHECKS = 0;
DROP TABLE IF EXISTS job_artifacts;
DROP TABLE IF EXISTS job_logs;
DROP TABLE IF EXISTS jobs;
SET FOREIGN_KEY_CHECKS = 1;

CREATE TABLE jobs (
    id INT NOT NULL AUTO_INCREMENT,
    job_id VARCHAR(36) NOT NULL,
    job_type VARCHAR(64) NOT NULL,
    status VARCHAR(32) NOT NULL DEFAULT 'pending',
    user_id INT NOT NULL,
    parent_job_id VARCHAR(36) NULL,
    parameters JSON NOT NULL,
    result_summary JSON NULL,
    error_message TEXT NULL,
    triggered_by VARCHAR(32) NOT NULL DEFAULT 'api',
    progress_message VARCHAR(255) NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    started_at DATETIME NULL,
    completed_at DATETIME NULL,
    duration_seconds FLOAT NULL,
    PRIMARY KEY (id),
    UNIQUE KEY uq_jobs_job_id (job_id),
    KEY ix_jobs_job_type (job_type),
    KEY ix_jobs_status (status),
    KEY ix_jobs_user_id (user_id),
    KEY ix_jobs_parent_job_id (parent_job_id),
    CONSTRAINT fk_jobs_user_id FOREIGN KEY (user_id) REFERENCES users (id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE job_logs (
    id INT NOT NULL AUTO_INCREMENT,
    job_id VARCHAR(36) NOT NULL,
    level VARCHAR(16) NOT NULL DEFAULT 'info',
    message TEXT NOT NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (id),
    KEY ix_job_logs_job_id (job_id),
    CONSTRAINT fk_job_logs_job_id FOREIGN KEY (job_id) REFERENCES jobs (job_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE job_artifacts (
    id INT NOT NULL AUTO_INCREMENT,
    job_id VARCHAR(36) NOT NULL,
    name VARCHAR(128) NOT NULL,
    kind VARCHAR(64) NOT NULL,
    uri VARCHAR(1024) NOT NULL,
    media_type VARCHAR(128) NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (id),
    KEY ix_job_artifacts_job_id (job_id),
    CONSTRAINT fk_job_artifacts_job_id FOREIGN KEY (job_id) REFERENCES jobs (job_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
