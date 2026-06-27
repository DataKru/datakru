# Product state snapshot

**Last updated:** 2026-06-23  
**Environment:** Production on Hetzner k3s (`datakru.com`); dev overlay available.

## One-line summary

DataKru is a **beta-stage**, data-engineering-first SaaS: governed file-based pipelines, async jobs, MLflow ML Studio, lineage (Marquez), Metabase hooks, and a rule-based assistant—on an **open-source stack**, without Databricks/SageMaker as core engines.

## Shipped (customer-visible)

| Area | Entry points | Notes |
|------|--------------|-------|
| Auth & dashboard | `/auth/*`, Assistant on dashboard | Session cookie; per-user upload isolation |
| Ingestion | `/tools/ingestion` | CSV, Excel, Parquet, JSON; 100MB per file |
| EDA | `/tools/eda` | Profiling / summaries |
| Quality | `/tools/quality` | YAML-driven checks |
| Standardization | `/tools/standardization` | YAML-driven |
| Mapping | `/tools/mapping` | YAML-driven |
| Transformation | `/tools/transformation` | YAML-driven |
| Pipeline | `/tools/pipeline` | `config/master.yaml` catalog |
| Lineage | `/tools/lineage` | OpenLineage + Marquez |
| Testing | `/tools/testing` | Suites, executions (schedule runner partial) |
| Jobs | `/tools/jobs`, `/api/jobs` | Types: `pipeline`, `quality`, `ml_split`, `ml_train`, `ml_experiment` |
| ML Studio | `/tools/ml` | Train + predict via MLflow |
| BI | Metabase integration | External Metabase on k8s |
| Voice | `/voice-api` | Rule-based intents; ASR often off in prod |
| Marketing | `/`, `/platform`, `/about`, `/pricing` | Blog at `/blogs`; beta signup API |
| Legal (Q1) | `/privacy`, `/terms`, `/docs` | Minimal pages live |

## Not shipped / gaps (production customer)

| Gap | Impact | Pointer |
|-----|--------|---------|
| Connectors (S3, warehouses) | Upload-only limits enterprise data gravity | `docs/DATA_AGENT_ROADMAP.md` Part 1 |
| Job worker queue | Long jobs share app process | Part 1 pending |
| Test schedule runner | Cron modeled, not fully running | Part 3 |
| RBAC, audit trail | Weak governance story for teams | Part 2 |
| Billing / entitlements | No Stripe; tiers are policy + fair-use | `03-pricing-and-packaging.md` |
| CI/CD in repo | Manual Docker + kubectl deploy | `09-q1-trust-checklist.md` |
| SLM agent | Rules + voice only | Part 4–5 |
| MLflow ingress auth | Treat as internal; harden for multi-tenant | `docs/ML_OPENSOURCE_STACK.md` |

## Fair-use (free tier)

Enforced in app via [`app/utils/fair_use.py`](../app/utils/fair_use.py) (env-configurable). Documented in [`03-pricing-and-packaging.md`](03-pricing-and-packaging.md).

## Infra snapshot

- **App:** FastAPI monolith image `iamaditya010/datakru-app`
- **Data:** MySQL (prod); SQLite local fallback
- **Observability:** Health routes; full AIOps stack planned
- **Deploy:** See `docs/DEPLOY_RELEASE_CHECKLIST.md`

## Next monthly review questions

1. Did activation rate (first pipeline or job) improve?
2. Any incidents from job concurrency or storage?
3. Enterprise pipeline: sprints sold / delivered?
4. What shipped that should move from “gap” to “shipped”?
