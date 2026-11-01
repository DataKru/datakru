# Development task list — make DataKru a solid E2E app

**As of:** 2026-07-23  
**Purpose:** Single engineering backlog to build toward the A++ north star.  
**Related:** [goal/07-pending-list.md](../goal/07-pending-list.md) · [goal/01-north-star-a-plus-plus.md](../goal/01-north-star-a-plus-plus.md) · [roadmap/01-product-state.md](../roadmap/01-product-state.md) · [DATA_AGENT_ROADMAP.md](DATA_AGENT_ROADMAP.md)

**How to use:** Work by priority band (P0 → P3). Check boxes when done; sync high-level status into `goal/07-pending-list.md`.

**Legend**

| Tag | Meaning |
|-----|---------|
| `code` | App / service change |
| `infra` | k8s / deploy / secrets |
| `ops` | Runbook / monitor / habit with eng impact |
| `test` | Automated or smoke tests |

---

## Already solid (do not rebuild)

- DE spine UI + APIs: ingest → quality → standardize → map → transform → pipeline → EDA
- Jobs API + runner for `pipeline`, `quality`, `ml_split`, `ml_train`, `ml_experiment` (in-process)
- Auth (JWT cookie), per-user upload isolation, fair-use caps
- MLflow ML Studio path; Marquez/OpenLineage emit on several tools
- Testing suites/executions (manual); schedule **CRUD** only
- Welcome email + consulting notify (code); blogs, privacy/terms/docs/FAQ
- CI unit tests; MySQL backup CronJob; prod k3s deploy path

---

## P0 — This week (invite hygiene + unblock onboarding)

Ops/config that blocks “safe to invite”; mostly infra, little feature code.

**Code done in-repo (2026-07-23):** `/health` + `/health/db` wired; readiness probe → `/health/db`; incident template; founder checklist.

- [ ] **Create prod `smtp-secret` (Brevo)** and restart app — [ops/SMTP_BREVO.md](ops/SMTP_BREVO.md) · [ops/P0_FOUNDER_CHECKLIST.md](ops/P0_FOUNDER_CHECKLIST.md) · `infra`
- [ ] **Verify one welcome email** lands on a real register · `ops`
- [ ] **UptimeRobot** on `https://datakru.com/health` — fill sign-off in [ops/UPTIME_MONITORING.md](ops/UPTIME_MONITORING.md) · `ops`
- [ ] **Deploy** image with health router; re-run `bash scripts/smoke_stranger_public.sh`; note date · `test` `ops`
- [ ] **Founder Tier 1 sign-off** in [roadmap/10-wider-audience-ship-checklist.md](../roadmap/10-wider-audience-ship-checklist.md) · `ops`
- [x] **Mount `/health/db`** — `app/routers/health.py` included; k8s readiness uses `/health/db` · `code`
- [x] **Incident template** (investigating / fixed) — [ops/INCIDENT_TEMPLATE.md](ops/INCIDENT_TEMPLATE.md) · `ops`

---

## P1 — Reliability spine (makes jobs real)

Without these, the product is a good demo that fails under restart, disk pressure, or scrutiny.

### 1. Dedicated job worker / queue

- [x] Choose stack (**Redis + RQ**; keep `job_runner` executors) · `code`
- [x] Add Redis to k8s + docker-compose · `infra`
- [x] Worker Deployment that calls `run_job_by_id` · `code` `infra`
- [x] Change `jobs` router: enqueue via `job_queue.schedule_job` (RQ when `REDIS_URL` set) · `code`
- [ ] Smoke: start long job → restart app pod → job still completes · `test`
- [ ] Staging-equivalent smoke if staging still deferred — [ops/DEV_ENVIRONMENT_DEFERRED.md](ops/DEV_ENVIRONMENT_DEFERRED.md) · `ops`
- [ ] Worker in **production** + failure rate tracked · `infra` `ops`

See [ops/JOB_QUEUE.md](ops/JOB_QUEUE.md).

### 2. Durable storage

- [ ] Mount **PVC** (or subPaths) for `output/` and `lineage_data/` (today only `uploads` + mlartifacts are durable) · `infra`
- [ ] Confirm reports under `static/reports/` survive restart or regenerate safely · `code` `infra`
- [ ] Document what is ephemeral vs durable in [DATA_AND_OPS_SPEC.md](DATA_AND_OPS_SPEC.md) · `ops`

### 3. Disk / PVC monitoring

- [ ] Disk usage check for app uploads PVC (script or metrics) · `infra`
- [ ] Alert before volume fills (email/Slack/UptimeRobot keyword or Prometheus) · `infra` `ops`
- [ ] Fair-use storage already enforces per-user caps — keep in sync with PVC size · `code`

### 4. OpenLineage / Marquez hardening

- [x] Pipeline + quality jobs emit **START + COMPLETE** (and **FAIL** on error) · `code`
- [x] Correlate `job_id` ↔ OpenLineage `run_id` (same UUID) · `code`
- [x] Test: pipeline + quality lineage START/COMPLETE/FAIL · `tests/test_pipeline_quality_lineage.py`
- [ ] Fail-visible metrics/logs when Marquez sync fails (no silent `pass`) · `code`
- [ ] Emit lineage from **ML** job types (`ml_split`, `ml_train`, `ml_experiment`) · `code`
- [ ] Decide: keep custom client vs use `openlineage-python` (dependency today unused) · `code`

### 5. Job failure visibility

- [ ] Simple counter or query: jobs failed / succeeded (last 24h, 7d) · `code`
- [ ] Surface on admin/dashboard or Metabase · `code`
- [ ] Optional: alert on failure-rate spike · `ops`

---

## P2 — Activation & scheduling (prove people succeed)

### 6. Activation instrumentation

- [ ] Emit events: `register`, `first_upload`, `first_pipeline_or_job_success` · `code`
- [ ] Store in DB table **or** reliable GA4 events · `code`
- [ ] Weekly query/script for activation % within 7 days · `ops` `test`
- [ ] Dashboard nudge already exists — tune copy from real drop-off data · `code`

### 7. Schedule runner MVP

- [ ] Implement runner for **test schedules** (CRUD already in `app/routers/testing.py`) · `code`
- [ ] Cron/interval worker process or k8s CronJob that polls due schedules · `code` `infra`
- [ ] Pipeline schedule: either ship real cron **or** keep UI honest (manual only) · `code`
- [ ] Tests for schedule create → fire → execution row · `test`

### 8. Onboarding product polish (code)

- [x] Guided “first win in 15 min” in-product path (checklist + next CTAs ending on lineage) · `code`
- [ ] Ensure stranger activation pages stay green in CI (`test_stranger_activation`) · `test`

---

## P3 — Team trust & data plane (A++ non-negotiables)

### 9. RBAC / workspace v1

- [ ] Org or workspace model (users belong to a workspace) · `code`
- [ ] Roles: at least `owner` / `member` (use or replace unused `is_admin`) · `code`
- [ ] Share datasets/jobs within workspace; keep upload isolation across workspaces · `code`
- [ ] Tests: user A cannot read user B outside workspace · `test`

### 10. Audit log

- [ ] Persist mutations + job triggers (who, what, when, resource id) · `code`
- [ ] Admin/query API or Metabase view · `code`
- [ ] Cover: login optional, job create, pipeline run, config change, connector use · `code`

### 11. Connector v1 (beyond upload)

- [ ] Productize **Postgres read** (saved connection → dataset) **or** **S3 read** · `code`
- [ ] Today’s ad-hoc `sql-data` / `api-data` → CSV: either elevate to saved connectors or label experimental · `code`
- [ ] Secrets storage for connector credentials · `code` `infra`
- [ ] Honest positioning update when shipped — [HONEST_POSITIONING.md](HONEST_POSITIONING.md) · `ops`
- [ ] Integration test for connector happy path · `test`

### 12. Config export / portable bundle

- [ ] Export user/workspace YAML configs + job defs as zip/bundle · `code`
- [ ] Import path (optional v1) · `code`

### 13. Entitlements (manual billing OK)

- [ ] `plan` / feature flags on user or workspace · `code`
- [ ] Gate fair-use overrides and Pro features via flags · `code`
- [ ] Stripe later — not required for Dec if manual flags work · `code`

---

## P3b — Observability / AIOps v0

- [ ] Prometheus metrics scrape (or equivalent) for app + worker · `infra` `code`
- [ ] Dashboards: health, job success/fail rate, disk · `infra`
- [ ] Alerts wired to founder inbox / chat · `ops`
- [ ] Harden MLflow/Marquez exposure for multi-tenant narrative (auth/ingress) · `infra`
- [ ] Document restore drill for MySQL backup (run once, log date) · [ops/MYSQL_BACKUP_RESTORE.md](ops/MYSQL_BACKUP_RESTORE.md) · `ops`

---

## Test & quality debt (parallel, small slices)

Keep CI green; grow coverage while shipping P1–P3.

- [ ] Upload isolation E2E (two users; file not visible cross-user) · `test`
- [ ] Auth register → login → tool page · `test`
- [ ] Lineage emit assertions (mock Marquez or local SQLite) · `test`
- [ ] Testing platform schedule CRUD + runner · `test`
- [ ] Ingestion SQL/API path smoke · `test`
- [ ] Pipeline HTTP router happy path · `test`
- [ ] Remove or wire dead stubs: empty `ingestion_models.py`, `db_utils.py` · `code`
- [ ] Fix httpx cookie deprecation warnings in job tests · `test`
- [ ] Optional: coverage report in CI (no need for 100%) · `test`

---

## Nice-to-have / later (not blocking “good E2E”)

- [ ] Voice/ASR reliability (niche retention; not A++ gate) · `code`
- [ ] SLM / agent beyond rule-based intents — [DATA_AGENT_ROADMAP.md](DATA_AGENT_ROADMAP.md) · `code`
- [ ] SSO · `code`
- [ ] Formal SLA / compliance packet · `ops`
- [ ] Staging environment (currently deferred on purpose) · `infra`
- [ ] Full CI/CD image → kubectl automation · `infra`
- [ ] Job types for EDA / map / transform as first-class async jobs · `code`
- [ ] Redesign frontend adoption (`redesign/datakru-redesign`) if productizing UI refresh · `code`

---

## Suggested order (if you only do engineering)

| Order | Focus | Outcome |
|------:|-------|---------|
| 1 | P0 smtp + health mount + smoke | Invite loop works |
| 2 | P1 worker + durable output/lineage | Jobs survive restart |
| 3 | P1 disk alert + lineage harden + job failure view | Ops can trust the plane |
| 4 | P2 activation events + schedule runner | Measure & automate success |
| 5 | P3 RBAC + audit + connector | Team / buyer trust |
| 6 | P3b AIOps + entitlements | A++ eng/ops + monetization ready |
| ∥ | Test debt continuously | Ship without fear |

---

## Non-development (track in pending list, not here)

Keep these in [goal/07-pending-list.md](../goal/07-pending-list.md) / marketing:

- Blog 2 / Blog 3, distribution checklist, GA4 UTM weekly review
- Beta outreach 50, architecture sprint pitches, webinars
- Support reply ≤48h habit, case studies, waitlist interviews
- Weekly metrics ritual (signups, WAU, activations)

---

## Done criteria for “good E2E app” (engineering bar)

Call the product **engineering-ready for wider PLG + team pilots** when:

1. Jobs run on a **dedicated worker** and survive app pod restart  
2. Uploads **and** outputs/lineage are **durable**  
3. Disk and job failures are **visible/alertable**  
4. Activation is **measured** weekly  
5. At least one **connector** beyond raw upload **or** explicit “upload-only until Qx” on every enterprise call  
6. **RBAC/workspace + audit** for team use  
7. CI green; stranger smoke + restore drill logged  

Full A++ still needs consulting proof and activation ≥35% — see north star.

---

*Created: 2026-07-23 · Sync checkboxes with `goal/07-pending-list.md` when a band closes.*
