#!/bin/bash

# DataKru Quick Setup Script
# This script helps you configure the deployment files with your specific settings

set -e

echo "🚀 DataKru Quick Setup for DigitalOcean Kubernetes"
echo "================================================="
echo ""

# Get user inputs with better guidance
echo "📦 Container Registry Setup:"
echo "Enter ONLY the registry name (not the full URL)"
echo "Example: If your registry is 'registry.digitalocean.com/my-registry'"
echo "Enter just: my-registry"
echo ""
read -p "Enter your DigitalOcean Container Registry name: " REGISTRY_NAME

echo ""
echo "🌐 Domain Setup:"
echo "Enter your domain name (must be a domain you own)"
echo "Example: datakru.mycompany.com"
echo ""
read -p "Enter your domain name: " DOMAIN_NAME

echo ""
echo "📧 SSL Certificate Setup:"
echo "Enter your email for Let's Encrypt SSL certificates"
echo ""
read -p "Enter your email for SSL certificates: " EMAIL

echo ""
echo "🔐 Database Security:"
echo "Enter secure passwords for your MySQL database"
echo ""
read -p "Enter your desired MySQL root password: " MYSQL_ROOT_PASSWORD
read -p "Enter your desired MySQL user password: " MYSQL_USER_PASSWORD

echo ""
echo "🎫 Application Security:"
echo "Enter a secure JWT secret key for user authentication"
echo ""
read -p "Enter a secure JWT secret key: " JWT_SECRET

echo ""
echo "🔧 Updating configuration files..."

# Update registry name in build script (using | as delimiter to handle slashes)
sed -i.bak "s|REGISTRY_NAME=\"your-registry-name\"|REGISTRY_NAME=\"$REGISTRY_NAME\"|" deploy/build-and-push.sh

# Update domain in ingress (using | as delimiter to handle dots)
sed -i.bak "s|datakru.yourdomain.com|$DOMAIN_NAME|g" k8s/ingress.yaml

# Update email in nginx setup script (using | as delimiter to handle @ symbol)
sed -i.bak "s|your-email@example.com|$EMAIL|" deploy/setup-nginx-ingress.sh

# Generate base64 encoded secrets
MYSQL_ROOT_PASSWORD_B64=$(echo -n "$MYSQL_ROOT_PASSWORD" | base64)
MYSQL_USER_PASSWORD_B64=$(echo -n "$MYSQL_USER_PASSWORD" | base64)
JWT_SECRET_B64=$(echo -n "$JWT_SECRET" | base64)

# Update MySQL secrets
sed -i.bak "s/root-password: cGFzc3dvcmQ=/root-password: $MYSQL_ROOT_PASSWORD_B64/" k8s/mysql-secret.yaml
sed -i.bak "s/password: ZGF0YWVuZ19wYXNz/password: $MYSQL_USER_PASSWORD_B64/" k8s/mysql-secret.yaml

# Update app secrets
sed -i.bak "s/secret-key: eW91ci1zdXBlci1zZWNyZXQta2V5LWNoYW5nZS10aGlzLWluLXByb2R1Y3Rpb24tZGF0YWtydS0yMDI0/secret-key: $JWT_SECRET_B64/" k8s/app-secret.yaml

# Update deployment image reference
FULL_IMAGE_NAME="registry.digitalocean.com/$REGISTRY_NAME/datakru-app:latest"
sed -i.bak "s|image: your-registry/datakru-app:latest|image: $FULL_IMAGE_NAME|" k8s/app-deployment.yaml

# Clean up backup files
rm -f deploy/*.bak k8s/*.bak

echo "✅ Configuration completed!"
echo ""
echo "📝 Summary of changes:"
echo "- Registry: $REGISTRY_NAME"
echo "- Domain: $DOMAIN_NAME"
echo "- Email: $EMAIL"
echo "- Docker image: $FULL_IMAGE_NAME"
echo ""
echo "🔐 Security note: Your passwords and secrets have been encoded and stored in the k8s/ files."
echo ""
echo "🚀 Next steps:"
echo "1. Verify your DigitalOcean CLI is configured: doctl account get"
echo "2. Create your container registry: doctl registry create $REGISTRY_NAME"
echo "3. Create your Kubernetes cluster (see DEPLOYMENT_GUIDE.md)"
echo "4. Run: ./deploy/build-and-push.sh"
echo "5. Run: ./deploy/setup-nginx-ingress.sh"
echo "6. Run: ./deploy/deploy-to-k8s.sh"
echo ""
echo "📖 For detailed instructions, see DEPLOYMENT_GUIDE.md" 