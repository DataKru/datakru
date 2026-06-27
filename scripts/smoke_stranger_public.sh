#!/usr/bin/env bash
# Public stranger path pages (no login). Run after deploy.
set -euo pipefail
BASE="${BASE_URL:-https://datakru.com}"
FAIL=0
fail() { echo "FAIL: $*" >&2; FAIL=1; }
ok() { echo "OK: $*"; }

body() { curl -fsS --max-time 25 "$1"; }

echo "=== Stranger public paths ${BASE} ==="

html="$(body "${BASE}/docs")"
echo "$html" | grep -q 'id="get-started"' && ok "/docs has get-started" || fail "/docs missing stranger guide"
echo "$html" | grep -q 'First 15 minutes' && ok "/docs 15-min copy" || fail "/docs missing 15-min heading"

html="$(body "${BASE}/support")"
echo "$html" | grep -q '/docs#get-started' && ok "/support links guide" || fail "/support missing guide link"

for path in /auth/register /pricing; do
  code=$(curl -sS -o /dev/null -w "%{http_code}" "${BASE}${path}")
  [[ "$code" == "200" ]] && ok "${path} 200" || fail "${path} → ${code}"
done

if [[ "$FAIL" -eq 0 ]]; then
  echo "Stranger public smoke passed."
  exit 0
fi
exit 1
