---
date: 2026-11-04
title: Models brings company-grade dbt to the workspace
slug: 2026-11-04-models-dbt
excerpt: A separate Models tool runs dbt Core on DuckDB. Deterministic jobs for companies — not an agentic transform.
---

Workspace Models only. Transformation, Disha intents, and Autopilot are unchanged.

- **Models** at `/tools/models` — start a sample dbt project or upload a zip, then run via Jobs (`dbt_run`).
- Engine is **dbt Core + DuckDB** over your workspace files. No warehouse connectors or dbt Cloud in this release.
- Not everything is agentic: Models is reviewable SQL for companies; Disha stays assistive for file quality and pipelines.
