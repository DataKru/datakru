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
| Warehouse dbt (Snowflake/BigQuery/Postgres adapters) | Not shipped | Models = dbt Core on DuckDB over uploaded projects/files |
| dbt Cloud / git sync / agent-written models | Not shipped | Models is deterministic company tooling; Disha does not run dbt in v1 |

## Voice / assistant

| Surface | Expectation set |
|---------|-----------------|
| Dashboard **Disha** panel | DataKru’s Disha; Sarvam-105b planner with rules fallback; **confirm before jobs**; can run quality/pipeline on latest file; not autonomous; vision/photos **not** shipped ([DISHA_MULTIMODAL.md](DISHA_MULTIMODAL.md)) |
| Homepage | Meet Disha; CSV quality first job; beta honesty; **coming next** festival demand analytics (not live). Atlas is **not** on the homepage. |
| `/atlas` waitlist + `/tools/atlas` | Early access; starter questions after sign-in; free-form still being built. Waitlist is separate (`source=atlas_waitlist`). |

## Festival GTM (through Dussehra 2026)

| Claim | Status |
|-------|--------|
| Festival demand forecast in-app | **Not live** — coming-next teaser for Dussehra / Diwali season; do not claim Diwali (~8 Nov) as a ship date |
| Fully AI analytics platform | **Do not claim** |
| Disha voice greeting | Live when `SARVAM_API_KEY` set; text always works |
| Public story until Dussehra (~16–17 Oct) | Invite-only / early access; Register stays open |

## Files touched in this audit

- `templates/marketing_home.html` — beta honesty, upload-first, Meet Disha, Dussehra/Diwali teaser
- `app/services/welcome_email.py` — coming-next festival teaser (plain text)
- `templates/pages/pricing.html` — Pro/Enterprise wording
- `templates/tools/pipeline.html` — schedule = manual only
- `templates/auth/dashboard.html` — Disha panel copy
- `templates/tools/models.html` / marketing tools — Models = dbt Core on DuckDB; not warehouse/agentic dbt

## Re-audit triggers

- New homepage hero or pricing bullets
- New `/blogs` posts that mention enterprise features
- Before Product Hunt or paid ads
- Before Dussehra open / when festival forecast ships (update this doc when forecast is live)
- Models / warehouse / dbt Cloud claims

**Last audit:** 2026-11-29 — homepage Atlas early-access copy; Models v1 still DuckDB + dbt Core only.
