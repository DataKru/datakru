# Community contribution roadmap

This page is the **public** view of where help is welcome. It deliberately
separates:

1. **Exists today** — safe to document, demo, and harden  
2. **Active development** — in flight on `main` / recent releases  
3. **Future roadmap** — ideas and gaps; **not** shipped features  

Do not treat roadmap items as completed functionality. For marketing honesty,
also read [HONEST_POSITIONING.md](HONEST_POSITIONING.md).

## Exists today (harden & extend)

- Upload-centric DE spine: ingest → quality → standardize → map → transform → pipeline → EDA
- Jobs API + runner for pipeline, quality, and ML-related job types
- Auth, per-user uploads, fair-use caps
- OpenLineage emission on key paths; optional Marquez
- ML Studio path with MLflow; Models via dbt Core + DuckDB
- Disha text assistant (voice optional with Sarvam)
- Markdown blog / changelog
- Unit test suite + GitHub Actions CI

## Active development (examples)

Status moves quickly — check recent commits, [CHANGELOG.md](../CHANGELOG.md),
and [DATA_AGENT_ROADMAP.md](DATA_AGENT_ROADMAP.md).

- Disha agent job planning and confirm-before-run flows (1.1 line of work)
- Atlas early-access / waitlist surfaces (not a finished enterprise catalog)
- Job queue reliability (Redis + RQ worker in more environments)
- Public-site QA and security header hardening

## Future roadmap (not shipped)

- Team RBAC / shared workspaces
- Cloud/object-store and warehouse connectors; CDC
- In-product cron / scheduled pipelines
- Warehouse-native dbt adapters; dbt Cloud / git sync
- Disha multimodal vision ([DISHA_MULTIMODAL.md](DISHA_MULTIMODAL.md))
- Festival demand forecasting as a product feature
- Broader agent autonomy (execution must remain tool-mediated)

## Contribution tracks

### First-time contributors

- Fix broken links and typos in README / `docs/`
- Add unit tests for pure helpers under `app/utils/`
- Improve `.env.example` comments for newly discovered variables
- Capture screenshots of **working** tool pages for docs (no secrets)

Suggested labels: `good first issue`, `docs`

### Documentation contributors

- Tutorials for SME CSV → quality → pipeline
- Troubleshooting based on real local install failures
- Architecture notes that match the Mermaid diagram in the README
- Keep [HONEST_POSITIONING.md](HONEST_POSITIONING.md) synchronized with UI copy

### Python / backend developers

- Expand job types and executor tests
- Harden error messages returned to the UI (no stack traces to end users)
- SQLite → MySQL compatibility for migration helpers
- Rate-limit / auth edge cases with tests

### Data engineers

- Additional quality rules and fixtures under `config/` + tests
- Sample datasets and golden-path smoke coverage
- Lineage completeness for more tool paths
- dbt/DuckDB examples for Models

### Frontend developers

- Accessibility and clarity on Jinja tool templates
- Jobs UI status/polling edge cases (`static/js/`)
- Dashboard empty states and first-run checklist UX
- Keep Bootstrap/Tailwind patterns consistent — no new SPA unless agreed

### AI / ML engineers

- ML Studio reliability when MLflow is down (clear UX)
- Evaluation helpers and regression fixtures for train/predict
- Disha tool-calling coverage with strict confirm-before-mutate
- Optional OpenAI-compatible provider seams without requiring paid keys in CI

## Recommended GitHub labels

Maintainers should create (if missing) and apply:

| Label | Intent |
|-------|--------|
| `good first issue` | Small, well-scoped, low-risk |
| `help wanted` | Maintainer would welcome external ownership |
| `docs` | Documentation only |
| `bug` | Defect in shipped behavior |
| `enhancement` | New or improved capability |
| `security` | Non-sensitive security hardening (vulns stay private) |
| `area:de` / `area:ml` / `area:ui` / `area:ops` | Optional routing |

## How items graduate

1. Issue filed with clear acceptance criteria  
2. Implementation + tests on a feature branch  
3. Docs updated; honesty audit if user-facing claims change  
4. CI green; maintainer review  
5. Only then described as **implemented** in README / positioning  

## Related internal backlogs

- [DEVELOPMENT_TASKS.md](DEVELOPMENT_TASKS.md)  
- [DATA_AGENT_ROADMAP.md](DATA_AGENT_ROADMAP.md)  
- [../goal/README.md](../goal/README.md)  
- [../roadmap/README.md](../roadmap/README.md)  

Those may include private ops or GTM detail. Prefer this community page when
directing new contributors.
