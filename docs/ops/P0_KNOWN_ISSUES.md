# P0 bug register (Tier 1 — engineering hygiene)

**P0 definition:** Blocks strangers from using the product safely — login/signup broken, **cross-user data leak**, jobs/results lost with no error, prod down with no path to recover.

**Review cadence:** Before each wider-audience deploy and weekly founder check.

| ID | Severity | Summary | Status | Notes |
|----|----------|---------|--------|-------|
| — | — | *No open P0s* | — | Last review: 2026-06-27 |

## Known non-P0 limits (document honestly; track in [08-risks-and-mitigations.md](../roadmap/08-risks-and-mitigations.md))

| Area | User impact | Tier |
|------|-------------|------|
| Long jobs run in app process | Job may fail if pod restarts mid-run | P1 → Tier 2 worker |
| No team RBAC | One account per person; don’t share passwords | Product gap, not a bug |
| Upload-only | No S3/Postgres connectors in product yet | Positioning |
| Pipeline “schedule” UI | **Manual runs only** — cron not shipped (UI fixed) | Was misleading UX |

## How to add a P0

1. Add a row above with ID `P0-YYYYMMDD-short-name`.
2. List in [10-wider-audience-ship-checklist.md](../roadmap/10-wider-audience-ship-checklist.md) hygiene line.
3. **Do not** widen marketing until P0 is closed or explicitly accepted with mitigation.

## Smoke checks that catch P0-class issues

```bash
.venv/bin/python -m unittest discover -s tests -p "test_*.py" -q
bash scripts/smoke_prod.sh
bash scripts/smoke_stranger_public.sh
```

Manual: incognito register → upload → pipeline or job → confirm another user cannot see your files (second browser/account).

Incident paste templates: [INCIDENT_TEMPLATE.md](INCIDENT_TEMPLATE.md).
Founder P0 remaining: [P0_FOUNDER_CHECKLIST.md](P0_FOUNDER_CHECKLIST.md).
