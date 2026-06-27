# Operations (prod reliability)

| Doc | Purpose |
|-----|---------|
| [MYSQL_BACKUP_RESTORE.md](MYSQL_BACKUP_RESTORE.md) | Daily CronJob, restore drill, log table |
| [UPTIME_MONITORING.md](UPTIME_MONITORING.md) | External `/health` monitor |
| [DEPLOY_LOG.md](DEPLOY_LOG.md) | Prod image history |
| [../PROD_SECURITY_VERIFICATION.md](../PROD_SECURITY_VERIFICATION.md) | Secrets, TLS, cookies |

Scripts (repo root):

```bash
bash scripts/smoke_staging.sh    # before prod
bash scripts/smoke_prod.sh
bash scripts/verify_reliability.sh
bash scripts/mysql_restore_drill.sh datakru-prod
```
