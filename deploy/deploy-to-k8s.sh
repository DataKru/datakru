#!/bin/bash
# DataKru Kubernetes deployment (Hetzner: prod overlay)
# Usage: ./deploy/deploy-to-k8s.sh [prod]
# Dev overlay (dev.datakru.com) is deferred — see docs/ops/DEV_ENVIRONMENT_DEFERRED.md

set -e

# Force Hetzner kubeconfig (ignore default ~/.kube/config which may point at GKE/DO)
if [[ -f "$HOME/.kube/config-hetzner-datakru" ]]; then
  export KUBECONFIG="$HOME/.kube/config-hetzner-datakru"
else
  echo "Warning: ~/.kube/config-hetzner-datakru not found. Using default KUBECONFIG."
fi

ENV="${1:-prod}"
if [[ "$ENV" == "dev" ]]; then
  echo "Dev/staging is not used in the current release path."
  echo "Deploy prod only, or see docs/ops/DEV_ENVIRONMENT_DEFERRED.md to revive k8s/overlays/dev later."
  exit 1
fi
if [[ "$ENV" != "prod" ]]; then
  echo "Usage: $0 [prod]"
  exit 1
fi

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
APP_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
cd "$APP_ROOT"

echo "Deploying DataKru to $ENV (namespace: datakru-$ENV)..."
kubectl apply -k "k8s/overlays/$ENV"

echo "Waiting for rollout..."
kubectl rollout status deployment/datakru-app -n "datakru-$ENV" --timeout=300s 2>/dev/null || true

echo "Pods:"
kubectl get pods -n "datakru-$ENV"
echo ""
echo "Ingress:"
kubectl get ingress -n "datakru-$ENV"
echo ""
echo "Prod: https://datakru.com"
echo "Done."
