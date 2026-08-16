# Honest positioning audit (Tier 1)

Public surfaces reviewed for claims we **have not shipped**. Align with [10-wider-audience-ship-checklist.md](../roadmap/10-wider-audience-ship-checklist.md).

## Do not claim in marketing (until shipped)

| Claim | Status | Where we set expectation |
|-------|--------|---------------------------|
| Team RBAC / shared workspace | Not shipped | Beta strip on homepage; pricing Pro = waitlist |
| S3 / warehouse connectors | Not shipped | “Upload files today”; roadmap |
| 24/7 SLA / managed ops | Not shipped | Enterprise = consulting sprint, not product SLA |
| Scheduled pipelines (cron) | Not shipped | Pipeline UI: manual only; Pro lists “as they ship” |
| CDC / live DB/API ingestion | Not shipped | Homepage copy scoped to file upload |

## Voice / assistant

| Surface | Expectation set |
|---------|-----------------|
| Dashboard **Disha** panel | DataKru’s Disha; rules-based; confirm before side effects; TTS when Sarvam configured; ASR may be off |
| Homepage | Meet Disha; beta honesty; **Coming Ganesh Chaturthi** for AI festival demand (not live) |

## Festival GTM (Aug 15 2026)

| Claim | Status |
|-------|--------|
| Festival demand forecast in-app | **Not live** — teaser only |
| Fully AI analytics platform | **Do not claim** |
| Disha voice greeting | Live when `SARVAM_API_KEY` set; text always works |

## Files touched in this audit

- `templates/marketing_home.html` — beta honesty, upload-first, Meet Disha, Ganesh teaser
- `templates/pages/pricing.html` — Pro/Enterprise wording
- `templates/tools/pipeline.html` — schedule = manual only
- `templates/auth/dashboard.html` — Disha panel copy

## Re-audit triggers

- New homepage hero or pricing bullets
- New `/blogs` posts that mention enterprise features
- Before Product Hunt or paid ads
- Before Ganesh Chaturthi forecast demo (update this doc when forecast ships)

**Last audit:** 2026-08-09 — **pass** for Aug 15 live + teaser (forecast not claimed).
