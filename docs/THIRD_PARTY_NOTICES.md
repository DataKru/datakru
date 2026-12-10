# Third-party notices and dependency licenses

DataKru is licensed under the Apache License, Version 2.0. This document
summarizes major third-party components used by the project for attribution and
license-awareness. It is **not** legal advice.

Upstream license texts remain authoritative. When distributing binaries or
container images, include this file together with `LICENSE` and `NOTICE`.

## How this list was produced

- Direct dependencies from `requirements/base.txt`, `requirements/ml.txt`, and
  related service requirement files
- Notable bundled/optional services referenced in Compose / docs (Marquez,
  MLflow, Metabase, Redis, PostgreSQL)
- Vendored or static assets under `static/` where applicable

A full SPDX inventory of every transitive package should be regenerated with a
license scanner (for example `pip-licenses` or `pip-audit` + a license report)
before a formal distribution release. See the OSS readiness notes for gaps.

## Application dependencies (direct)

| Component | Typical license | Role in DataKru |
|-----------|-----------------|-----------------|
| FastAPI | MIT | HTTP API framework |
| Uvicorn | BSD-3-Clause | ASGI server |
| Starlette | BSD-3-Clause | FastAPI dependency |
| Pydantic | MIT | Validation / settings |
| SQLAlchemy | MIT | ORM |
| Alembic | MIT | *(not currently used; migrations are hand-written)* |
| Jinja2 | BSD-3-Clause | Templates |
| pandas | BSD-3-Clause | Tabular processing |
| NumPy | BSD-3-Clause | Numerics |
| SciPy | BSD-3-Clause | Scientific routines |
| PyArrow | Apache-2.0 | Parquet / Arrow |
| openpyxl | MIT | Excel |
| ydata-profiling | MIT | Profiling / EDA assist |
| Plotly | MIT | Charts |
| scikit-learn | BSD-3-Clause | Classical ML |
| MLflow | Apache-2.0 | Experiment tracking |
| dbt-core | Apache-2.0 | SQL transforms orchestration |
| dbt-duckdb | Apache-2.0 | dbt adapter |
| DuckDB | MIT | Embedded analytics engine |
| OpenLineage Python | Apache-2.0 | Lineage events |
| Redis (client) / RQ | MIT / BSD-ish (RQ: BSD) | Optional job queue |
| fakeredis | BSD / MIT family | Tests |
| PyMySQL | MIT | MySQL driver |
| psycopg2-binary | LGPL-3.0 with exceptions / dual | PostgreSQL driver (Marquez/Metabase stacks) |
| bcrypt / Passlib | Apache-2.0 / BSD | Password hashing |
| python-jose | MIT | JWT |
| cryptography | Apache-2.0 OR BSD-3-Clause | Crypto primitives |
| httpx / requests | BSD / Apache-2.0 | HTTP clients |
| Markdown / python-frontmatter | BSD / MIT | Blog rendering |
| python-dotenv | BSD-3-Clause | `.env` loading |
| PyYAML | MIT | Config |

**Watch items:**

- `psycopg2-binary` has historically used LGPL-oriented licensing. Confirm the
  exact license version you ship and whether dynamic linking obligations apply
  to your distribution model. Prefer documenting the decision before offering
  binary releases.
- Pin ages: some packages (for example older `cryptography`, `requests`,
  `python-jose`) should be reviewed for security advisories via `pip-audit`.

## Optional / companion services

| Service | License (typical) | Notes |
|---------|-------------------|-------|
| Redis | BSD-3-Clause | `docker-compose.yml` |
| PostgreSQL | PostgreSQL License | Marquez / Metabase DBs |
| Marquez | Apache-2.0 | Lineage backend/UI images |
| MLflow server image | Apache-2.0 | `ghcr.io/mlflow/mlflow` |
| Metabase | AGPL-3.0 (open source edition) | **Important:** embedding or distributing Metabase may trigger AGPL obligations. DataKru’s integration is optional and often side-car deployed; review before shipping a combined distribution. |

## Frontend / static

| Asset | Notes |
|-------|-------|
| Bootstrap / Tailwind (CDN or built CSS as used in templates) | Follow upstream MIT / Tailwind licenses |
| Brand logos under `static/logo/`, `static/brand/`, `logo/` | DataKru trademarks/brand assets — Apache-2.0 covers the software; trademarks are not freely rebrandable. Do not imply endorsement when forking. |
| Demo media under `static/demo/` | Project demo assets for documentation |

## Proprietary / SaaS APIs (optional at runtime)

These are **not** redistributed as source in this repository; they are remote
APIs invoked when operators supply keys:

- Brevo (SMTP email)
- Sarvam (voice / assistant)
- OpenAI-compatible LLM endpoints (Atlas / optional brain providers)
- Cloudflare Turnstile

Using those services is subject to each vendor’s terms. Core DataKru runs
without them.

## Conflicts and maintainer actions

| Finding | Severity | Recommendation |
|---------|----------|----------------|
| No historical `LICENSE` file (added in OSS readiness work) | Resolved by adding Apache-2.0 | Keep `LICENSE` + `NOTICE` in all releases |
| Metabase AGPL when bundled | Potential conflict if combined distribution | Keep Metabase optional/side-car; avoid copying Metabase source into this repo |
| `psycopg2-binary` LGPL heritage | Review | Confirm license text for the pinned version; consider `psycopg` (v3) migration |
| Tracked k8s/deploy credential placeholders | Security | Rotate any real usage; replace with sealed secrets / templates (no history rewrite without approval) |

## Regenerating a machine-readable report

Example (maintainer machine, after installing deps):

```bash
pip install pip-licenses pip-audit
pip-licenses --format=markdown --output-file=docs/generated-pip-licenses.md
pip-audit -r requirements.txt
```

Do not commit generated files that include private environment data. Review
output before publishing.
