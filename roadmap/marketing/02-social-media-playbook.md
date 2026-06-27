# Social playbook — LinkedIn, X, Reddit

DataKru voice: sentence case, concrete, no hype. See [design-philosophy](../../redesign/datakru-redesign/docs/design-philosophy.md).

**Channel order:** Blog (canonical) → LinkedIn → X → Reddit. Details: [01-channel-priority.md](01-channel-priority.md).

---

## LinkedIn (B2B home base)

**Why:** Data leads, analysts, engineers; best bridge to **$2k sprint** conversations.

**Profile:** Headline = governed DE + OSS stack. Featured = latest blog, `/pricing`, `/auth/register`.

| Post type | Example | CTA |
|-----------|---------|-----|
| Proof | Lineage or job screenshot | Free account |
| Teach | 5 bullets from blog | Read on datakru.com |
| Opinion | “Lineage without a lakehouse” | Discuss |
| Enterprise | Architecture sprint, not license pitch | Email |

**Frequency:** 3 posts/week (see [01-channel-priority.md](01-channel-priority.md) — default cadence). Quality > volume.

---

## X (big tech / ML scene)

**Why:** Fast technical discourse; reach outside your LinkedIn graph; good for **threads** and **reply-guy with substance** (not spam).

**What works**

- **Thread** after each blog: hook → problem → 4–6 bullets → screenshot → link + UTM on last tweet.
- **Replies** on posts about Databricks cost, MLflow, Airflow fatigue, “solo data person”—add one concrete insight; link only if asked.
- **Build in public:** one tweet when you ship something real (CI, fair-use, connector later).

**Accounts to engage (examples, not exhaustive)**  
Follow and reply thoughtfully: MLflow/Marquez OSS accounts, data eng influencers, indie founders in data tools—not for mass DMs.

**Frequency:** **Daily touch** — 1 **thread/week** (from blog) + replies or short posts on other days (~4–6 actions/week). See default cadence in [01-channel-priority.md](01-channel-priority.md).

**Do not:** automated follow/unfollow, reply bots, quote-tweet dunking competitors.

**UTM:** `utm_source=x&utm_medium=social&utm_campaign=blog-{slug}`

---

## Reddit (practitioner PLG)

**Why:** High-intent practitioners ask real questions; a good post can outperform a week of LinkedIn impressions.

**Mode 1 — Comment first (default)**  
Search or browse hot threads in target subs. Write **200+ word** helpful answers. Mention DataKru only if natural (“we run OpenLineage + Marquez on k3s for this”). Link to blog **only when** it directly answers the question.

**Mode 2 — Original post (1–2× / month max)**  
Use when you have a **technical story**, not a launch:

- Title: specific outcome (“How we trace pipeline runs with OpenLineage without Databricks”)
- Body: problem, approach, stack, limitations (upload-only today—be honest)
- Image: lineage or architecture diagram
- Link: one at bottom with disclosure (“I built DataKru; blog has full steps”)

**Target subreddits**

| Sub | Use |
|-----|-----|
| r/dataengineering | Pipelines, quality, orchestration |
| r/mlops | MLflow, train/deploy on small infra |
| r/datascience | EDA → first model path |
| r/selfhosted | OSS Marquez/MLflow/k3s angle when accurate |
| r/analytics | Analyst → governed pipelines |

**Read rules** for each sub (many limit self-promo to weekly megathreads).

**Do not:** cross-post the same promo to 5 subs; new account drive-by links; argue in comments.

**UTM:** `utm_source=reddit&utm_medium=social&utm_campaign=r-{subname}-{slug}`

---

## Shared: do not

- Auto-DM on any platform.
- Post roadmap features as shipped.
- Generic AI imagery or “data is oil” takes.

## Repurpose workflow

1. Publish `blogs/{slug}.md`.
2. **LinkedIn:** hook + bullets + screenshot + link.
3. **X:** thread (same bones, tighter).
4. **Reddit:** either tailored self-post or 2–3 comment placements that week—**not** copy-paste LinkedIn text.

Optional: schedule LinkedIn/X via Typefully or Buffer; **Reddit stays manual**.

## Sparse hashtags

LinkedIn/X: at most `#dataengineering` `#mlops` `#lineage`—or none.

## Content bank

Lineage screenshot, job success, MLflow metrics, “15 min first pipeline” steps → `roadmap/content/` when created.
