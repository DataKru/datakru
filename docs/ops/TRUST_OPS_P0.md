# Trust ops — founder P0 pack (in-repo)

**Purpose:** Everything that still needs a human account (UptimeRobot, Brevo, kubeconfig) in one place. Engineering side is ready; tick boxes here after you run the steps.

**Master checklist:** [P0_FOUNDER_CHECKLIST.md](P0_FOUNDER_CHECKLIST.md)

---

## A. Brevo SMTP (welcome email)

1. Brevo account + verified sender `hello@datakru.com`
2. Create secret (see [SMTP_BREVO.md](SMTP_BREVO.md)):

```bash
kubectl -n datakru-prod create secret generic smtp-secret \
  --from-literal=host='smtp-relay.brevo.com' \
  --from-literal=port='587' \
  --from-literal=user='YOUR_BREVO_SMTP_LOGIN' \
  --from-literal=password='YOUR_BREVO_SMTP_KEY' \
  --from-literal=from='hello@datakru.com'
kubectl -n datakru-prod rollout restart deployment/datakru-app
```

3. Register throwaway on https://datakru.com/auth/register → confirm inbox

| Done | Date |
|------|------|
| [ ] smtp-secret created | |
| [ ] Welcome email received | |

---

## B. UptimeRobot

1. https://uptimerobot.com/ → HTTP(s) monitor  
2. URL: `https://datakru.com/health` · 5 min · alert = your email  
3. Optional: `https://datakru.com/health/db` after that route returns 200  
4. Fill sign-off in [UPTIME_MONITORING.md](UPTIME_MONITORING.md)

| Done | Date |
|------|------|
| [ ] Monitor Up | |
| [ ] Sign-off table filled | |

---

## C. Deploy + stranger smoke

```bash
# After rolling the app image that includes /health/db + lineage COMPLETE:
bash scripts/smoke_prod.sh
bash scripts/smoke_stranger_public.sh
curl -fsS https://datakru.com/health/db
```

Log date in [DEPLOY_LOG.md](DEPLOY_LOG.md). Guide path to verify in UI: upload → pipeline → jobs → lineage (`?guide=1`).

| Done | Date |
|------|------|
| [ ] `/health/db` 200 | |
| [ ] Stranger smoke passed | |
| [ ] Guided first-pipeline walked once | |

---

## D. Tier 1 founder sign-off

When A–C are done, mark the table in [roadmap/10-wider-audience-ship-checklist.md](../../roadmap/10-wider-audience-ship-checklist.md).

| Done | Date |
|------|------|
| [ ] Tier 1 signed off | |

---

## In-repo readiness (no founder account required)

| Item | Status |
|------|--------|
| Privacy / Terms / Docs / fair-use | Shipped |
| Welcome email code | Shipped (`welcome_email.py`) |
| `/health` route | Shipped |
| `/health/db` route in code | Shipped — needs image deploy if 404 live |
| OpenLineage START+COMPLETE for pipeline/quality | Shipped 2026-07-24 |
| Guided first-pipeline checklist | Shipped 2026-07-24 |
| Survive-restart playbook | [JOB_SURVIVE_RESTART.md](JOB_SURVIVE_RESTART.md) |
