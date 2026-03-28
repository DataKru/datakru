#!/bin/bash
# DataKru Kubernetes deployment (Hetzner: base + overlays)
# Usage: ./deploy/deploy-to-k8s.sh [dev|prod]
# Uses Hetzner kubeconfig so kubectl never talks to GKE/DO.

set -e

# Force Hetzner kubeconfig (ignore default ~/.kube/config which may point at GKE/DO)
if [[ -f "$HOME/.kube/config-hetzner-datakru" ]]; then
  export KUBECONFIG="$HOME/.kube/config-hetzner-datakru"
else
  echo "Warning: ~/.kube/config-hetzner-datakru not found. Using default KUBECONFIG."
fi

ENV="${1:-prod}"
if [[ "$ENV" != "dev" && "$ENV" != "prod" ]]; then
  echo "Usage: $0 [dev|prod]"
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
if [[ "$ENV" == "prod" ]]; then
  echo "Prod: https://datakru.com"
else
  echo "Dev:  https://dev.datakru.com"
fi
echo "Done."
