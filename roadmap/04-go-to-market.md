# Go-to-market

Year 1 strategy: **mixed PLG + enterprise consulting**. Revenue early from **$2k architecture sprints** and follow-on SOWs; free tier feeds funnel and product learning.

## North-star metrics

| Type | Metric |
|------|--------|
| PLG | Registered users; WAU on `/tools/*`; activation = first pipeline **or** job completed |
| Revenue | Discovery calls; architecture sprints **closed**; SOW revenue |
| Reliability | Deploys/week; incidents; job success rate on standard workloads |

Details: [07-metrics-and-milestones.md](07-metrics-and-milestones.md).

## Funnel

1. Visit (content, referral, direct)
2. Free account (`/auth/register`)
3. Activate (first pipeline or job within 7 days)
4. Expand (ML, lineage, testing)
5. Talk to us (Pro waitlist or enterprise)
6. Architecture sprint ($2k) → implementation SOW

## Channels (priority order)

Detail: [marketing/README.md](marketing/README.md) (social, sales, targeting automation).

1. **Content + SEO** — [`blogs/`](../blogs/); pillars below.
2. **Product-led** — onboarding from beta signups; in-app guidance; lineage screenshots for social.
3. **Founder-led enterprise** — LinkedIn, warm intros; lead with architecture sprint, not “buy SaaS.”
4. **Partners** — regional consultancies, MLflow/Marquez communities.
5. **Open core (optional Year 2)** — self-host guide or public slice if community motion desired.

## Architecture sprint — talk track (60 seconds)

“You have data in files and warehouses but no single governed path from ingest to ML. We run a fixed **architecture and restructure sprint**: we map what you have, compare it to a reference built on DataKru’s open stack, and deliver a prioritized plan. **$2,000**, one to two weeks. If you want us to build, that’s a separate SOW—we stay involved hands-on.”

**Discovery questions**

- Where does data land today (files, DB, SaaS)?
- Who runs pipelines today (scripts, spreadsheets, vendor)?
- What broke last time (quality, lineage, ML reproducibility)?
- Timeline and compliance constraints?

**CTA:** `aditya.padhi@datakru.com` · subject: `Architecture sprint`

## Q1 2026 content calendar

| Week (approx.) | Asset | Owner | Goal |
|----------------|-------|-------|------|
| W1 | Publish blog #1 | Founder | SEO + activation |
| W2 | Publish blog #2 | Founder | ML audience |
| W3 | LinkedIn: “first pipeline in 15 min” clip or carousel | Founder | PLG |
| W4 | Publish blog #3 | Founder | Governance |
| W5 | Email beta list: onboarding + fair-use limits explained | Founder | Trust |
| W6 | Outreach: 10 data leads (architecture sprint offer) | Founder | Pipeline |
| W7–8 | Draft case study skeleton (even if anonymized) | Founder | Q2 webinar prep |
| Ongoing | 2 posts/month minimum after Q1 | Founder | Compounding SEO |

Adjust dates on a rolling basis; track in a spreadsheet or `roadmap/content/` when added.

## Flagship blog topics (Q1)

### 1. YAML pipelines without a lakehouse

- **Audience:** Practitioners tired of vendor lock-in.
- **Outline:** Problem (repeatable ETL without a platform team) → DataKru pipeline catalog (`master.yaml`) → run + job → lineage screenshot.
- **CTA:** Free account; first pipeline checklist.
- **Slug idea:** `yaml-pipelines-without-a-lakehouse`

### 2. MLflow on a small team budget (no SageMaker)

- **Audience:** Engineers exploring ML without cloud ML tax.
- **Outline:** Train job → MLflow on k8s → predict API → when to upgrade to KServe (later).
- **CTA:** ML Studio tour; link `docs/LOCAL_ML.md`.
- **Slug idea:** `mlflow-small-team-without-sagemaker`

### 3. Lineage for teams that are not Palantir

- **Audience:** Data leads who need auditability without seven-figure contracts.
- **Outline:** OpenLineage events → Marquez → what to trace first (quality + pipeline jobs).
- **CTA:** Lineage tool walkthrough; enterprise sprint for architecture.
- **Slug idea:** `lineage-for-small-teams`

## Beta outreach (first 50 users)

- Source: `data/beta_signups.json` + new registrations.
- Personal email: welcome + link to blog #1 + offer 15-min feedback call.
- Track replies in spreadsheet (not in repo).

## Site checklist (GTM)

- [x] Pricing: Free | Pro coming soon | Enterprise from $2k
- [x] Privacy and Terms pages
- [x] Minimal `/docs` hub
- [ ] Calendar link for enterprise (optional Cal.com)
- [ ] Pro waitlist form (optional; email OK for now)
