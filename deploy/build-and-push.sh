#!/bin/bash

# DataKru Application Build and Push Script
# This script builds the Docker image and pushes it to DigitalOcean Container Registry

set -e  # Exit on any error

# Configuration
REGISTRY_NAME="datakru"  # Replace with your DO registry name
IMAGE_NAME="datakru-app"
VERSION=${1:-latest}
FULL_IMAGE_NAME="registry.digitalocean.com/${REGISTRY_NAME}/${IMAGE_NAME}:${VERSION}"

echo "🏗️  Building DataKru Application..."
echo "Image: ${FULL_IMAGE_NAME}"

# Build the Docker image
echo "Building Docker image..."
docker build -f Dockerfile.prod -t ${FULL_IMAGE_NAME} .

# Login to DigitalOcean Registry (requires doctl to be configured)
echo "Logging into DigitalOcean Container Registry..."
doctl registry login

# Push the image
echo "Pushing image to registry..."
docker push ${FULL_IMAGE_NAME}

echo "✅ Successfully built and pushed: ${FULL_IMAGE_NAME}"
echo ""
echo "Next steps:"
echo "1. Update k8s/app-deployment.yaml with the new image name"
echo "2. Run: ./deploy/deploy-to-k8s.sh" 