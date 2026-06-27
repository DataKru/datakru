# Channel priority — is social media first?

**Short answer: no.** Social is **distribution**; the engine is **blog + SEO** on datakru.com, then **LinkedIn + X + Reddit** in that order for social, plus **email** for enterprise.

## Agreed stack (Year 1)

| Priority | Channel | Primary ICP | Job |
|----------|---------|-------------|-----|
| **1** | **Blog + SEO** | Practitioner + search | Canonical content; compounding traffic |
| **2** | **LinkedIn** | Practitioner + data lead | B2B trust, repurposed posts, enterprise visibility |
| **3** | **X** | Engineers, ML/data Twitter, “big tech” discourse | Threads, replies, reach beyond your network |
| **4** | **Reddit** | Practitioners in the trenches | Honest technical posts; comment-first |
| **5** | **Direct email / intros** | Enterprise data lead | Architecture sprint |
| **6** | **Product-led** | Signed-up users | Beta welcome, activation |
| **Defer** | Instagram, TikTok | — | Low B2B DE density unless you want brand experiments |

**Enterprise revenue** still comes mostly from **email/LinkedIn DMs + intros**, not Reddit. Reddit and X feed **signups and credibility**; LinkedIn bridges to **data leads**.

## Why X (not optional for you)

X still carries a dense **ML, infra, and indie-SaaS** crowd—often more technical and faster-moving than LinkedIn. Use it for:

- Blog threads (5–8 posts)
- Replies on MLflow, lineage, “small team MLOps,” anti-lakehouse takes
- Build in public (shipped CI, jobs, lineage screenshots)

**Weak on X:** long-term SEO, formal enterprise procurement. **Strong:** practitioners who influence tool choice.

## Why Reddit (yes, but different rules)

Reddit is worth it for **practitioner PLG**, not for spraying links.

| Subreddit | Fit | How to show up |
|-----------|-----|----------------|
| **r/dataengineering** | High | Answer “how do you orchestrate / quality / lineage” with experience; link blog only when it answers the thread |
| **r/datascience** | Medium | EDA, first ML workflow angles |
| **r/mlops** | High | MLflow, train jobs, small-team MLOps |
| **r/analytics** | Medium | Excel-to-pipeline, analyst pain |
| **r/selfhosted** | Medium–high | OSS stack, k8s, Marquez—when self-host story is honest |
| **r/SideProject** / **r/SaaS** | Low–medium | Occasional build-in-public; easy to sound promotional |

**Culture:** Reddit punishes marketing. Lead with **text in the post**, diagram or screenshot, “happy to answer questions.” Put the link **once**, at the end or in a comment if rules allow. Read each sub’s self-promo rules before posting.

**Frequency:** 1 valuable thread or 3–5 substantive comments per week > daily link posts.

## Time budget (lean founder, ~6–10 hrs/week GTM)

| Activity | Hours/week |
|----------|------------|
| Blog (write or polish) | 2–3 |
| LinkedIn: 2–3 posts (repurposed) | 1 |
| X: thread + 3–5 quality replies | 0.5–1 |
| Reddit: comments + 0–1 post | 0.5–1 |
| Enterprise outreaches | 1–2 |
| Beta follow-up + metrics | 0.5–1 |

## Default cadence (agreed rhythm)

| Channel | Frequency | What counts as “one” |
|---------|-----------|----------------------|
| **Blog + SEO** | **1× / week** (minimum **2× / month** if a week is heavy on product) | One published post on datakru.com |
| **LinkedIn** | **3× / week** | Text, carousel, or screenshot + link (usually from that week’s blog) |
| **X** | **Daily touch** — not always a new thread | **1 thread/week** (blog recap) + **short posts or replies on other days** (4–6/wk total actions) |
| **Reddit** | **3–5 comments / week** + **0–1 original post / month** | Helpful comments; posts only when you have a real technical story |

**Same week pattern (simple):**

- **Mon:** Ship blog (or Sun evening).
- **Tue:** LinkedIn post #1 + X thread (blog).
- **Wed:** LinkedIn post #2 + X replies (10–15 min).
- **Thu:** LinkedIn post #3 + Reddit comments.
- **Fri:** X short take or screenshot + optional Reddit.
- **Daily (X):** At least one of: reply, quote with take, or single tweet—**~5 min**; skip if nothing honest to say.

LinkedIn does **not** need daily posts; **3×/week** matches blog depth without noise. X is **daily light presence**, not **daily long-form**.

## Publish order (one piece of content → four surfaces)

```text
Blog on datakru.com (SEO canonical)
  → LinkedIn post (carousel or text + link + UTM)
  → X thread (hooks + bullets + link last tweet)
  → Reddit (self-post summary OR comment on existing thread; link if allowed)
```

## UTMs

| Channel | Example |
|---------|---------|
| LinkedIn | `utm_source=linkedin&utm_medium=social&utm_campaign=blog-{slug}` |
| X | `utm_source=x&utm_medium=social&utm_campaign=blog-{slug}` |
| Reddit | `utm_source=reddit&utm_medium=social&utm_campaign=r-dataengineering-{slug}` |
| Email | `utm_source=email&utm_medium=outbound&utm_campaign=architecture-sprint` |

See [04-targeting-and-automation.md](04-targeting-and-automation.md), [targeting-rules.yaml](targeting-rules.yaml), and [distribution/README.md](distribution/README.md).

## Rule

**Never lead with “check out my product” on Reddit or X.** Lead with a **specific problem** (lineage without Palantir, MLflow without SageMaker) and show your work.
