#!/usr/bin/env bash
# Production smoke (run after deploy or from CI). Requires HTTPS reachability.
set -euo pipefail

BASE="${BASE_URL:-https://datakru.com}"
FAIL=0
fail() { echo "FAIL: $*" >&2; FAIL=1; }
ok() { echo "OK: $*"; }

code() {
  curl -sS -o /dev/null -w "%{http_code}" --max-time 20 "$1"
}

echo "=== Prod smoke ${BASE} ==="

c="$(code "${BASE}/health")"
[[ "$c" == "200" ]] || fail "/health → ${c}"
[[ "$c" == "200" ]] && ok "/health 200"

body="$(curl -fsS --max-time 20 "${BASE}/health")"
echo "$body" | grep -q 'healthy' && ok "health body" || fail "health body missing 'healthy'"

# Deep check — expected after health-router deploy; warn-only until then
db_code="$(code "${BASE}/health/db")"
if [[ "$db_code" == "200" ]]; then
  ok "/health/db 200"
elif [[ "$db_code" == "404" ]]; then
  echo "NOTE: /health/db not deployed yet (404) — ship health router image"
else
  fail "/health/db → ${db_code}"
fi

for path in / /pricing /privacy /terms /support /docs; do
  c="$(code "${BASE}${path}")"
  [[ "$c" == "200" ]] || fail "${path} → ${c}"
  [[ "$c" == "200" ]] && ok "${path} 200"
done

html="$(curl -fsS --max-time 20 "${BASE}/docs")"
echo "$html" | grep -q 'get-started' && ok "/docs stranger guide" || fail "/docs missing get-started"

c="$(code "${BASE}/auth/login")"
[[ "$c" == "200" ]] || fail "/auth/login → ${c}"
[[ "$c" == "200" ]] && ok "/auth/login 200"

if [[ "$FAIL" -eq 0 ]]; then
  echo "Prod smoke passed."
  exit 0
fi
echo "Prod smoke failed."
exit 1
