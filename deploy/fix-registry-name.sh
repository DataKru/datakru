#!/bin/bash

# Fix Registry Name Script
# This script fixes the registry configuration based on what you actually entered

echo "🔧 Registry Name Fixer"
echo "======================"
echo ""

echo "I see you entered: registry.digitalocean.com/datakru"
echo "This should be split into:"
echo "- Registry URL: registry.digitalocean.com"  
echo "- Registry Name: datakru"
echo ""

# Extract registry name from full URL
FULL_REGISTRY="registry.digitalocean.com/datakru"
REGISTRY_NAME="datakru"

echo "🔧 Fixing configuration files..."

# Update build script with correct registry name
sed -i.bak "s|REGISTRY_NAME=\"your-registry-name\"|REGISTRY_NAME=\"$REGISTRY_NAME\"|" deploy/build-and-push.sh

# Update deployment with correct full image name
FULL_IMAGE_NAME="$FULL_REGISTRY/datakru-app:latest"
sed -i.bak "s|image: your-registry/datakru-app:latest|image: $FULL_IMAGE_NAME|" k8s/app-deployment.yaml

# Also update the init job image
sed -i.bak "s|image: registry.digitalocean.com/your-registry/datakru-app:latest|image: $FULL_IMAGE_NAME|" k8s/db-init-job.yaml

# Clean up backup files
rm -f deploy/*.bak k8s/*.bak

echo "✅ Fixed registry configuration!"
echo ""
echo "📝 Summary:"
echo "- Registry Name: $REGISTRY_NAME"
echo "- Full Image: $FULL_IMAGE_NAME"
echo "- Domain: datakru.com"
echo "- Email: datakru2807@gmail.com"
echo ""
echo "🚀 You can now proceed with:"
echo "1. Create your registry: doctl registry create $REGISTRY_NAME"
echo "2. Build and push: ./deploy/build-and-push.sh"
echo "3. Deploy: ./deploy/deploy-to-k8s.sh" 