#!/usr/bin/env bash
# Verify production security: secrets sourced from K8s, not defaults; TLS cert present.
# Run on the Hetzner node (or anywhere with prod kubeconfig):
#   export KUBECONFIG=/etc/rancher/k3s/k3s.yaml
#   ./scripts/verify_prod_security.sh

set -euo pipefail

NS="${NAMESPACE:-datakru-prod}"
DEPLOY="${DEPLOYMENT:-datakru-app}"
FAIL=0

fail() { echo "FAIL: $*" >&2; FAIL=1; }
ok() { echo "OK: $*"; }

echo "=== Prod security verify (namespace=${NS}) ==="

if ! kubectl -n "$NS" get deployment "$DEPLOY" &>/dev/null; then
  fail "deployment ${DEPLOY} not found in ${NS}"
  exit 1
fi

# SECRET_KEY and MySQL creds must come from secretKeyRef (not plain value)
for var in SECRET_KEY MYSQL_USER MYSQL_PASSWORD MYSQL_DATABASE; do
  src=$(kubectl -n "$NS" get deployment "$DEPLOY" -o json | \
    python3 -c "
import json,sys
name=sys.argv[1]
for c in json.load(sys.stdin)['spec']['template']['spec']['containers']:
  if c['name']!='datakru-app': continue
  for e in c.get('env',[]):
    if e.get('name')==name:
      print('secret' if 'secretKeyRef' in e.get('valueFrom',{}) else 'value')
      break
  else:
    print('missing')
" "$var")
  if [[ "$src" == "secret" ]]; then
    ok "${var} from secretKeyRef"
  else
    fail "${var} must use secretKeyRef (got: ${src})"
  fi
done

# Pod must not use default SECRET_KEY string
if kubectl -n "$NS" exec deploy/"$DEPLOY" -- printenv SECRET_KEY 2>/dev/null | grep -q 'your-secret-key-change-this-in-production'; then
  fail "SECRET_KEY is still the insecure default inside the pod"
else
  ok "SECRET_KEY is not the dev default"
fi

# Cookie / CORS env (after app-security-env patch applied)
for var in COOKIE_SECURE CORS_ALLOW_ORIGINS ENVIRONMENT; do
  val=$(kubectl -n "$NS" exec deploy/"$DEPLOY" -- printenv "$var" 2>/dev/null || true)
  if [[ -n "$val" ]]; then
    ok "${var}=${val}"
  else
    echo "WARN: ${var} not set in pod (apply k8s/overlays/prod/app-security-env.yaml on next deploy)"
  fi
done

# TLS for main site + observability ingress
for ing in datakru-ingress observability-ingress; do
  if kubectl -n "$NS" get ingress "$ing" &>/dev/null; then
    hosts=$(kubectl -n "$NS" get ingress "$ing" -o jsonpath='{.spec.tls[0].hosts}' 2>/dev/null || true)
    if [[ -n "$hosts" ]]; then
      ok "ingress ${ing} has TLS hosts: ${hosts}"
    else
      fail "ingress ${ing} has no TLS section"
    fi
  fi
done

if kubectl -n "$NS" get certificate 2>/dev/null | grep -q .; then
  kubectl -n "$NS" get certificate -o wide 2>/dev/null || true
else
  echo "WARN: no Certificate resources (cert-manager may use alternate setup)"
fi

echo ""
echo "=== Public marketing scan (no admin hostnames in repo blogs/) ==="
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
if grep -rE 'mlflow\.datakru|marquez\.datakru|metabase\.datakru' "$ROOT/blogs" "$ROOT/templates/marketing_home.html" 2>/dev/null; then
  fail "admin observability URLs found in public marketing/blog sources"
else
  ok "no mlflow/marquez/metabase admin URLs in blogs/ or marketing_home.html"
fi

echo ""
if [[ "$FAIL" -eq 0 ]]; then
  echo "All critical checks passed."
  exit 0
fi
echo "One or more checks failed."
exit 1
