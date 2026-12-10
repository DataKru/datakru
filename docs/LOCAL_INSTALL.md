# Local installation

This guide is the detailed companion to the README quick start. Goal: run the
**core DataKru platform** on a developer machine **without paid cloud services**.

## Prerequisites

| Requirement | Notes |
|-------------|-------|
| Python **3.11** | Pinned in `platform/toolchain.yaml` and CI |
| pip + venv | Use a dedicated virtualenv |
| Disk | Space for `uploads/`, `output/`, optional MLflow artifacts |
| Optional Docker | Redis (jobs) and Marquez (lineage UI) |

**Not required for core local use:** MySQL, Redis, Marquez, MLflow, Metabase,
Sarvam, OpenAI, Brevo, Cloudflare Turnstile, or Kubernetes.

## Supported Python versions

| Version | Status |
|---------|--------|
| 3.11 | Supported (CI and production image) |
| 3.10 | Legacy `Dockerfile` still mentions 3.10 — prefer 3.11 |
| 3.12+ | Not validated in CI |

## 1. Clone and install dependencies

```bash
git clone https://github.com/DataKru/datakru.git
cd datakru
python3.11 -m venv .venv
source .venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt
```

`requirements.txt` aggregates:

- `requirements/base.txt` — FastAPI app, DE stack, jobs, blog
- `requirements/ml.txt` — scikit-learn, MLflow

Install time can be several minutes (scientific Python + MLflow).

## 2. Environment variables

```bash
cp .env.example .env
```

Minimum for local core:

| Variable | Default / guidance |
|----------|--------------------|
| _(none required)_ | SQLite DB at `./dataengineering_app.db` if `DATABASE_URL` unset |
| `SECRET_KEY` | Optional locally; **required** strong value in production |
| `DATAKRU_RELOAD` | `1` enables uvicorn reload (can interrupt long ML jobs) |

Common optional variables (see `.env.example` and code):

| Area | Variables |
|------|-----------|
| MLflow | `MLFLOW_TRACKING_URI`, `MLFLOW_EXPERIMENT_NAME`, `MLFLOW_UI_URL` |
| Jobs | `REDIS_URL`, `JOB_QUEUE_BACKEND`, `JOB_QUEUE_TIMEOUT` |
| Database | `DATABASE_URL` or `MYSQL_*` for MySQL |
| Email | `SMTP_*`, `PUBLIC_SITE_URL`, `CONSULTING_NOTIFY_TO` |
| Voice / LLM | `SARVAM_API_KEY`, `OPENAI_API_KEY`, `ATLAS_LLM_*` |
| Security / web | `COOKIE_SECURE`, `CORS_ALLOW_ORIGINS`, Turnstile keys |

If an optional integration’s key is missing, related features degrade or skip —
the app should still boot for core DE tools.

## 3. Database initialization

On startup, the FastAPI lifespan runs `Base.metadata.create_all` against the
configured engine (SQLite by default).

For an explicit init + local seed users:

```bash
python init_db.py
```

`init_db.py` creates tables and may seed **local-only** demo users. Treat those
credentials as development fixtures — never reuse them in shared or production
environments. Prefer registering your own account at `/auth/register`.

Hand-written migration helpers live under `migrations/` (not Alembic). Run them
only when a feature doc or PR explicitly requires it (for example job tables on
MySQL).

## 4. Start the application

```bash
python main.py
```

| URL | Purpose |
|-----|---------|
| http://localhost:8000 | App |
| http://localhost:8000/health | Liveness |
| http://localhost:8000/health/db | Database check |
| http://localhost:8000/api/reference | OpenAPI UI |
| http://localhost:8000/blogs | Markdown blog |

Create a user via `/auth/register`, then follow
[GETTING_STARTED_STRANGERS.md](GETTING_STARTED_STRANGERS.md) for the ingest →
pipeline → jobs → lineage path.

## 5. Optional Docker Compose services

From the repo root:

```bash
docker compose up -d redis
```

Point `.env` at Redis if you want RQ instead of in-process BackgroundTasks:

```bash
# REDIS_URL=redis://127.0.0.1:6379/0
# JOB_QUEUE_BACKEND=rq
```

Marquez (lineage UI) — note Marquez API also uses host port **5000**, which
collides with the default local MLflow UI port. Run one at a time, or remap
ports before combining them:

```bash
docker compose up -d marquez-db marquez marquez-web
# Marquez UI: http://localhost:3000
```

The Compose file does **not** start the DataKru app itself.

### App container (advanced)

```bash
docker build -f Dockerfile.prod -t datakru:local .
# Run with mounted volumes and env as needed; prefer documented k8s/prod flow
# for multi-service deployments: docs/DEPLOY_WORKFLOW.md
```

The older root `Dockerfile` targets Python 3.10 and is not the preferred path.

## 6. Optional MLflow UI

```bash
bash scripts/run_mlflow_ui.sh
# defaults align with .env.example → http://127.0.0.1:5000
```

If MLflow is down, the app still starts; ML train jobs will fail until the
tracking server is available.

## 7. Tests

```bash
python -m unittest discover -s tests -p "test_*.py" -v
```

Voice service (optional):

```bash
pip install -r services/voice_service/requirements.txt
pip install pytest
PYTHONPATH=services/voice_service python -m unittest discover -s services/voice_service/tests -p "test_*.py" -v
```

## Known limitations

- Core is **file-upload centric**; cloud object-store connectors are not shipped.
- Production docs describe a k3s / MySQL deployment; that path needs operator
  secrets and is separate from contributor local setup.
- Some tracked `k8s/*secret*.yaml` and deploy helper scripts contain
  **placeholder or legacy credentials** intended for private clusters — do not
  treat them as safe public defaults. Rotate anything ever used in a real
  environment (see maintainer security notes in the OSS readiness report).
- Marketing / GTM docs under `roadmap/` are internal planning material, not
  product guarantees.

## Next steps

- [CONTRIBUTING.md](../CONTRIBUTING.md)
- [GETTING_STARTED_STRANGERS.md](GETTING_STARTED_STRANGERS.md)
- [HONEST_POSITIONING.md](HONEST_POSITIONING.md)
- [COMMUNITY_ROADMAP.md](COMMUNITY_ROADMAP.md)
