# Per-publish checklist (every blog)

Run this when a post is live on `https://datakru.com/blogs/{slug}`.

## Before publish

- [ ] Title + meta description set (SEO snippet in frontmatter / template)
- [ ] Slug matches plan in [../targeting-rules.yaml](../targeting-rules.yaml) `content_pillars` if applicable
- [ ] Screenshots captured (lineage, jobs, or tool UI)—anonymized data only
- [ ] Technical claims match [../../../goal/02-honest-grade-snapshot.md](../../../goal/02-honest-grade-snapshot.md) (no roadmap as shipped)

## Publish (canonical)

- [ ] Post live on datakru.com
- [ ] `sitemap.xml` will pick up on next crawl (or verify `/blogs` lists it)
- [ ] Build **UTM link** — [03-utm-and-attribution.md](03-utm-and-attribution.md)

## Distribute (same week)

| When | Channel | Action | Done |
|------|---------|--------|------|
| **Day 0 (publish day)** | Site | Blog live; optional beta email mention | [ ] |
| **Day 0** | X | Teaser tweet + reply with blog UTM link | [ ] |
| **Day +1** | X | **Thread** (5–8 tweets) — adapt from [../content/x-posts-start-thursday.md](../content/x-posts-start-thursday.md) | [ ] |
| **Day 0–2** | LinkedIn | Post #1: hook + 3 bullets + link | [ ] |
| **Day +2** | LinkedIn | Post #2: screenshot + one insight | [ ] |
| **Day +4** | LinkedIn | Post #3: opinion or “who this is for” | [ ] |
| **Week of publish** | Reddit | 3–5 comments on relevant threads; link only if it answers the question | [ ] |
| **Optional** | Reddit | 1 self-post summary (≤2/month total) — [02-channel-sops.md](02-channel-sops.md) | [ ] |
| **Optional** | Email | Beta list: one paragraph + link (not every post) | [ ] |

## After 7 days

- [ ] GA4: sessions on `/blogs/{slug}` by `utm_source` — [03-utm-and-attribution.md](03-utm-and-attribution.md)
- [ ] Note signups that week (manual DB or admin)
- [ ] One line in content log: what worked / what didn’t

## Content log (spreadsheet or `../content/log.md`)

Columns: `date | slug | linkedin | x | reddit | email | signups_notes`
