# DataKru — Data Engineering Platform

## Our Mission

DataKru aims to democratize the power of enterprise-grade data and AI platforms, enabling small and medium-sized enterprises to leverage big data, analytics and artificial intelligence to grow their businesses.

We believe access to powerful data infrastructure should not be limited by an organization's size, budget or technical resources.

Our mission is to build an accessible, scalable and community-driven open-source platform that bridges the gap between enterprise data capabilities and emerging businesses.

FastAPI app for ingestion, quality, EDA, pipelines, and a **Markdown blog** at `/blogs`.

## Documentation

| Topic | Location |
|--------|----------|
| **Platform toolchain (Python/packages upgrade)** | [platform/toolchain.yaml](platform/toolchain.yaml) · [platform/README.md](platform/README.md) |
| **Data & ops spec (current + future, ML/AI/MLOps/AIOps)** | [docs/DATA_AND_OPS_SPEC.md](docs/DATA_AND_OPS_SPEC.md) |
| **Data agent roadmap (detailed status)** | [docs/DATA_AGENT_ROADMAP.md](docs/DATA_AGENT_ROADMAP.md) |
| **Disha vision / multimodal (follow-on)** | [docs/DISHA_MULTIMODAL.md](docs/DISHA_MULTIMODAL.md) — documented, not in 1.1 |
| **Deploy: local → Git → Docker → Kubernetes** | [docs/DEPLOY_WORKFLOW.md](docs/DEPLOY_WORKFLOW.md) · [docs/DEPLOY_QUICK.md](docs/DEPLOY_QUICK.md) |
| **GitHub (canonical repo)** | [docs/GIT_AND_GITHUB.md](docs/GIT_AND_GITHUB.md) — **DataKru/datakru** only; ignore `iamadityapadhi/datakru` |
| **Blog (posts, templates, SEO)** | [BLOG_SETUP.md](BLOG_SETUP.md) |
| **Decap CMS (`/admin`)** | [docs/DECAP_CMS.md](docs/DECAP_CMS.md) |
| **Docker image & secrets** | [docs/APP-IMAGE-AND-SECRETS.md](docs/APP-IMAGE-AND-SECRETS.md) |
| **Kubernetes** | [k8s/README.md](k8s/README.md) · [k8s/TROUBLESHOOTING.md](k8s/TROUBLESHOOTING.md) |
| **ML local (train + predict v1)** | [docs/LOCAL_ML.md](docs/LOCAL_ML.md) |
| **Metabase (reference)** | [METABASE_QUICK_REFERENCE.md](METABASE_QUICK_REFERENCE.md) |
| **ML workflow (OSS AIOps & MLOps)** | [docs/ML_OPENSOURCE_STACK.md](docs/ML_OPENSOURCE_STACK.md) |
| **GTM, pricing, 1-year roadmap** | [roadmap/README.md](roadmap/README.md) |
| **Product grades & 6-month A++ goal** | [goal/README.md](goal/README.md) |
| **Master execution checklist** | [goal/05-aligned-master-checklist.md](goal/05-aligned-master-checklist.md) |

## Quick start (local)

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python main.py
```

Open http://localhost:8000 — blog at http://localhost:8000/blogs

## Stack

- **Backend:** FastAPI, SQLAlchemy, MySQL (see `app/database.py`)
- **UI:** Jinja2, Bootstrap (app shell), Tailwind on blog pages
- **Blog:** `blogs/*.md` + `templates/blogs/`, `static/blog/`

## Repo layout (short)

```
app/           # FastAPI routes and services
blogs/         # Post sources (Markdown) — must ship in the Docker image
admin/         # Decap CMS static UI → served at /admin
static/        # Assets including static/blog images
templates/     # HTML templates
k8s/           # Kubernetes manifests
oauth-proxy/   # Optional GitHub OAuth for Decap (see Dockerfile there)
```
