# Pending list (reconciled)

**As of:** 2026-07-18  
**Sources:** [05-aligned-master-checklist.md](05-aligned-master-checklist.md) · [roadmap/10-wider-audience-ship-checklist.md](../roadmap/10-wider-audience-ship-checklist.md) · [roadmap/09-q1-trust-checklist.md](../roadmap/09-q1-trust-checklist.md) · [03-six-month-scorecard.md](03-six-month-scorecard.md)  
**Engineering backlog (checkboxes, build order):** [docs/DEVELOPMENT_TASKS.md](../docs/DEVELOPMENT_TASKS.md)

**How to use:** Work top → bottom. Check boxes here when done; then sync the source doc.

---

## Done recently (do not re-do)

| Item | Evidence |
|------|----------|
| Tier 1 wider-audience gate (trust, secrets, backup, smoke, honest claims, stranger path docs) | `roadmap/10-…` all Tier 1 `[x]` |
| Privacy / Terms / Docs / Support / fair-use visible | live site + `fair_use.py` |
| Flagship blog #1 + content log started | `blogs/first-data-pipeline-…` · `roadmap/content/log.md` |
| In-app “First pipeline?” nudge | `templates/auth/dashboard.html` |
| Staging as separate host | **Deferred on purpose** — [DEV_ENVIRONMENT_DEFERRED.md](../docs/ops/DEV_ENVIRONMENT_DEFERRED.md) (prod smoke instead) |
| Brevo account started | founder: create prod `smtp-secret` when ready |
| FAQ on `/docs#faq` | `templates/partials/beta_faq.html` |
| Welcome email code on register | `welcome_email.py` + optional `smtp-secret` ([SMTP_BREVO.md](../docs/ops/SMTP_BREVO.md)) |

---

## Now — Tier 2 (next ~30 days)

*Gate for Product Hunt–style / modest paid. Detail: [10-wider-audience-ship-checklist.md](../roadmap/10-wider-audience-ship-checklist.md)*

### Jobs & data plane

- [ ] **Job worker or queue in prod** — pipeline/ML jobs survive app pod restart  
  - **In-repo (2026-07-23):** Redis + RQ + `datakru-worker` manifests + enqueue path — [docs/ops/JOB_QUEUE.md](../docs/ops/JOB_QUEUE.md). Still need **image deploy** + survive-restart smoke.
- [ ] **Disk/PVC usage monitored** — alert before uploads fill volume
- [ ] **OpenLineage on pipeline + quality jobs** — lineage story holds under scrutiny  
  - **In-repo (2026-07-24):** START + COMPLETE + FAIL; `job_id` = OpenLineage `run_id`; unit tests in `tests/test_pipeline_quality_lineage.py`. Still need **prod Marquez smoke** after deploy.

### Onboarding & support

- [x] **Welcome email ≤24h** — code on register; create prod `smtp-secret` (Brevo) per [SMTP_BREVO.md](../docs/ops/SMTP_BREVO.md)
- [x] **FAQ / docs block** — fair-use, file types, what’s beta (`/docs#faq`)
- [x] In-app first-pipeline nudge — already on dashboard

### GTM minimum

- [x] ≥1 flagship blog live
- [ ] **Distribution checklist** run once end-to-end — [01-per-publish-checklist.md](../roadmap/marketing/distribution/01-per-publish-checklist.md)
- [ ] **GA4 UTMs** on social links + weekly 15-min review scheduled
- [x] Content log started — `roadmap/content/log.md`

### Ops response

- [ ] Support reply within **48h** weekdays (`hello@datakru.com`) — habit, not code
- [x] Simple **incident template** (investigating / fixed) — [docs/ops/INCIDENT_TEMPLATE.md](../docs/ops/INCIDENT_TEMPLATE.md)

### Confirm / close (Tier 1 leftovers in docs)

- [ ] **UptimeRobot** on `https://datakru.com/health` — fill sign-off table in [UPTIME_MONITORING.md](../docs/ops/UPTIME_MONITORING.md) · pack: [TRUST_OPS_P0.md](../docs/ops/TRUST_OPS_P0.md)
- [ ] Deploy health-router image; re-run `bash scripts/smoke_stranger_public.sh`; note date (`/health/db` live)
  - Pre-deploy smoke **2026-07-23**: stranger + prod smoke **passed**; `/health/db` still **404** on live until deploy
  - In-repo (2026-07-24): TRUST_OPS_P0 pack + guided E2E + lineage COMPLETE; founder still runs smoke after next deploy
- [ ] Founder **sign-off** on Tier 1 in `10-wider-audience-ship-checklist.md`

---

## This month (July 2026) — finish “safe to invite” + GTM

*From scorecard Month 1 + master section F*

- [x] Complete Tier 2 onboarding (welcome email + FAQ) — code done; finish Brevo `smtp-secret` in prod
- [ ] **Blog 2** live (planned themes: MLflow without SageMaker *or* lineage for small teams)
- [ ] **Blog 3** live (remaining Q1 theme)
- [ ] **Beta outreach: 50** users contacted (track in a sheet, not git)
- [ ] **Architecture sprint: 2 pitches** sent — drafts ready in [marketing/commercial/](../roadmap/marketing/commercial/); track in that README
  - Pitch 1: scripts → governed · Pitch 2: tool sprawl · Case study skeleton ready
- [ ] Weekly founder review habit started — [07-metrics-and-milestones.md](../roadmap/07-metrics-and-milestones.md)

---

## August 2026 — activation & reliability

- [ ] Job **worker/queue in staging** (or prod-equivalent smoke if staging still deferred)
- [ ] OpenLineage on **all major** job types
- [ ] Job failure metrics visible (even a simple counter/log dashboard)
- [ ] **Activation metric** tracked weekly (pipeline or job within 7 days)

---

## September 2026 — proof

- [ ] Worker/queue in **production**
- [ ] Test **schedule runner** MVP
- [ ] Case study draft (anon OK)
- [ ] First **$2k sprint delivered**

---

## October 2026 — team trust

- [ ] **RBAC or workspace v1**
- [ ] **Audit log** (mutations + job triggers)
- [ ] **Connector v1** (S3 or Postgres read)
- [ ] Webinar (optional if sprint load high)

---

## November 2026 — harden

- [ ] **AIOps v0** — health, job failures, disk alerts
- [ ] Config export / portable bundle
- [ ] Sprints 2–3 delivered
- [ ] **5+** paid-waitlist interviews ($50 vs $100)

---

## December 2026 — A++ gate

- [ ] Re-score grades in [02-honest-grade-snapshot.md](02-honest-grade-snapshot.md)
- [ ] Entitlements flags (manual billing OK)
- [ ] Public or anonymized **case study**
- [ ] Year 2 plan refresh
- [ ] Activation ≥ **35%** measured (6-month non-negotiable)
- [ ] End grades: solo A+ · small team A · eng/ops A · consulting A+ · platform B+

---

## Tier 3 — before paid scale / team campaigns

*Not required for wider PLG; required before ads / team marketing*

- [ ] Dedicated worker steady state + failure rate tracked
- [ ] AIOps v0 (overlap with Nov)
- [ ] RBAC/workspace + audit (overlap with Oct)
- [ ] ≥1 connector **or** explicit “upload-only until Qx” on enterprise calls
- [ ] Activation ≥25% for **4 consecutive weeks**
- [ ] MLflow/Marquez hardened for multi-tenant narrative

---

## Ongoing rhythm (never “done”)

- [ ] Weekly: signups, WAU, activations, support volume, incidents
- [ ] Cadence: 1 blog/week · LinkedIn 3× · X daily light + 1 thread/week · Reddit comments
- [ ] Monthly: update `01-product-state.md` + score history
- [ ] Pro waitlist conversations logged

---

## Suggested next 3 actions (this week)

1. Finish founder P0 pack — [docs/ops/TRUST_OPS_P0.md](../docs/ops/TRUST_OPS_P0.md) (smtp-secret, UptimeRobot, deploy `/health/db`).
2. Send **2 architecture pitches** — [roadmap/marketing/commercial/](../roadmap/marketing/commercial/).
3. Deploy worker image + run [JOB_SURVIVE_RESTART.md](../docs/ops/JOB_SURVIVE_RESTART.md).

---

*Pending list version: 2026-07-18 · Sync back into master checklist when a month closes.*
