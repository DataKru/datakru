<p align="center">
  <img src="static/logo/logo.svg" alt="DataKru logo" width="120" />
</p>

<h1 align="center">DataKru</h1>

<p align="center">
  <strong>Open-source data engineering and AI platform for small and medium-sized enterprises.</strong>
</p>

<p align="center">
  <a href="https://www.apache.org/licenses/LICENSE-2.0"><img src="https://img.shields.io/badge/License-Apache%202.0-blue.svg" alt="Apache 2.0 License" /></a>
  <a href="https://github.com/DataKru/datakru/actions/workflows/ci.yml"><img src="https://github.com/DataKru/datakru/actions/workflows/ci.yml/badge.svg" alt="CI status" /></a>
  <a href="https://www.python.org/downloads/"><img src="https://img.shields.io/badge/python-3.11-blue.svg" alt="Python 3.11" /></a>
  <a href="https://datakru.com/"><img src="https://img.shields.io/badge/website-datakru.com-0B5FFF.svg" alt="Website" /></a>
</p>

<p align="center">
  <a href="https://datakru.com/">Website</a> ·
  <a href="docs/LOCAL_INSTALL.md">Install</a> ·
  <a href="docs/README.md">Docs</a> ·
  <a href="docs/COMMUNITY_ROADMAP.md">Roadmap</a> ·
  <a href="CONTRIBUTING.md">Contribute</a> ·
  <a href="SECURITY.md">Security</a>
</p>

---

## Mission

DataKru’s mission is to **democratize enterprise-grade data and AI capabilities**, enabling small and medium-sized enterprises to leverage big data, analytics, and artificial intelligence to grow their businesses **without requiring enterprise-scale engineering resources**.

We believe access to powerful data infrastructure should not be limited by an organization’s size, budget, or technical resources. DataKru is building an accessible, scalable, community-driven open-source platform that bridges enterprise data capabilities and emerging businesses.

## Problems DataKru solves

SMEs often face the same data problems as large enterprises — messy CSVs, unverified pipelines, no lineage, brittle spreadsheets, and AI experiments that never reach production — but without a platform team to buy and operate a full lakehouse stack.

DataKru provides a **self-hostable, upload-first platform** that covers the practical path from raw files to quality checks, pipelines, lineage, light ML, and an optional assistant — with honest limits documented for what is still on the roadmap.

## Who it is for

| Audience | Typical use |
|----------|-------------|
| SME operators & analysts | Upload sales/ops CSVs, run quality checks, explore profiles |
| Lean data teams | Stand up governed file → pipeline → jobs workflows without a large platform org |
| Founders / consultants | Demo and deliver data workflows for clients on a single self-hosted stack |
| Contributors | Extend DE tools, docs, ML paths, or the Disha assistant surface |

**Practical business use cases (implemented today):** festive / retail CSV quality, pipeline runs on uploaded files, job history for auditability, lineage emission for pipeline/quality jobs, tabular ML train/predict via ML Studio (local MLflow), dbt Core models on DuckDB over uploaded projects.

## Maturity

DataKru is an **actively developed open-source project** with a working core DE spine and a public beta product at [datakru.com](https://datakru.com/). Treat it as early community software: strong for local evaluation and contribution, not a claim of enterprise SLA or full lakehouse parity.

See [docs/HONEST_POSITIONING.md](docs/HONEST_POSITIONING.md) for claims that are **not** shipped (RBAC workspaces, S3 connectors, cron scheduling, CDC, warehouse dbt adapters, and more).

## Features

### Implemented today

- **Ingestion** — CSV, Excel, Parquet, JSON uploads with encoding detection
- **Data quality** — configurable checks and reports
- **Standardization, mapping, transformation** — YAML-driven DE steps
- **Pipelines & jobs** — run pipelines/quality (and ML job types) with logs/artifacts; Redis + RQ optional locally
- **EDA** — automated profiling summaries
- **Lineage** — OpenLineage events; optional Marquez for visualization
- **Auth** — register/login, per-user upload isolation, fair-use caps
- **ML Studio** — train/predict paths with MLflow tracking (local UI optional)
- **Models** — dbt Core on DuckDB over uploaded files/projects
- **Disha assistant** — dashboard chat planner; voice when `SARVAM_API_KEY` is set; confirm-before-jobs
- **Blog / changelog** — Markdown content at `/blogs` and `/changelog`
- **Health** — `/health` and `/health/db`

### Planned / not shipped yet

Do **not** treat these as available features:

- Team RBAC / shared workspaces
- Native S3 / warehouse connectors and CDC
- Cron / scheduled pipeline execution in-product
- Warehouse dbt (Snowflake/BigQuery/Postgres adapters), dbt Cloud, agent-written models
- Disha vision / photo-to-table ([docs/DISHA_MULTIMODAL.md](docs/DISHA_MULTIMODAL.md))
- Festival demand forecasting as a live product feature

Details: [docs/COMMUNITY_ROADMAP.md](docs/COMMUNITY_ROADMAP.md) · [docs/DATA_AGENT_ROADMAP.md](docs/DATA_AGENT_ROADMAP.md)

## Screenshots

<p align="center">
  <img src="static/demo/disha-demo-poster.png" alt="DataKru Disha assistant demo" width="720" />
  <br />
  <em>Disha assistant on the DataKru dashboard (demo poster). Video: <a href="static/demo/disha-demo.mp4">disha-demo.mp4</a></em>
</p>

<p align="center">
  <img src="redesign/landing-page-desktop.png" alt="DataKru landing page" width="720" />
  <br />
  <em>Public landing experience (design capture).</em>
</p>

## Architecture

```mermaid
flowchart TB
  subgraph clients [Clients]
    Browser[Web browser]
  end

  subgraph app [DataKru FastAPI app]
    UI[Jinja2 UI /tools]
    API[REST APIs /api/*]
    Auth[Auth + sessions]
    Jobs[Job runner]
    Agent[Disha assistant]
  end

  subgraph storage [Local / optional services]
    SQLite[(SQLite default)]
    MySQL[(MySQL production)]
    Uploads[uploads/ + artifacts]
    Redis[(Redis + RQ optional)]
    MLflow[MLflow optional]
    Marquez[Marquez / OpenLineage optional]
    Metabase[Metabase optional]
  end

  Browser --> UI
  Browser --> API
  UI --> Auth
  API --> Auth
  API --> Jobs
  Agent --> API
  Jobs --> Uploads
  API --> SQLite
  API --> MySQL
  Jobs --> Redis
  API --> MLflow
  Jobs --> Marquez
  API --> Metabase
```

Core path needs only **Python 3.11 + SQLite**. Redis, Marquez, MLflow, Metabase, and external LLM/voice keys are optional enhancements.

## Quick start

### Prerequisites

- Python **3.11**
- `pip` and a virtual environment
- Optional: Docker Compose for Redis / Marquez

### Python (recommended for contributors)

```bash
git clone https://github.com/DataKru/datakru.git
cd datakru
python3.11 -m venv .venv
source .venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt
cp .env.example .env
python init_db.py          # creates SQLite tables + local seed users
python main.py             # http://localhost:8000
```

- App: http://localhost:8000  
- Health: http://localhost:8000/health  
- API reference: http://localhost:8000/api/reference  
- Blog: http://localhost:8000/blogs  

Full guide (env vars, migrations, optional services, troubleshooting):
**[docs/LOCAL_INSTALL.md](docs/LOCAL_INSTALL.md)**

### Docker Compose (supporting services)

`docker-compose.yml` starts **Redis** and the **Marquez** stack. It does **not** currently run the DataKru app container — run the app with Python as above, then optionally:

```bash
docker compose up -d redis
# optional lineage UI stack:
docker compose up -d marquez-db marquez marquez-web
```

Production-oriented image build: `Dockerfile.prod` (Python 3.11). See [docs/APP-IMAGE-AND-SECRETS.md](docs/APP-IMAGE-AND-SECRETS.md) and [platform/README.md](platform/README.md).

> **Note:** No paid cloud APIs are required for core local use. Voice (Sarvam), email (Brevo SMTP), Turnstile, and LLM-backed Atlas features need optional keys — the platform still runs without them.

## Technology stack

| Layer | Choices |
|-------|---------|
| Runtime | Python 3.11 (`platform/toolchain.yaml`) |
| API | FastAPI, Uvicorn, Pydantic, SQLAlchemy 2 |
| UI | Jinja2 templates, Bootstrap, Tailwind (blog), `static/js` |
| Data | pandas, DuckDB, dbt Core, ydata-profiling |
| Jobs | FastAPI BackgroundTasks; optional Redis + RQ |
| ML / lineage | scikit-learn, MLflow 3.2, OpenLineage, Marquez |
| Deploy | Docker, Kubernetes manifests under `k8s/` |

## Documentation

| Document | Purpose |
|----------|---------|
| [docs/README.md](docs/README.md) | Documentation index |
| [docs/LOCAL_INSTALL.md](docs/LOCAL_INSTALL.md) | Local install & developer setup |
| [docs/GETTING_STARTED_STRANGERS.md](docs/GETTING_STARTED_STRANGERS.md) | First-run product path |
| [docs/HONEST_POSITIONING.md](docs/HONEST_POSITIONING.md) | Shipped vs not-shipped claims |
| [docs/COMMUNITY_ROADMAP.md](docs/COMMUNITY_ROADMAP.md) | Public contribution roadmap |
| [docs/THIRD_PARTY_NOTICES.md](docs/THIRD_PARTY_NOTICES.md) | Dependency attributions |
| [CONTRIBUTING.md](CONTRIBUTING.md) | How to contribute |
| [SECURITY.md](SECURITY.md) | Private vulnerability reporting |
| [SUPPORT.md](SUPPORT.md) | How to get help |
| [CHANGELOG.md](CHANGELOG.md) | Release notes |

Engineering and ops references (deploy, k8s, agent internals) live under `docs/` and are linked from the [docs index](docs/README.md).

## Public roadmap

High-level themes suitable for community contribution:

1. **Developer experience** — install clarity, tests, lint/format gates
2. **Data engineering depth** — more job types, connectors (when designed), scheduling
3. **Governance** — stronger tenancy/RBAC when ready
4. **ML / AI** — ML Studio hardening, Disha tool coverage (no fabricated autonomy)
5. **Docs & samples** — SME-oriented tutorials and fixtures

Actionable starter tasks by contributor type:
**[docs/COMMUNITY_ROADMAP.md](docs/COMMUNITY_ROADMAP.md)**

Suggested GitHub labels: `good first issue`, `help wanted`, `docs`, `bug`, `enhancement`, `security`.

## Contributing

We welcome issues, docs, tests, and code. Start with [CONTRIBUTING.md](CONTRIBUTING.md) and the [Code of Conduct](CODE_OF_CONDUCT.md).

```bash
python -m unittest discover -s tests -p "test_*.py" -v
```

## License

Licensed under the **Apache License, Version 2.0**. See [LICENSE](LICENSE) and [NOTICE](NOTICE).

## Maintainers

- **Maintainer:** Aditya Narayan Padhi  
- **Organization:** [DataKru](https://github.com/DataKru)  
- **Contact:** [hello@datakru.com](mailto:hello@datakru.com)  
- **Canonical repository:** https://github.com/DataKru/datakru  

Copyright 2026 Aditya Narayan Padhi — see [NOTICE](NOTICE).
