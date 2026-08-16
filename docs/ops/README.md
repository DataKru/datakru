# Operations (prod reliability)

| Doc | Purpose |
|-----|---------|
| [MYSQL_BACKUP_RESTORE.md](MYSQL_BACKUP_RESTORE.md) | Daily CronJob, restore drill, log table |
| [P0_KNOWN_ISSUES.md](P0_KNOWN_ISSUES.md) | Tier 1 P0 register |
| [UPTIME_MONITORING.md](UPTIME_MONITORING.md) | External `/health` monitor |
| [SMTP_BREVO.md](SMTP_BREVO.md) | Brevo SMTP — welcome email + consulting alerts |
| [JOB_QUEUE.md](JOB_QUEUE.md) | Redis + RQ worker (async jobs survive app restart) |
| [INCIDENT_TEMPLATE.md](INCIDENT_TEMPLATE.md) | Investigating / update / fixed paste templates |
| [P0_FOUNDER_CHECKLIST.md](P0_FOUNDER_CHECKLIST.md) | SMTP · UptimeRobot · deploy health/db · Tier 1 sign-off |
| [TRUST_OPS_P0.md](TRUST_OPS_P0.md) | One-pager: remaining founder trust actions |
| [JOB_SURVIVE_RESTART.md](JOB_SURVIVE_RESTART.md) | Worker survive-restart smoke after app restart |
| [DEPLOY_LOG.md](DEPLOY_LOG.md) | Prod image history |
| [../PROD_SECURITY_VERIFICATION.md](../PROD_SECURITY_VERIFICATION.md) | Secrets, TLS, cookies |

Scripts (repo root):

```bash
bash scripts/smoke_prod.sh
bash scripts/smoke_stranger_public.sh
bash scripts/smoke_job_survive_restart.sh
bash scripts/verify_reliability.sh
bash scripts/mysql_restore_drill.sh datakru-prod
```
