# Enterprise consulting playbook

Offer: **Architecture & restructure sprint** starting at **$2,000 USD** (fixed scope). Optional **Phase 2: implementation SOW**.

Contact: **aditya.padhi@datakru.com**

---

## 1. Offer summary (client-facing)

**DataKru architecture & restructure sprint**

We map how your data moves today, identify structural gaps, and deliver a **target reference architecture** built on DataKru’s open-source-aligned platform (governed pipelines, jobs, lineage, MLflow)—without prescribing a Databricks-style lakehouse unless you truly need one.

| | |
|--|--|
| **Investment** | From **$2,000** (fixed) |
| **Duration** | 1–2 calendar weeks from kickoff |
| **Format** | Remote interviews + async review + readout workshop |
| **Deliverable** | Written report (PDF/Google Doc) + 60–90 min presentation |

**Not included:** building pipelines in production, custom connectors, on-call SLA, license fees for third-party tools you choose to host.

---

## 2. Scope

### In scope ($2k)

- Stakeholder interviews (up to **5 sessions**, 45 min each)
- Current-state data flow diagram (sources → transforms → consumers)
- Inventory of tools, files, and pain points
- Gap analysis vs DataKru capabilities ([01-product-state.md](01-product-state.md))
- Target reference architecture (logical + deployment options: SaaS, dedicated k8s, hybrid)
- Prioritized backlog (90-day) with effort bands (S/M/L)
- Security & tenancy notes (auth, data residency, secrets)
- Readout workshop with Q&A

### Out of scope (Phase 2 SOW)

- Hands-on pipeline implementation
- Custom connector development
- 24/7 operations or managed hosting
- Training beyond readout (can be add-on)
- Legal/compliance certification (we note gaps; you engage counsel)

---

## 3. Timeline (10 business days typical)

| Day | Activity |
|-----|----------|
| 0 | Signed agreement + invoice (50% upfront optional) |
| 1 | Kickoff: goals, access, interview schedule |
| 2–4 | Interviews + document review |
| 5–7 | Draft architecture + backlog |
| 8 | Internal QA of deliverable |
| 9 | Send report draft |
| 10 | Readout workshop (60–90 min) |
| +3 | Final report incorporating feedback |

---

## 4. Sprint agenda (readout workshop)

1. **Recap goals** (5 min)
2. **Current state** — diagram walkthrough (15 min)
3. **Pain themes** — quality, lineage, ML, ops (10 min)
4. **Target architecture** — components, DataKru fit, gaps (20 min)
5. **90-day backlog** — priorities 1–10 (15 min)
6. **Security & tenancy** — must-fix vs later (10 min)
7. **Phase 2 options** — implementation SOW shapes (10 min)
8. **Q&A** (15 min)

---

## 5. Deliverable outline (report TOC)

1. Executive summary (1 page)
2. Engagement context and goals
3. Current-state architecture
4. Findings (thematic: ingest, quality, orchestration, lineage, ML, ops)
5. Target reference architecture
6. DataKru mapping (what to use day 1 vs configure vs build custom)
7. Prioritized backlog (90 days)
8. Risks and dependencies
9. Recommended Phase 2 SOW options
10. Appendix: interview notes (sanitized), glossary

---

## 6. Proposal template (copy-paste)

```text
Subject: DataKru — architecture & restructure sprint for [Company]

Hi [Name],

Thanks for [context]. Based on our conversation, I recommend a fixed-scope
Architecture & Restructure Sprint before any build work.

What you get:
• Current-state data flow and gap analysis
• Target reference architecture (SaaS / k8s / hybrid options)
• 90-day prioritized backlog aligned to DataKru’s open stack
• Written report + 60–90 min readout with your team

Investment: USD 2,000 (1–2 weeks, remote).
Implementation (pipelines, connectors, rollout) is a separate SOW if you want
us hands-on—we typically scope that after this sprint.

If that fits, I’ll send a one-page SOW and we can schedule kickoff [dates].

Best,
[Name]
aditya.padhi@datakru.com
```

---

## 7. One-page SOW (internal template)

```text
STATEMENT OF WORK — Architecture & Restructure Sprint

Client: [Legal name]
Provider: DataKru / [Your entity]
Effective: [Date]
Fee: USD 2,000 (fixed)
Payment: [100% on signing | 50% / 50% on delivery]

Scope: As described in DataKru Enterprise Playbook v2026-06 (in scope section).
Client will provide: timely interview access, sample diagrams/docs, point of contact.
Provider will deliver: final report + one readout session within 10 business days
of kickoff, excluding client delays.

Change requests outside scope require written change order.
Confidentiality: mutual NDA if required; client data used only for this engagement.

Signatures: ___________________
```

---

## 8. Phase 2 SOW types (pricing: custom)

| Type | Typical contents |
|------|------------------|
| **Build sprint** | 2–4 weeks: N pipelines on DataKru, job wiring, lineage |
| **Connector** | Single source (S3, Postgres, etc.) read path + docs |
| **Rollout** | Staging/prod, training, runbooks |
| **Retainer** | N hours/month architecture + review |

Price implementation from day rates or fixed bids after $2k sprint reduces unknowns.

---

## 9. Qualification (say no when)

- No decision-maker access within 2 weeks
- Expectation of unlimited build for $2k
- Requirement for certified compliance outcome in sprint fee alone
- No willingness to share even high-level data flows

---

## 10. Post-sprint

- Update [03-pricing-and-packaging.md](03-pricing-and-packaging.md) decision log if packaging changes
- Anonymized learnings → blog or case study ([04-go-to-market.md](04-go-to-market.md))
- File deliverable off-repo (client confidential)

*Playbook version: 2026-06-23*
