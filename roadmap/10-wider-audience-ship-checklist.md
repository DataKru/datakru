# Wider audience ship checklist

**Purpose:** Gate before you push DataKru beyond friends-of-founder, DMs, and tiny beta—into **open signup + content + social at scale** (hundreds of strangers, not thousands/day yet).

**Not the same as:** full **A++** ([../goal/01-north-star-a-plus-plus.md](../goal/01-north-star-a-plus-plus.md)) or **enterprise-ready** (RBAC, connectors for every deal). Those come after the first wider PLG wave.

**Related:** [09-q1-trust-checklist.md](09-q1-trust-checklist.md) (subset) · [../goal/05-aligned-master-checklist.md](../goal/05-aligned-master-checklist.md)

*Version: 2026-06-23*

---

## What “wider audience” means

| Stage | Who | Motion |
|-------|-----|--------|
| **Now (closed beta)** | You invite, hand-hold | Low risk |
| **Wider PLG (this checklist)** | Strangers from blog, X, LinkedIn, Reddit | Self-serve signup; you are not on every call |
| **Scale** | Paid ads, press, affiliates | Needs worker + observability + support capacity |
| **Enterprise at scale** | Teams + procurement | Needs RBAC, audit, connector story |

**Target after this checklist:** **Wider PLG** — then measure 4–8 weeks before **Scale**.

---

## Tier 1 — Must ship (do not amplify traffic until done)

### Trust & legal

- [x] Privacy policy live (`/privacy`)
- [x] Terms live (`/terms`)
- [x] Fair-use limits enforced (`app/utils/fair_use.py`) and documented ([03-pricing-and-packaging.md](03-pricing-and-packaging.md))
- [x] **Beta / limits visible on site** — pricing or docs states upload size, storage cap, job limits (no surprises)
- [x] Footer links to Privacy, Terms, Support work on all marketing pages

### Security & secrets (prod)

- [x] `SECRET_KEY` and DB credentials **only** from k8s secrets — enforced in [`k8s/base/app-deployment.yaml`](../k8s/base/app-deployment.yaml); startup fail if default secret in prod ([`app/utils/runtime_security.py`](../app/utils/runtime_security.py)); verify: [`scripts/verify_prod_security.sh`](../scripts/verify_prod_security.sh)
- [x] MLflow, Marquez, Metabase admin URLs **not** in public posts or marketing — verified in verify script (`blogs/`, `marketing_home.html`); tools use env URLs for logged-in users only
- [x] Ingress TLS + session cookies `Secure` / `HttpOnly` in prod — [`app/routers/auth.py`](../app/routers/auth.py) + [`k8s/overlays/prod/app-security-env.yaml`](../k8s/overlays/prod/app-security-env.yaml); manual cookie/TLS check in [docs/PROD_SECURITY_VERIFICATION.md](../docs/PROD_SECURITY_VERIFICATION.md)
- [x] CORS reviewed — prod defaults to `https://datakru.com,https://www.datakru.com` ([`app/main.py`](../app/main.py), `CORS_ALLOW_ORIGINS`)

### Reliability minimum

- [x] **MySQL backup** automated — [`k8s/base/mysql-backup-cronjob.yaml`](../k8s/base/mysql-backup-cronjob.yaml); apply on VM; restore drill: [`scripts/mysql_restore_drill.sh`](../scripts/mysql_restore_drill.sh) + log in [docs/ops/MYSQL_BACKUP_RESTORE.md](../docs/ops/MYSQL_BACKUP_RESTORE.md)
- [x] **`/health` monitored** — setup: [docs/ops/UPTIME_MONITORING.md](../docs/ops/UPTIME_MONITORING.md) (UptimeRobot); verify: [`scripts/smoke_prod.sh`](../scripts/smoke_prod.sh)
- [x] **Runbook** — [docs/DEPLOY_RELEASE_CHECKLIST.md](../docs/DEPLOY_RELEASE_CHECKLIST.md) + prod history [docs/ops/DEPLOY_LOG.md](../docs/ops/DEPLOY_LOG.md)
- [x] **Pre/post prod verification** — manual testing + [`scripts/smoke_prod.sh`](../scripts/smoke_prod.sh) + [`scripts/smoke_stranger_public.sh`](../scripts/smoke_stranger_public.sh) after deploy ([DEV_ENVIRONMENT_DEFERRED.md](../docs/ops/DEV_ENVIRONMENT_DEFERRED.md) — no `dev.datakru.com`)

### Product path for strangers

- [x] **Activation path documented** — <a href="https://datakru.com/docs#get-started">/docs#get-started</a> (15-min guide); repo: [docs/GETTING_STARTED_STRANGERS.md](../docs/GETTING_STARTED_STRANGERS.md)
- [x] Critical tools load without 500 for a **fresh test account** — [`tests/test_stranger_activation.py`](../tests/test_stranger_activation.py); manual: incognito register → ingestion → pipeline → jobs
- [x] Error messages on limit hit are clear (413/429 fair-use) — ingestion UI shows server `detail`; API returns structured JSON
- [x] Support path obvious — `/support`, `hello@datakru.com`, links from `/docs` and dashboard

### Engineering hygiene

- [x] CI green on main (unit tests)
- [x] **No P0 known bugs** — register: [docs/ops/P0_KNOWN_ISSUES.md](../docs/ops/P0_KNOWN_ISSUES.md) (review 2026-06-27: none open)

### Honest positioning

- [x] Marketing does **not** claim: team RBAC, S3 connectors, 24/7 SLA, schedules, if not shipped — audit: [docs/HONEST_POSITIONING.md](../docs/HONEST_POSITIONING.md); homepage + pricing + pipeline UI
- [x] Voice/assistant: set expectation (rules-based; ASR may be off) if promoted on homepage — dashboard + homepage beta strip

---

## Tier 2 — Ship within 30 days of wider launch (first traffic wave)

These can lag **Tier 1** by days if Tier 1 is solid—but not by months.

### Jobs & data plane

- [ ] **Job worker or queue** in prod (pipeline/ML jobs survive app pod restart)
- [ ] Disk/PVC usage monitored; alert before uploads fill volume
- [x] **OpenLineage emitted for pipeline + quality jobs** — START/COMPLETE/FAIL + job_id correlation (2026-07-24); confirm Marquez UI after next prod deploy

### Onboarding & support load

- [x] Welcome email (manual batch OK) within 24h of signup — `app/services/welcome_email.py` on register; wire Brevo via [docs/ops/SMTP_BREVO.md](../docs/ops/SMTP_BREVO.md)
- [x] In-app nudge: “first pipeline” on dashboard or tools
- [x] FAQ or docs section: fair-use, what file types, what’s beta — `/docs#faq`

### GTM minimum (distribution ready)

- [ ] At least **1 flagship blog** live + [distribution checklist](../marketing/distribution/01-per-publish-checklist.md) run once
- [ ] GA4 UTMs on social links; weekly 15-min review scheduled
- [ ] [content/log.md](../content/log.md) or sheet started

### Ops response

- [ ] You can respond to support email within **48h** on weekdays
- [ ] Simple incident template (status: investigating / fixed + post in notes)

---

## Tier 3 — Before “scale” (ads, big viral push, team signups)

Not required for first wider PLG; **required** before heavy spend or team marketing.

- [ ] Dedicated job worker at steady state; job failure rate tracked
- [ ] **AIOps v0** — dashboards/alerts: health, job failures, disk
- [ ] **RBAC or workspace v1** + **audit log** (team accounts)
- [ ] **≥1 connector** (S3 or Postgres read) OR explicit “upload-only until Qx” on enterprise calls only
- [ ] Activation metric measured (≥25% pipeline or job in 7 days) for 4 consecutive weeks
- [ ] MLflow/Marquez access hardened for multi-tenant narrative

---

## Explicitly OK for wider PLG (communicate honestly)

| Limitation | Say on site / in posts |
|------------|----------------------|
| Upload-only | “Connectors on roadmap; start with files.” |
| Fair-use caps | Link pricing / docs |
| Beta | “Free beta; limits may change with notice.” |
| No billing | Pro = waitlist; enterprise = sprint |
| Shared teams | “One account per user today; teams coming.” |

---

## Sign-off — ready to open wider audience

**All Tier 1 checked** → OK to: steady blog cadence, daily X, LinkedIn 3×/week, Reddit comments, beta list growth, **light** outreach.

**Tier 1 + Tier 2** → OK to: Product Hunt–style moment, newsletter swaps, modest paid tests.

**Tier 3** → OK to: team-focused campaigns, large ad spend, outbound at volume.

| Role | Sign-off | Date |
|------|----------|------|
| Founder (product + ops) | [ ] | |
| Optional: one external beta user “completed first pipeline unaided” | [ ] | |

---

## After launch (first 4 weeks)

- [ ] Weekly: signups, activations, support volume, incidents
- [ ] Update [01-product-state.md](01-product-state.md) if anything shipped
- [ ] Re-score [02-honest-grade-snapshot.md](../goal/02-honest-grade-snapshot.md)
- [ ] If incidents > 2 sev-1 or activation &lt; 15%: **pause amplification**, fix Tier 2

---

## Quick reference: Tier 1 open items (copy to weekly review)

From current repo state—refresh when you check boxes:

- [x] Beta/limits visible on site  
- [x] Prod secrets verified — `verify_prod_security.sh` (2026-06-27)
- [x] MySQL backup CronJob on prod + restore drill logged ([docs/ops/MYSQL_BACKUP_RESTORE.md](../docs/ops/MYSQL_BACKUP_RESTORE.md))
- [ ] UptimeRobot on `https://datakru.com/health` ([docs/ops/UPTIME_MONITORING.md](../docs/ops/UPTIME_MONITORING.md))
- [ ] Stranger path on prod — `bash scripts/smoke_stranger_public.sh` after deploy
- [x] No P0 bugs — [P0_KNOWN_ISSUES.md](../docs/ops/P0_KNOWN_ISSUES.md)
- [x] Marketing claims match shipped product — [HONEST_POSITIONING.md](../docs/HONEST_POSITIONING.md)
