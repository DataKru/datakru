#!/bin/bash

# Manual Database Initialization Script
# Use this script to initialize or reset the database

set -e

echo "🔧 Manual Database Initialization for DataKru"
echo "=============================================="

# Check if we're connected to the cluster
if ! kubectl get namespace datakru >/dev/null 2>&1; then
    echo "❌ Error: Not connected to DataKru cluster or namespace doesn't exist"
    echo "Please run the main deployment script first: ./deploy/deploy-to-k8s.sh"
    exit 1
fi

# Check if MySQL is running
echo "🔍 Checking MySQL status..."
if ! kubectl get deployment mysql -n datakru >/dev/null 2>&1; then
    echo "❌ Error: MySQL deployment not found"
    echo "Please deploy MySQL first: kubectl apply -f k8s/mysql-deployment.yaml"
    exit 1
fi

# Wait for MySQL to be ready
echo "⏳ Waiting for MySQL to be ready..."
kubectl wait --for=condition=available --timeout=120s deployment/mysql -n datakru

# Delete existing init job if it exists
echo "🗑️  Cleaning up previous initialization job..."
kubectl delete job datakru-db-init -n datakru --ignore-not-found=true

# Apply the initialization job
echo "🚀 Running database initialization..."
kubectl apply -f k8s/db-init-job.yaml

# Wait for completion
echo "⏳ Waiting for database initialization to complete..."
kubectl wait --for=condition=complete --timeout=180s job/datakru-db-init -n datakru

# Show the job status
echo "✅ Database initialization completed!"
echo ""
echo "📊 Job Status:"
kubectl get job datakru-db-init -n datakru

echo ""
echo "📋 Job Logs:"
kubectl logs job/datakru-db-init -n datakru

echo ""
echo "🎉 Database is ready with the following default users:"
echo "👤 admin / admin123 (Administrator)"
echo "👤 testuser / testuser123 (Regular User)"
echo ""
echo "🌐 You can now access your application!"

# Optional: Test database connection
read -p "Do you want to test the database connection? (y/n): " -n 1 -r
echo
if [[ $REPLY =~ ^[Yy]$ ]]; then
    echo "🔗 Testing database connection..."
    kubectl exec -it deployment/mysql -n datakru -- mysql -u dataeng_user -p$(kubectl get secret mysql-secret -n datakru -o jsonpath='{.data.password}' | base64 -d) -e "USE dataengineering_db; SELECT COUNT(*) as user_count FROM users; SHOW TABLES;"
fi 