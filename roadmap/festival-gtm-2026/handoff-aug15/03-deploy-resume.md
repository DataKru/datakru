# Deploy resume — app (and voice if needed)

Server: `ssh root@95.217.134.72`  
Namespace: `datakru-prod`  
Registry: `iamaditya010`

## App only (welcome email / site changes)

### Mac
```bash
cd /Users/iamaditya010/Documents/Code/dataengineeringapp
# Docker Desktop running
export REGISTRY=iamaditya010
export GIT_TAG=release-$(date +%Y%m%d)-$(git rev-parse --short HEAD)-mail
echo "TAG=$GIT_TAG"

docker build --platform linux/amd64 -f Dockerfile.prod \
  --build-arg PYTHON_IMAGE=python:3.11-slim-bookworm \
  --build-arg PLATFORM_BUNDLE=2026.06.2 \
  -t ${REGISTRY}/datakru-app:${GIT_TAG} .

docker push ${REGISTRY}/datakru-app:${GIT_TAG}
```

Or: `bash scripts/build_push_aug15.sh` (builds app **and** voice).

### Server
```bash
export KUBECONFIG=/etc/rancher/k3s/k3s.yaml
export TAG=PASTE_GIT_TAG_HERE

kubectl -n datakru-prod set image deployment/datakru-app \
  datakru-app=iamaditya010/datakru-app:${TAG}

kubectl -n datakru-prod rollout status deployment/datakru-app --timeout=300s
```

## Voice (only if voice code changed)
```bash
# Mac: build/push datakru-voice-service with same GIT_TAG
# Server:
# First apply updated manifests (voice-cache-pvc + Sarvam HTTPS egress):
kubectl apply -k k8s/overlays/prod

kubectl -n datakru-prod set image deployment/datakru-voice-service \
  datakru-voice-service=iamaditya010/datakru-voice-service:${TAG}

# Ensure Sarvam env still set:
kubectl -n datakru-prod set env deployment/datakru-voice-service \
  SARVAM_API_KEY="$(kubectl -n datakru-prod get secret sarvam-secret -o jsonpath='{.data.api-key}' | base64 -d)"

kubectl -n datakru-prod rollout status deployment/datakru-voice-service --timeout=300s
```

## Last known good tag
`release-20260814-3685ebd` — app + voice (pre–professional-email polish).

Full detail: `docs/DEPLOY_QUICK.md`
