#!/usr/bin/env bash
# Staging smoke — run before each prod tag (Tier 1 gate).
set -euo pipefail

BASE="${STAGING_URL:-https://dev.datakru.com}"
FAIL=0
fail() { echo "FAIL: $*" >&2; FAIL=1; }
ok() { echo "OK: $*"; }

code() {
  curl -sS -o /dev/null -w "%{http_code}" --max-time 25 "$1"
}

echo "=== Staging smoke ${BASE} ==="

c="$(code "${BASE}/health")"
if [[ "$c" == "200" ]]; then
  ok "/health 200"
else
  fail "/health → ${c} (is dev.datakru.com deployed?)"
fi

for path in / /pricing /auth/login; do
  c="$(code "${BASE}${path}")"
  [[ "$c" == "200" ]] || fail "${path} → ${c}"
  [[ "$c" == "200" ]] && ok "${path} 200"
done

if [[ "$FAIL" -eq 0 ]]; then
  echo "Staging smoke passed — OK to promote prod tag."
  exit 0
fi
echo "Staging smoke failed — fix dev before prod."
exit 1
