#!/usr/bin/env bash
# Non-destructive restore drill: verify latest gzip backup on PVC is readable.
# Usage: bash scripts/mysql_restore_drill.sh [namespace]
set -euo pipefail

NS="${1:-datakru-prod}"
export KUBECONFIG="${KUBECONFIG:-/etc/rancher/k3s/k3s.yaml}"

echo "=== MySQL restore drill (read-only) namespace=${NS} ==="

if ! kubectl -n "$NS" get pvc mysql-backup-pvc &>/dev/null; then
  echo "FAIL: mysql-backup-pvc not found. Apply mysql-backup manifests in ${NS}" >&2
  exit 1
fi

POD="restore-drill-$(date +%s)"
kubectl -n "$NS" run "$POD" --restart=Never --image=mysql:8.0 --overrides="$(cat <<'EOF'
{
  "spec": {
    "containers": [{
      "name": "drill",
      "image": "mysql:8.0",
      "command": ["/bin/bash", "-ec",
        "LATEST=$(ls -t /backups/datakru-mysql-*.sql.gz 2>/dev/null | head -1); if [[ -z \"$LATEST\" ]]; then echo FAIL no backups; exit 1; fi; gzip -t \"$LATEST\"; gunzip -c \"$LATEST\" | head -3; echo OK drill passed: $LATEST"
      ],
      "volumeMounts": [{"name": "b", "mountPath": "/backups"}]
    }],
    "volumes": [{"name": "b", "persistentVolumeClaim": {"claimName": "mysql-backup-pvc"}}]
  }
}
EOF
)"

for _ in $(seq 1 30); do
  phase=$(kubectl -n "$NS" get pod "$POD" -o jsonpath='{.status.phase}' 2>/dev/null || echo "")
  if [[ "$phase" == "Succeeded" || "$phase" == "Failed" ]]; then
    break
  fi
  sleep 2
done

kubectl -n "$NS" logs "$POD" || true
LOGS=$(kubectl -n "$NS" logs "$POD" 2>/dev/null || true)
kubectl -n "$NS" delete pod "$POD" --wait=false &>/dev/null || true

if echo "$LOGS" | grep -q "OK drill passed"; then
  echo "Restore drill: PASS — log row in docs/ops/MYSQL_BACKUP_RESTORE.md"
  exit 0
fi
echo "Restore drill: FAIL — trigger backup: kubectl -n ${NS} create job mysql-backup-now --from=cronjob/mysql-backup" >&2
exit 1
