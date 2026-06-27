#!/usr/bin/env bash
# Validate the marketing home + static assets against a running FastAPI app.
# Usage:
#   Terminal A: cd dataengineeringapp && uvicorn app.main:app --reload --port 8000
#   Terminal B: ./scripts/validate_marketing_local.sh

set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
BASE="${BASE_URL:-http://127.0.0.1:8000}"

fail() { echo "FAIL: $*" >&2; exit 1; }

code() {
  curl -sS -o /dev/null -w "%{http_code}" "$1"
}

echo "Checking $BASE (set BASE_URL to override)..."
[[ -f static/brand/tokens.css ]] || fail "missing static/brand/tokens.css — copy from redesign/datakru-redesign/brand/tokens.css"
[[ -f templates/marketing_home.html ]] || fail "missing templates/marketing_home.html"

h="$(code "$BASE/health")"
[[ "$h" == "200" ]] || fail "/health returned $h (is uvicorn running on $BASE?)"

for path in / /static/brand/tokens.css; do
  c="$(code "$BASE$path")"
  [[ "$c" == "200" ]] || fail "$path returned $c"
done

r="$(code "$BASE/tools")"
[[ "$r" == "302" ]] || fail "/tools should redirect (302), got $r"

echo "OK: home, tokens CSS, /tools redirect, health."
