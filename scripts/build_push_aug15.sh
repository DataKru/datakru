#!/usr/bin/env bash
# Build + push DataKru app + voice for Aug 15 deploy.
# Run on your Mac (not SSH), from repo root, with Docker Desktop running.
set -euo pipefail

cd "$(dirname "$0")/.."

if ! docker info >/dev/null 2>&1; then
  echo "Docker daemon is not running. Open Docker Desktop, wait until it is green, then re-run:"
  echo "  bash scripts/build_push_aug15.sh"
  exit 1
fi

REGISTRY="${REGISTRY:-iamaditya010}"
APP_VERSION="v$(tr -d '[:space:]' < deploy/RELEASE_VERSION)"
TAG="${APP_VERSION}"
GIT_TAG="release-$(date +%Y%m%d)-$(git rev-parse --short HEAD)"

echo "========================================"
echo "REGISTRY=${REGISTRY}"
echo "TAG=${TAG}"
echo "GIT_TAG=${GIT_TAG}   ← use THIS on the server for set image"
echo "========================================"

echo ""
echo "==> Building app (linux/amd64)…"
docker build --platform linux/amd64 -f Dockerfile.prod \
  --build-arg PYTHON_IMAGE=python:3.11-slim-bookworm \
  --build-arg PLATFORM_BUNDLE=2026.06.2 \
  -t "${REGISTRY}/datakru-app:${TAG}" \
  -t "${REGISTRY}/datakru-app:${GIT_TAG}" .

echo ""
echo "==> Building voice service (linux/amd64)…"
docker build --platform linux/amd64 -f services/voice_service/Dockerfile \
  -t "${REGISTRY}/datakru-voice-service:${TAG}" \
  -t "${REGISTRY}/datakru-voice-service:${GIT_TAG}" .

echo ""
echo "==> Pushing…"
docker push "${REGISTRY}/datakru-app:${TAG}"
docker push "${REGISTRY}/datakru-app:${GIT_TAG}"
docker push "${REGISTRY}/datakru-voice-service:${TAG}"
docker push "${REGISTRY}/datakru-voice-service:${GIT_TAG}"

echo ""
echo "========================================"
echo "PUSH DONE. Copy TAG=${GIT_TAG}"
echo ""
echo "On the server (SSH), paste:"
echo ""
cat <<EOF
export KUBECONFIG=/etc/rancher/k3s/k3s.yaml
export TAG=${GIT_TAG}

kubectl -n datakru-prod set image deployment/datakru-app \\
  datakru-app=iamaditya010/datakru-app:\${TAG}

kubectl -n datakru-prod set image deployment/datakru-voice-service \\
  datakru-voice-service=iamaditya010/datakru-voice-service:\${TAG}

# Attach Sarvam key (secret already created)
kubectl -n datakru-prod set env deployment/datakru-voice-service \\
  SARVAM_API_KEY="\$(kubectl -n datakru-prod get secret sarvam-secret -o jsonpath='{.data.api-key}' | base64 -d)"

kubectl -n datakru-prod rollout status deployment/datakru-app --timeout=300s
kubectl -n datakru-prod rollout status deployment/datakru-voice-service --timeout=300s

curl -fsS https://datakru.com/health; echo
curl -fsS https://datakru.com/voice-api/status; echo
curl -fsS https://datakru.com/api/platform/version; echo
EOF
echo "========================================"
echo "${GIT_TAG}" > /tmp/datakru_last_git_tag.txt
echo "Saved TAG to /tmp/datakru_last_git_tag.txt"
