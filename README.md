# DataKru — Data Engineering Platform

FastAPI app for ingestion, quality, EDA, pipelines, and a **Markdown blog** at `/blogs`.

## Documentation

| Topic | Location |
|--------|----------|
| **Deploy: local → Git → Docker → Kubernetes** | [docs/DEPLOY_WORKFLOW.md](docs/DEPLOY_WORKFLOW.md) |
| **Blog (posts, templates, SEO)** | [BLOG_SETUP.md](BLOG_SETUP.md) |
| **Decap CMS (`/admin`)** | [docs/DECAP_CMS.md](docs/DECAP_CMS.md) |
| **Docker image & secrets** | [docs/APP-IMAGE-AND-SECRETS.md](docs/APP-IMAGE-AND-SECRETS.md) |
| **Kubernetes** | [k8s/README.md](k8s/README.md) · [k8s/TROUBLESHOOTING.md](k8s/TROUBLESHOOTING.md) |
| **Metabase (reference)** | [METABASE_QUICK_REFERENCE.md](METABASE_QUICK_REFERENCE.md) |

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
