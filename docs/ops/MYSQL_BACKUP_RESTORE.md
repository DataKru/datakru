# MySQL backup and restore (Kubernetes)

## Automated backup

Manifests: [`k8s/base/mysql-backup-cronjob.yaml`](../../k8s/base/mysql-backup-cronjob.yaml), PVC [`mysql-backup-pvc.yaml`](../../k8s/base/mysql-backup-pvc.yaml).

- **Schedule:** daily 03:00 UTC (`0 3 * * *`)
- **Target:** `mysql-service:3306`, all databases
- **Storage:** PVC `mysql-backup-pvc` → `/backups/datakru-mysql-YYYYMMDD-HHMMSSZ.sql.gz`
- **Retention:** delete files older than 14 days

### Apply (prod)

```bash
export KUBECONFIG=/etc/rancher/k3s/k3s.yaml
kubectl apply -f k8s/base/mysql-backup-pvc.yaml -n datakru-prod
kubectl apply -f k8s/base/mysql-backup-cronjob.yaml -n datakru-prod
```

Or copy manifests to the server and apply, or `kubectl apply -k k8s/overlays/prod` from a git checkout.

### Verify backup ran

```bash
kubectl -n datakru-prod get cronjob mysql-backup
kubectl -n datakru-prod get jobs -l app=mysql-backup --sort-by=.metadata.creationTimestamp | tail -3
kubectl -n datakru-prod run backup-list --rm -it --restart=Never \
  --image=busybox:1.36 \
  --overrides='{"spec":{"containers":[{"name":"b","image":"busybox:1.36","command":["ls","-la","/backups"],"volumeMounts":[{"name":"v","mountPath":"/backups"}]}],"volumes":[{"name":"v","persistentVolumeClaim":{"claimName":"mysql-backup-pvc"}}]}}' \
  -- ls -la /backups
```

Trigger a one-off backup immediately:

```bash
kubectl -n datakru-prod create job mysql-backup-manual-$(date +%s) --from=cronjob/mysql-backup
kubectl -n datakru-prod logs -l job-name=mysql-backup-manual-... --tail=50
```

## Restore drill (non-destructive check)

Proves a backup file is readable gzip + valid SQL header **without** overwriting prod data.

```bash
bash scripts/mysql_restore_drill.sh datakru-prod
```

## Full restore (break-glass only)

**This overwrites MySQL data.** Maintenance window required.

1. Scale app to 0: `kubectl -n datakru-prod scale deployment/datakru-app --replicas=0`
2. Pick backup file from PVC (see list above).
3. Restore into mysql pod (example — adjust filename):

```bash
BACKUP=datakru-mysql-20260627-030001Z.sql.gz
kubectl -n datakru-prod exec -i statefulset/mysql -- bash -c \
  'gunzip -c | mysql -uroot -p"$MYSQL_ROOT_PASSWORD"' < /path/on/node/or/copy-via-pod ...
```

Prefer copying backup into mysql pod first:

```bash
kubectl -n datakru-prod cp /tmp/${BACKUP} mysql-0:/tmp/${BACKUP}
kubectl -n datakru-prod exec mysql-0 -- bash -c \
  "gunzip -c /tmp/${BACKUP} | mysql -uroot -p\"\$MYSQL_ROOT_PASSWORD\""
```

4. Scale app back up and run smoke: `bash scripts/smoke_prod.sh`

## Restore drill log

| Date (UTC) | Who | Namespace | Backup file tested | Result | Notes |
|------------|-----|-----------|-------------------|--------|-------|
| 2026-06-27 | founder | datakru-prod | datakru-mysql-20260627-143353Z.sql.gz | pass | `mysql_restore_drill.sh` — gzip + dump header OK |
