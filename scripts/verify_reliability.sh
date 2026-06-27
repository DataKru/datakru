#!/usr/bin/env bash
# Tier 1 reliability checks (run on VM with KUBECONFIG or from Mac with cluster access).
set -euo pipefail

NS="${NAMESPACE:-datakru-prod}"
export KUBECONFIG="${KUBECONFIG:-/etc/rancher/k3s/k3s.yaml}"
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
FAIL=0
fail() { echo "FAIL: $*" >&2; FAIL=1; }
ok() { echo "OK: $*"; }

echo "=== Reliability verify (namespace=${NS}) ==="

if kubectl -n "$NS" get cronjob mysql-backup &>/dev/null; then
  ok "mysql-backup CronJob exists"
  last=$(kubectl -n "$NS" get jobs -l app=mysql-backup --sort-by=.metadata.creationTimestamp -o name 2>/dev/null | tail -1)
  if [[ -n "$last" ]]; then
    ok "recent backup job: ${last}"
  else
    echo "WARN: no backup Job yet — run: kubectl -n ${NS} create job mysql-backup-now --from=cronjob/mysql-backup"
  fi
else
  fail "mysql-backup CronJob missing — apply k8s/base/mysql-backup-*.yaml"
fi

if [[ -x "$ROOT/scripts/smoke_prod.sh" ]]; then
  bash "$ROOT/scripts/smoke_prod.sh" && ok "smoke_prod.sh" || fail "smoke_prod.sh"
fi

echo ""
echo "Manual: UptimeRobot on https://datakru.com/health — see docs/ops/UPTIME_MONITORING.md"
echo "Manual: log restore drill in docs/ops/MYSQL_BACKUP_RESTORE.md"

if [[ "$FAIL" -eq 0 ]]; then
  echo "Automated reliability checks passed."
  exit 0
fi
exit 1
