# Year one roadmap

**Horizon:** June 2026 → June 2027 (rolling quarters from go-live of this plan).

Engineering tasks map to [`docs/DATA_AGENT_ROADMAP.md`](../docs/DATA_AGENT_ROADMAP.md). This doc is **outcome-oriented**.

## Q1 — Safe to invite customers

**Theme:** Trust, legal, limits, deploy discipline.

| Product | Done when |
|---------|-----------|
| CI on PR (unit tests) | `.github/workflows/ci.yml` green on main |
| Privacy + Terms live | `/privacy`, `/terms` linked from footer |
| Fair-use limits | Upload storage + job concurrency enforced |
| Onboarding v1 | Docs hub + one “first pipeline” path documented |
| Deploy checklist | [09-q1-trust-checklist.md](09-q1-trust-checklist.md) complete |

| GTM / business | Done when |
|----------------|-----------|
| Pricing page v2 | Three tiers visible |
| 3 flagship blogs published | See [04-go-to-market.md](04-go-to-market.md) |
| Beta outreach | 50 users contacted |
| Enterprise | 2 architecture sprint **pitches** delivered |

## Q2 — Activation and reliability

**Theme:** Jobs and lineage users can depend on.

| Product | Done when |
|---------|-----------|
| Job worker or queue | Long jobs not bound to web worker lifecycle |
| Test schedule runner | At least cron/interval executes suites |
| OpenLineage on all job types | Consistent `run_id` ↔ `job_id` where possible |
| AIOps v0 | Prometheus or equivalent on app + job failures |

| GTM / business | Done when |
|----------------|-----------|
| Case study #1 | Published (named or anonymized) |
| Webinar | “Governed pipelines in an afternoon” |
| ICP refine | Document learnings in `02-positioning-and-icp.md` |

## Q3 — Team and governance

**Theme:** Credible for multi-person teams and first paid conversations.

| Product | Done when |
|---------|-----------|
| RBAC or workspace v1 | Roles on datasets or projects |
| Audit log | Mutations and job triggers recorded |
| Connector v1 | e.g. S3 or Postgres read path |
| Config export | Portable YAML bundle per user/team |

| GTM / business | Done when |
|----------------|-----------|
| First $2k sprint **delivered** | Playbook updated with lessons |
| Partner conversations | 2 active threads |
| Paid waitlist interviews | 5 calls; decision toward $50 vs $100 |

## Q4 — Monetization ready

**Theme:** Entitlements and optional paid beta.

| Product | Done when |
|---------|-----------|
| Entitlements in app | Flags for storage/jobs/features (manual billing OK) |
| Pro gates defined | ML/schedules/team features mapped to tier |
| SLM v0 (optional) | Ollama-backed assistant **or** slip to Year 2 if enterprise load high |

| GTM / business | Done when |
|----------------|-----------|
| Paid beta **or** extended talk-to-us | Document choice in `03-pricing-and-packaging.md` |
| Enterprise | 3–5 clients or SOWs in flight |
| Year 2 plan | Refresh this file |

## Explicitly deferred (unless deal-driven)

- Dagster/Airflow as default orchestrator
- KServe, ClearML, multi-region HA
- Full connector catalog

## Quarter scorecard template

Copy at quarter end:

```markdown
### Q_ 20__ scorecard
- Activation rate: 
- WAU: 
- Sprints sold / delivered: 
- SOW revenue: 
- Incidents: 
- Shipped (bullets): 
- Slipped (bullets): 
- Next quarter #1 priority: 
```
