#!/usr/bin/env bash
# Prints the survive-restart checklist. Full curl/kubectl steps need founder cookies + cluster access.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cat <<'EOF'
DataKru — job survive-restart smoke
=====================================
Follow: docs/ops/JOB_SURVIVE_RESTART.md

Quick cluster check (requires kubeconfig for datakru-prod):
EOF

if command -v kubectl >/dev/null 2>&1; then
  kubectl -n datakru-prod get pods -l 'app in (redis,datakru-worker,datakru-app)' 2>/dev/null \
    || echo "(kubectl: cannot reach datakru-prod — run when connected to the cluster)"
else
  echo "(kubectl not installed on this machine)"
fi

echo
echo "Doc: $ROOT/docs/ops/JOB_SURVIVE_RESTART.md"
