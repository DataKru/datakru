#!/bin/bash

# DataKru Kubernetes Deployment Script
# This script deploys the DataKru application to a DigitalOcean Kubernetes cluster

set -e  # Exit on any error

echo "🚀 Deploying DataKru to Kubernetes..."

# Apply namespace first
echo "Creating namespace..."
kubectl apply -f k8s/namespace.yaml

# Apply secrets and configurations
echo "Applying secrets..."
kubectl apply -f k8s/mysql-secret.yaml
kubectl apply -f k8s/app-secret.yaml

# Apply persistent volume claims
echo "Creating persistent volumes..."
kubectl apply -f k8s/mysql-pvc.yaml
kubectl apply -f k8s/app-pvc.yaml

# Apply MySQL initialization script
echo "Creating MySQL initialization script..."
kubectl apply -f k8s/mysql-configmap.yaml

# Deploy MySQL
echo "Deploying MySQL database..."
kubectl apply -f k8s/mysql-deployment.yaml
kubectl apply -f k8s/mysql-service.yaml

# Wait for MySQL to be ready
echo "Waiting for MySQL to be ready..."
kubectl wait --for=condition=available --timeout=300s deployment/mysql -n datakru

# Initialize database with tables and default users
# echo "Initializing database..."
# kubectl apply -f k8s/db-init-job.yaml
# kubectl wait --for=condition=complete --timeout=180s job/datakru-db-init -n datakru

# Deploy the application
echo "Deploying DataKru application..."
kubectl apply -f k8s/app-deployment.yaml
kubectl apply -f k8s/app-service.yaml

# Wait for application to be ready
echo "Waiting for application to be ready..."
kubectl wait --for=condition=available --timeout=300s deployment/datakru-app -n datakru

# Apply ingress (requires nginx-ingress controller)
echo "Applying ingress..."
kubectl apply -f k8s/ingress.yaml

echo "✅ Deployment completed!"
echo ""
echo "📊 Checking deployment status..."
kubectl get pods -n datakru
echo ""
kubectl get services -n datakru
echo ""
echo "🌐 Access your application:"
echo "Internal: kubectl port-forward -n datakru svc/datakru-app-service 8080:80"
echo "External: https://datakru.yourdomain.com (after DNS setup)"
echo ""
echo "📝 Useful commands:"
echo "View logs: kubectl logs -f deployment/datakru-app -n datakru"
echo "View pods: kubectl get pods -n datakru"
echo "Describe app: kubectl describe deployment datakru-app -n datakru"
echo ""
echo "🔧 Database initialization:"
echo "The database will be created automatically by MySQL."
echo "You can manually initialize tables later if needed." 