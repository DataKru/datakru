#!/usr/bin/env bash
# MLflow Tracking UI (local). Run from repo root in a second terminal while python main.py runs.
set -euo pipefail
cd "$(dirname "$0")/.."
ROOT="$(pwd)"
if [[ -x ".venv/bin/mlflow" ]]; then
  MLFLOW=".venv/bin/mlflow"
elif command -v mlflow >/dev/null 2>&1; then
  MLFLOW="mlflow"
else
  echo "Install deps: pip install -r requirements.txt" >&2
  exit 1
fi
mkdir -p mlruns mlartifacts
echo "MLflow UI → http://127.0.0.1:5000/#/experiments"
echo "DataKru (dev) logs to the same server — set in .env:"
echo "  MLFLOW_TRACKING_URI=http://127.0.0.1:5000"
echo "Restart python main.py after changing .env"
exec "$MLFLOW" server \
  --backend-store-uri "file:${ROOT}/mlruns" \
  --default-artifact-root "${ROOT}/mlartifacts" \
  --host 127.0.0.1 \
  --port 5000
