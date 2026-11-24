#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")" && pwd)"
cd "$ROOT"
# Atlas local needs the parent app venv (FastAPI, DuckDB). Prefer it when present.
APP_VENV="$(cd "$ROOT/.." && pwd)/.venv/bin/python"
if [[ "$*" == *"--atlas-local"* ]] && [[ -x "$APP_VENV" ]]; then
  PY="$APP_VENV"
elif [[ -d .venv ]]; then
  PY=".venv/bin/python"
else
  python3 -m venv .venv
  .venv/bin/pip install -r requirements.txt
  .venv/bin/playwright install chromium
  PY=".venv/bin/python"
fi
# shellcheck disable=SC1091
[[ -f .env ]] && set -a && source .env && set +a
exec "$PY" -m qa_bot.runner "$@"
