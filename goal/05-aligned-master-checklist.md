# Aligned master checklist

Single checklist for **roadmap**, **goal (A++ in 6 months)**, and **execution**. Check items here; detail lives in linked docs.

**We are aligned on:**

- Mixed **PLG (free)** + **enterprise consulting ($2k sprint)** as Year 1 revenue motion  
- **Pro / Team** pricing: coming soon, decide $50 vs $100 after beta  
- **Honest grades** today (B+ / C+ / C) → **A++ path** by Dec 2026 per [04-rubric-what-a-plus-plus-means.md](04-rubric-what-a-plus-plus-means.md)  
- Engineering depth in [`docs/DATA_AGENT_ROADMAP.md`](../docs/DATA_AGENT_ROADMAP.md); business outcomes in [`roadmap/`](../roadmap/)

---

## A. Planning & docs (foundation)

- [x] `roadmap/` — GTM, pricing, year plan, enterprise playbook, metrics, risks, Q1 trust
- [x] `goal/` — north star, honest grades, rubric, 6-month scorecard
- [x] README links to roadmap + goal
- [x] Pricing page: Free | Pro waitlist | Enterprise from $2k
- [x] Privacy, Terms, Docs hub live
- [x] Fair-use limits in code + documented in `roadmap/03-pricing-and-packaging.md`
- [x] CI workflow (`.github/workflows/ci.yml`)
- [ ] Review this master checklist monthly; archive done items or move to score history

---

## B. Q1 — safe to invite customers

*Detail: [roadmap/09-q1-trust-checklist.md](../roadmap/09-q1-trust-checklist.md)*

### Product trust

- [x] CI on push/PR
- [x] Fair-use on upload + jobs
- [x] `/privacy`, `/terms`, `/docs`
- [ ] Onboarding email to beta signups (manual OK)
- [ ] In-app “first pipeline in 15 minutes” hint (dashboard or tools)

### Operations

- [ ] Deploy to **staging** (`k8s/overlays/dev`) before every prod release
- [ ] MySQL backup scheduled + **restore tested once** (log date in ops notes)
- [ ] Uptime monitor on `https://datakru.com/health`
- [x] Support contact on `/support` (`hello@datakru.com`)

### Security baseline (prod)

- [ ] No default `SECRET_KEY`; secrets from k8s only
- [ ] MLflow/Marquez URLs not promoted publicly
- [ ] Network policies reviewed after any new k8s service

### GTM (Q1)

- [ ] Blog 1: YAML pipelines without a lakehouse
- [ ] Blog 2: MLflow without SageMaker
- [ ] Blog 3: Lineage for small teams
- [ ] Beta outreach: **50** users contacted
- [ ] Architecture sprint: **2 pitches** sent (see [06-enterprise-consulting-playbook.md](../roadmap/06-enterprise-consulting-playbook.md))

### Q1 sign-off

- [ ] All **Product trust** + **Security baseline** checked → increase outbound / paid acquisition

---

## B2. Wider audience ship gate

*Full tiers: [roadmap/10-wider-audience-ship-checklist.md](../roadmap/10-wider-audience-ship-checklist.md)*

**Tier 1 (must)** — before steady social + open PLG push:

- [ ] Limits visible on site (pricing/docs)
- [ ] Prod secrets verified; internal URLs not marketed
- [ ] MySQL backup + restore tested; `/health` monitored
- [ ] Staging before prod; fresh-account smoke test
- [ ] No open P0s; marketing claims match shipped product

**Tier 2 (within 30 days of wider launch):** job worker, welcome email, 1 blog + distribution, disk alerts

**Tier 3 (before paid scale / teams):** AIOps, RBAC/audit, connector, activation metrics — see doc

- [ ] **Founder sign-off:** Tier 1 complete → OK to amplify content distribution

---

## C. GTM rhythm (ongoing)

*Detail: [roadmap/04-go-to-market.md](../roadmap/04-go-to-market.md) · [marketing/03-sales-motion.md](../roadmap/marketing/03-sales-motion.md)*

- [ ] Weekly founder review (30 min) — [07-metrics-and-milestones.md](../roadmap/07-metrics-and-milestones.md)
- [ ] Track: signups, WAU, activations, sprint pipeline stage
- [ ] **Cadence:** 1 blog/week · LinkedIn 3×/week · X daily light + 1 thread/week · Reddit comments — [01-channel-priority.md](../roadmap/marketing/01-channel-priority.md)
- [ ] **Distribution:** per-publish checklist each Monday — [distribution/01-per-publish-checklist.md](../roadmap/marketing/distribution/01-per-publish-checklist.md)
- [ ] ICP scoring on outreach list — [targeting-rules.yaml](../roadmap/marketing/targeting-rules.yaml)
- [ ] 2+ content pieces per month after Q1
- [ ] Pro waitlist conversations logged (inform future $50 / $100)
- [ ] One case study (named or anonymized) before Dec 2026

---

## D. Six-month A++ non-negotiables (by Dec 2026)

*Detail: [01-north-star-a-plus-plus.md](01-north-star-a-plus-plus.md)*

- [ ] Activation ≥ **35%** (pipeline or job within 7 days) — measured weekly
- [ ] **Job worker/queue** in production (not only BackgroundTasks)
- [ ] **≥1 connector** (S3 or Postgres read) in production
- [ ] **RBAC or workspace v1** shipped
- [ ] **Audit log** for mutations + job triggers
- [ ] **AIOps v0** — health, job failure rate, disk alerts
- [ ] **≥3** architecture sprints sold or delivered
- [ ] **≥1** public or anonymized case study
- [ ] CI green on main; staging before prod; backup + restore proven

### End-grade targets (re-score in [02-honest-grade-snapshot.md](02-honest-grade-snapshot.md))

- [ ] Solo practitioner: **A+**
- [ ] Small team: **A** (stretch A+)
- [ ] Enterprise platform: **B+**
- [ ] Enterprise + consulting: **A+**
- [ ] Engineering / ops: **A** (stretch A+)

---

## E. Year 1 quarters (product + business)

*Detail: [roadmap/05-year-one-roadmap.md](../roadmap/05-year-one-roadmap.md)*

### Q1 — Safe to invite customers

- [ ] Section **B** complete (Q1 sign-off)
- [ ] Section **A** planning items maintained

### Q2 — Activation & reliability

- [ ] Job worker/queue (staging → prod)
- [ ] Test schedule runner MVP
- [ ] OpenLineage on all major job types
- [ ] AIOps v0 started
- [ ] Case study #1 + webinar

### Q3 — Team & governance

- [ ] RBAC/workspace + audit log
- [ ] Connector v1
- [ ] Config export / portable bundle
- [ ] First $2k sprint delivered + playbook updated
- [ ] 5 paid-waitlist interviews

### Q4 — Monetization ready

- [ ] Entitlements in app (manual billing OK)
- [ ] Paid beta **or** extended talk-to-us (document in `03-pricing-and-packaging.md`)
- [ ] 3–5 enterprise clients or SOWs in flight
- [ ] Year 2 plan refresh

---

## F. Month-by-month (Jul–Dec 2026)

*Detail: [03-six-month-scorecard.md](03-six-month-scorecard.md)*

| Month | Focus | Done |
|-------|--------|------|
| **Jul** | Finish Q1 trust + 3 blogs + 50 outreaches + 2 sprint pitches | [ ] |
| **Aug** | Worker/queue staging; lineage on jobs; activation metric weekly | [ ] |
| **Sep** | Worker prod; schedule runner MVP; 1st sprint delivered | [ ] |
| **Oct** | RBAC/workspace; audit log; connector v1 | [ ] |
| **Nov** | AIOps v0; config export; sprints 2–3 | [ ] |
| **Dec** | Re-score grades; case study; entitlements; Year 2 plan | [ ] |

---

## G. Weekly founder checklist (copy each Monday)

- [ ] Signups / WAU / activations noted
- [ ] Deploys or incidents this week
- [ ] Enterprise: calls, proposals, deliveries
- [ ] Content shipped or scheduled
- [ ] **One priority** for the week (ties to sections B–F)
- [ ] Blocker added to [08-risks-and-mitigations.md](../roadmap/08-risks-and-mitigations.md) if new

---

## H. Monthly grade review (last Friday)

- [ ] New row in [02-honest-grade-snapshot.md](02-honest-grade-snapshot.md) score history
- [ ] Update month column in section **F**
- [ ] Refresh [01-product-state.md](../roadmap/01-product-state.md) if shipping changed

---

*Master checklist version: 2026-06-23 · Maintained in `goal/05-aligned-master-checklist.md`*
