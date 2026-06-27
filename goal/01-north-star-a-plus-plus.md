# North star: A++ in 6 months

## Goal

**Reach A++** on the product scorecard for every lens that matters to DataKru’s mixed PLG + enterprise motion—not marketing grade inflation, **customer-observable quality**.

| | |
|--|--|
| **Start** | June 2026 (baseline in [02-honest-grade-snapshot.md](02-honest-grade-snapshot.md)) |
| **Target** | **December 2026** |
| **Horizon** | 6 months |

## What we are optimizing for

1. **Practitioners** can activate without founder help and come back weekly.
2. **Small teams** can share work with basic governance and trust the job layer.
3. **Enterprise buyers** see a platform **and** a consulting path that matches reality—not slideware.
4. **Engineering** can ship weekly without fear (CI, workers, observability, backups).

## How grading works

- Letter grades are **relative to “would I bet my reputation on this for that segment?”**
- **A++** = best-in-class for our wedge (governed OSS-aligned DE for small teams)—not “beats Databricks on everything.”
- Full rubric: [04-rubric-what-a-plus-plus-means.md](04-rubric-what-a-plus-plus-means.md).

## Non-negotiables for calling December a win

By end of month 6, **all** of the following must be true (details in scorecard):

- [ ] Activation ≥ **35%** of new signups complete pipeline or job within 7 days (measured, not guessed).
- [ ] Job layer: **dedicated worker/queue**; no critical reliance on in-process background tasks for production jobs.
- [ ] **≥1 connector** beyond upload (e.g. S3 or Postgres read path) in production.
- [ ] **RBAC or workspace v1** + **audit log** for mutations and job triggers.
- [ ] **AIOps v0**: dashboards/alerts on health, job failure rate, disk.
- [ ] **≥3 architecture sprints** sold or delivered; **≥1** public or anonymized case study.
- [ ] CI green on main; staged deploy before prod; **MySQL backup + tested restore** once.

Missing any item caps the overall grade at **A** until fixed—we do not label A++ on vibes.

## Links

- Execution quarters: [roadmap/05-year-one-roadmap.md](../roadmap/05-year-one-roadmap.md) (Q2–Q3 carry most of this goal).
- Risks: [roadmap/08-risks-and-mitigations.md](../roadmap/08-risks-and-mitigations.md).
- Weekly metrics: [roadmap/07-metrics-and-milestones.md](../roadmap/07-metrics-and-milestones.md).
