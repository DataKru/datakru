# Honest grade snapshot

**Last scored:** 2026-06-23  
**Overall product (weighted):** **B−** for “invite strangers at scale”; **B+** for “impressive founder beta.”

We score five lenses. Grades are **honest**—what we would say in a board room, not on a landing page.

---

## Summary table

| Lens | Grade today | One-line truth |
|------|-------------|----------------|
| Solo practitioner | **B+** | Real DE spine works; upload-only and rough edges still acceptable for early adopters. |
| Small team (3–10) | **C+** | Features exist; **trust** (RBAC, audit, schedules, connectors) does not yet match team use. |
| Enterprise buyer (platform alone) | **C** | Not “buy and forget”; gaps in governance, connectors, SLA story. |
| Enterprise buyer (platform + $2k sprint) | **B** | Honest offer if we scope correctly; base layer is demonstrable. |
| Engineering / ops maturity | **C+** | CI and fair-use started; deploy manual, jobs in-process, thin test surface, backups not proven. |

**Weighted toward Year 1 ICP (mixed PLG + consulting):** treat **small team** and **engineering maturity** as the grades that most block A++.

---

## Lens 1 — Solo practitioner (**B+**)

### What’s working

- Full path: ingestion → quality → map → transform → pipeline → EDA.
- Jobs API and ML Studio (MLflow) are **real**, not mockups.
- Lineage and testing UI give a “platform” feel competitors often fake.

### What holds us back from A++

- No guided **first win in 15 minutes** in-product (docs only).
- Upload-only feels amateur for anyone with data already in a warehouse.
- Voice/assistant is niche; ASR often off—fine, but not a retention hook yet.

### Evidence we’d need for A++

- Measured activation ≥35% without founder touch.
- Median time-to-first-success pipeline/job under 30 minutes for new users.

---

## Lens 2 — Small team (**C+**)

### What’s working

- Per-user upload isolation and auth exist.
- Shared **configs** (YAML) are team-friendly in principle if someone exports/commits them.

### What holds us back from A++

- **No RBAC**—everyone is effectively solo in one account or shared credentials (bad).
- **No audit trail** for who ran what pipeline or job.
- Schedules modeled but **not dependable**—teams need cron they can trust.
- No shared workspace, comments, or ownership on datasets.

### Evidence we’d need for A++

- Workspace or RBAC v1 in prod; audit log queryable by admin.
- At least one **team** using the product 4+ weeks without workarounds.

---

## Lens 3 — Enterprise buyer, platform only (**C**)

### What’s working

- Architecture story (OSS, k8s, lineage, MLflow) survives a technical call.
- Marquez + Metabase show we think beyond a single monolith tab.

### What holds us back from A++

- Upload-centric data plane.
- MLflow/Marquez exposure and auth posture need hardening for multi-tenant narrative.
- No SSO, no formal SLA, no compliance packet.
- Job reliability not yet “production batch” grade.

### Evidence we’d need for A++

- Connector + worker + observability + RBAC—then re-score; **C → A** is a 6-month lift, not a copy change.

---

## Lens 4 — Enterprise buyer, platform + consulting (**B**)

### What’s working

- [$2k architecture sprint](../roadmap/06-enterprise-consulting-playbook.md) matches what the product **is** today: review, restructure, build on base.
- Depth of shipped DE + jobs beats what most consultancies demo in week one.

### What holds us back from A++

- Too few **delivered** sprints and **zero** public proof.
- Risk of over-promising implementation in the $2k box.

### Evidence we’d need for A++

- 3+ sprints delivered; repeatable deck; 1 case study; Phase 2 SOW template used twice.

---

## Lens 5 — Engineering / ops maturity (**C+**)

### What’s working

- Prod on k3s; documented deploy path; health endpoints.
- CI workflow in repo; fair-use limits; privacy/terms/docs pages.

### What holds us back from A++

- Manual image rollouts; no proven backup/restore ritual.
- Jobs on FastAPI background tasks—**structural** ceiling.
- Small unittest surface; integration tests heavy when they run.
- No standard on-call dashboards for job failures or disk.

### Evidence we’d need for A++

- Worker/queue live; Prometheus/Grafana (or equivalent) on job success rate; quarterly restore drill logged.

---

## Overall narrative (stay honest)

DataKru is **ahead of typical solo betas on feature depth** and **behind on production and team trust**. That is **not a failure**—it matches selling **free PLG + architecture sprint** first.

**A++ in 6 months** means the **C and C+ rows move to A or A++**, not that we claim Databricks parity.

## Score history

| Date | Solo | Small team | Ent. platform | Ent. + consulting | Eng/ops | Notes |
|------|------|------------|---------------|-------------------|---------|-------|
| 2026-06-23 | B+ | C+ | C | B | C+ | Baseline at goal kickoff |
