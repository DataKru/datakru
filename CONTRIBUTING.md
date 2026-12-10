# Contributing to DataKru

Thanks for helping democratize enterprise-grade data and AI capabilities for
small and medium-sized enterprises. This guide matches the tooling DataKru
actually uses today.

## Before you start

1. Read the [Code of Conduct](CODE_OF_CONDUCT.md).
2. Skim the [README](README.md) and [docs/HONEST_POSITIONING.md](docs/HONEST_POSITIONING.md)
   so proposals match what is already shipped vs planned.
3. Check [docs/COMMUNITY_ROADMAP.md](docs/COMMUNITY_ROADMAP.md) for good first
   issues and contribution areas.
4. For security findings, follow [SECURITY.md](SECURITY.md) — never open a
   public issue with exploit details.

## Development environment

### Prerequisites

- **Python 3.11** (see `platform/toolchain.yaml`)
- `git`, and optionally Docker Desktop / Compose for Redis + Marquez
- No paid cloud credentials are required for the core local platform

### Setup

```bash
git clone https://github.com/DataKru/datakru.git
cd datakru
python3.11 -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install --upgrade pip
pip install -r requirements.txt
cp .env.example .env
```

Optional for async jobs and lineage locally:

```bash
docker compose up -d redis
# Marquez stack (optional): docker compose up -d marquez-db marquez marquez-web
```

Initialize a local SQLite database and seed users (local only):

```bash
python init_db.py
# or create a personal account via /auth/register after starting the app
```

Start the app:

```bash
python main.py
# optional hot reload while editing API code:
# DATAKRU_RELOAD=1 python main.py
```

Open http://localhost:8000 — health check: http://localhost:8000/health

More detail: [docs/LOCAL_INSTALL.md](docs/LOCAL_INSTALL.md).

## Forking and branching

1. Fork [DataKru/datakru](https://github.com/DataKru/datakru) on GitHub.
2. Clone **your** fork and add upstream:

```bash
git remote add upstream https://github.com/DataKru/datakru.git
git fetch upstream
git checkout main
git merge upstream/main
```

3. Create a topic branch from `main`:

| Prefix | Use |
|--------|-----|
| `fix/` | Bug fixes |
| `feat/` | New features |
| `docs/` | Documentation only |
| `chore/` | Tooling, CI, housekeeping |
| `test/` | Tests only |

Examples: `fix/job-status-race`, `feat/quality-rule-export`, `docs/local-install`.

Keep branches focused. Prefer small pull requests over mixed refactors.

## Coding standards

There is no separate formatter/linter gate in CI yet. Follow existing patterns:

- **Backend:** FastAPI routers in `app/routers/`, services in `app/services/`,
  SQLAlchemy models in `app/models/`, Pydantic schemas in `app/schemas/`.
- Prefer clear names and small functions over clever abstractions.
- Do not change production Kubernetes / deploy behavior unless the issue is
  explicitly about ops docs or safe defaults.
- Keep secrets out of the tree. Use `.env` (gitignored) and document new vars
  in `.env.example`.
- Distinguish **shipped** behavior from **roadmap** language in UI copy and docs.
- Frontend is server-rendered Jinja2 + Bootstrap/Tailwind + `static/js` — match
  neighboring templates rather than introducing a new SPA framework.

## Testing and validation

Primary test runner (also used in CI):

```bash
python -m unittest discover -s tests -p "test_*.py" -v
```

Voice microservice (when you touch `services/voice_service/`):

```bash
pip install -r services/voice_service/requirements.txt
pip install pytest
PYTHONPATH=services/voice_service python -m unittest discover -s services/voice_service/tests -p "test_*.py" -v
PYTHONPATH=services/voice_service pytest services/voice_service/tests -q -m "not live"
```

Useful smoke scripts (optional):

```bash
bash scripts/smoke_stranger_public.sh
```

Before opening a PR that changes runtime behavior:

1. Confirm `python main.py` still starts.
2. Hit `/health` and the feature path you changed.
3. Add or update unit tests under `tests/` when practical.

## Pull request process

1. Rebase or merge the latest `upstream/main`.
2. Push your branch to your fork.
3. Open a PR against **`DataKru/datakru:main`** using the PR template.
4. Fill in test notes and link issues (`Fixes #123`).
5. Keep discussion focused; prefer follow-up PRs for unrelated cleanup.
6. Maintainers may ask for changes — that is normal review, not rejection.

CI runs on pull requests to `main` (see `.github/workflows/ci.yml`).

## Bug reports and feature requests

Use the GitHub issue templates:

- **Bug report** — reproducible failures
- **Feature request** — new capabilities aligned with SME data/AI needs

Search existing issues first. Tag yourself as willing to implement when you can.

## Documentation contributions

Docs live primarily under `docs/`. High-value doc PRs:

- Clarify local install and troubleshooting
- Correct “shipped vs planned” claims
- Improve API / operator runbooks without leaking private infra
- Add diagrams or screenshots of **working** features only

Do not invent adoption metrics, testimonials, or completed roadmap items.

## Licensing of contributions

By contributing, you agree that your contributions are licensed under the
**Apache License, Version 2.0**, the same license as the project (`LICENSE`).
You represent that you have the right to submit the work under that license.

Do not add dependencies with licenses that conflict with Apache-2.0
distribution without maintainer approval. Prefer OSI-approved permissive
licenses (Apache-2.0, MIT, BSD).

## First-time contributors

Good starting points:

1. Issues labeled `good first issue` or `help wanted` (once labeled on GitHub)
2. Tasks in [docs/COMMUNITY_ROADMAP.md](docs/COMMUNITY_ROADMAP.md)
3. Documentation typos, broken links, and missing env-var notes
4. Additional unit tests around existing routers/services

A useful first PR is often small: one doc fix, one test, or one narrowly scoped
bug. If you are unsure where to start, open a Discussion or email
hello@datakru.com with “contributor onboarding” in the subject.

## Maintainer notes

- Canonical repository: **https://github.com/DataKru/datakru**
- Product site: **https://datakru.com/**
- Contact: hello@datakru.com
