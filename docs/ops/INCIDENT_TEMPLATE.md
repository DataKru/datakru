# Incident response template

Copy into a new note (Notion / email / `#incidents` channel) when prod is degraded.
Keep updates short; link this file from [P0_KNOWN_ISSUES.md](P0_KNOWN_ISSUES.md).

---

## Investigating

```text
Status: INVESTIGATING
Started: YYYY-MM-DD HH:MM TZ
Reporter:
Affected: (e.g. login / jobs / uploads / whole site)
User impact: (what strangers see)
First signal: (UptimeRobot / user report / kubectl / smoke fail)
Checks run:
  - curl -fsS https://datakru.com/health
  - curl -fsS https://datakru.com/health/db   # after deploy with DB probe
  - bash scripts/smoke_prod.sh
  - kubectl -n datakru-prod get pods
Next update by: HH:MM
```

---

## Update (optional, every ~30–60 min while open)

```text
Status: INVESTIGATING | MITIGATING
Time: YYYY-MM-DD HH:MM TZ
What we know:
What we tried:
Still unknown:
Next update by:
```

---

## Fixed

```text
Status: FIXED
Resolved: YYYY-MM-DD HH:MM TZ
Duration:
Root cause:
Fix applied: (image tag / config / secret / scale / rollback)
Verification:
  - /health 200
  - /health/db 200 (if deployed)
  - bash scripts/smoke_prod.sh
  - bash scripts/smoke_stranger_public.sh
Follow-ups: (ticket / P0 row / prevent recurrence)
```

---

## After-action (same day or next founder review)

1. Add a row to [P0_KNOWN_ISSUES.md](P0_KNOWN_ISSUES.md) if it was P0-class.
2. Note date in [DEPLOY_LOG.md](DEPLOY_LOG.md) if a deploy/rollback was involved.
3. If jobs were lost mid-run → remind that in-process jobs are P1 worker work ([DEVELOPMENT_TASKS.md](../DEVELOPMENT_TASKS.md)).
