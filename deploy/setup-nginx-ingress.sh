#!/bin/bash

# Setup NGINX Ingress Controller and Cert-Manager for DataKru
# This script sets up the necessary ingress controller and SSL certificates

set -e  # Exit on any error

echo "🔧 Setting up NGINX Ingress Controller and SSL certificates..."

# Install NGINX Ingress Controller
echo "Installing NGINX Ingress Controller..."
kubectl apply -f https://raw.githubusercontent.com/kubernetes/ingress-nginx/controller-v1.8.2/deploy/static/provider/cloud/deploy.yaml

# Wait for ingress controller to be ready
echo "Waiting for NGINX Ingress Controller to be ready..."
kubectl wait --namespace ingress-nginx \
  --for=condition=ready pod \
  --selector=app.kubernetes.io/component=controller \
  --timeout=300s

# Install cert-manager
echo "Installing cert-manager..."
kubectl apply -f https://github.com/cert-manager/cert-manager/releases/download/v1.13.2/cert-manager.yaml

# Wait for cert-manager to be ready
echo "Waiting for cert-manager to be ready..."
kubectl wait --namespace cert-manager \
  --for=condition=ready pod \
  --selector=app.kubernetes.io/component=controller \
  --timeout=300s

# Create ClusterIssuer for Let's Encrypt
echo "Creating Let's Encrypt ClusterIssuer..."
cat <<EOF | kubectl apply -f -
apiVersion: cert-manager.io/v1
kind: ClusterIssuer
metadata:
  name: letsencrypt-prod
spec:
  acme:
    server: https://acme-v02.api.letsencrypt.org/directory
    email: datakru2807@gmail.com  # Replace with your email
    privateKeySecretRef:
      name: letsencrypt-prod
    solvers:
    - http01:
        ingress:
          class: nginx
EOF

echo "✅ NGINX Ingress Controller and cert-manager setup completed!"
echo ""
echo "📝 Next steps:"
echo "1. Update the email in the ClusterIssuer"
echo "2. Update your domain in k8s/ingress.yaml"
echo "3. Point your domain's DNS to the LoadBalancer IP"
echo "4. Deploy your application with: ./deploy/deploy-to-k8s.sh"
echo ""
echo "🔍 Get LoadBalancer IP:"
echo "kubectl get svc -n ingress-nginx ingress-nginx-controller" 