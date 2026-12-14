from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request, HTTPException, Form
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, FileResponse, RedirectResponse
import os
import uvicorn
import json
import numpy as np
import traceback
import logging

# Load environment variables from .env file (if python-dotenv is installed)
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    # python-dotenv not installed, using system environment variables
    pass

from app.services.mlflow_config import apply_local_defaults
from app.services.shift.llm import load_local_env_file

# Local development only: optional git-ignored .openaienv supplies Shift's provider key (see docs/SHIFT_LLM.md).
load_local_env_file()

apply_local_defaults()

# Setup logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Custom JSON encoder to handle NumPy types
class NumpyEncoder(json.JSONEncoder):
    def default(self, obj):
        if isinstance(obj, np.integer):
            return int(obj)
        elif isinstance(obj, np.floating):
            return float(obj)
        elif isinstance(obj, np.ndarray):
            return obj.tolist()
        return super(NumpyEncoder, self).default(obj)

# Import routers - add auth and web pages
from app.routers import ingestion, quality, standardization, mapping, transformation, pipeline, auth, web_pages, eda, lineage, coming_soon, dashboards, metabase_integration, blogs, changelog, testing, seo, jobs, ml, models, platform, leads, health, atlas, shift
import app.models.consulting_inquiry  # noqa: F401 — register ORM model for create_all
import app.models.password_reset  # noqa: F401 — register ORM model for create_all
import app.models.shift  # noqa: F401 — register Shift ORM for create_all
import app.models.job  # noqa: F401 — register Job ORM for create_all
from app.services.mlflow_config import ensure_tracking_experiment


@asynccontextmanager
async def lifespan(app: FastAPI):
    import asyncio

    startup_cap = float(os.getenv("MLFLOW_STARTUP_TIMEOUT_SECONDS", "8")) + 5.0
    try:
        health = await asyncio.wait_for(
            asyncio.to_thread(ensure_tracking_experiment),
            timeout=startup_cap,
        )
    except asyncio.TimeoutError:
        health = {
            "ok": False,
            "error": f"MLflow startup check exceeded {startup_cap}s",
            "tracking_uri": os.getenv("MLFLOW_TRACKING_URI", ""),
        }
    if health.get("ok"):
        logger.info(
            "MLflow ready: %s experiment=%s (%s)",
            health.get("tracking_uri"),
            health.get("experiment_name"),
            health.get("experiments_url"),
        )
    else:
        logger.warning(
            "MLflow not ready at %s: %s — runs will fail until the server is up (bash scripts/run_mlflow_ui.sh)",
            health.get("tracking_uri"),
            health.get("error"),
        )

    from app.database import Base, engine

    try:
        from app.utils.runtime_security import validate_production_config

        validate_production_config()
    except RuntimeError as exc:
        logger.error("Production security check failed: %s", exc)
        raise

    try:
        await asyncio.to_thread(Base.metadata.create_all, bind=engine)
    except Exception as exc:
        logger.warning("Database create_all on startup failed: %s", exc)

    try:
        from app.services.shift.schema import ensure_shift_schema

        added = await asyncio.to_thread(ensure_shift_schema, engine)
        if added:
            logger.info("Shift schema upgraded: %s", ", ".join(added))
    except Exception as exc:
        logger.warning("Shift schema upgrade on startup failed: %s", exc)

    try:
        from app.services.shift.scheduler import start_shift_scheduler

        start_shift_scheduler()
    except Exception as exc:
        logger.warning("Shift scheduler failed to start: %s", exc)

    yield

    try:
        from app.services.shift.scheduler import stop_shift_scheduler

        stop_shift_scheduler()
    except Exception:
        pass


app = FastAPI(
    title="DataKru",
    description="A modern data engineering platform for data ingestion, quality checks, standardization, mapping, transformation, and automated EDA with user authentication",
    version="1.1.0",
    lifespan=lifespan,
    docs_url="/api/reference",
    redoc_url=None,
    openapi_url="/api/openapi.json",
    swagger_ui_parameters={"persistAuthorization": True},
)

from app.utils.runtime_security import cors_allow_origins
from app.utils.security_headers import SecurityHeadersMiddleware
from app.utils.https_redirects import HttpsLocationMiddleware
from app.utils.rate_limit import enforce_rate_limit
from app.utils.head_method import HeadAsGetMiddleware
from uvicorn.middleware.proxy_headers import ProxyHeadersMiddleware

# Configure CORS (tight on production via CORS_ALLOW_ORIGINS or defaults)
app.add_middleware(
    CORSMiddleware,
    allow_origins=cors_allow_origins(),
    allow_credentials=True,
    allow_methods=["GET", "HEAD", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["*"],
)
app.add_middleware(SecurityHeadersMiddleware)
app.add_middleware(HeadAsGetMiddleware)
app.add_middleware(HttpsLocationMiddleware)
# Outermost: honour X-Forwarded-Proto/Host so slash redirects stay on HTTPS.
app.add_middleware(ProxyHeadersMiddleware, trusted_hosts="*")


@app.middleware("http")
async def rate_limit_middleware(request: Request, call_next):
    try:
        enforce_rate_limit(request)
    except HTTPException as exc:
        return JSONResponse(status_code=exc.status_code, content={"detail": exc.detail})
    return await call_next(request)

# Global exception handler
@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    logger.error(f"Global exception handler caught: {str(exc)}")
    logger.error(f"Traceback: {traceback.format_exc()}")
    return JSONResponse(
        status_code=500,
        content={
            "error": "Internal server error",
            "detail": str(exc),
            "type": "global_exception"
        }
    )



from starlette.exceptions import HTTPException as StarletteHTTPException


@app.exception_handler(StarletteHTTPException)
async def http_exception_handler(request: Request, exc: StarletteHTTPException):
    """Branded HTML 404 for browsers; JSON detail for API clients (audit M3)."""
    accept = (request.headers.get("accept") or "").lower()
    path = request.url.path
    if (
        exc.status_code == 404
        and "text/html" in accept
        and not path.startswith(("/api/", "/static/", "/auth/token"))
    ):
        return templates.TemplateResponse(
            "pages/not_found.html", {"request": request}, status_code=404
        )
    return JSONResponse(
        status_code=exc.status_code,
        content={"detail": exc.detail},
        headers=getattr(exc, "headers", None),
    )


# Custom JSON response class to handle NumPy types
class CustomJSONResponse(JSONResponse):
    def render(self, content):
        return json.dumps(
            content,
            ensure_ascii=False,
            allow_nan=True,
            indent=None,
            separators=(",", ":"),
            cls=NumpyEncoder,
        ).encode("utf-8")

# Override default JSONResponse
app.router.default_response_class = CustomJSONResponse

# Project root (directory containing `admin/`, `static/`) — avoids cwd issues in containers
_PROJECT_ROOT = Path(__file__).resolve().parent.parent
_STATIC_DIR = _PROJECT_ROOT / "static"
_ADMIN_DIR = _PROJECT_ROOT / "admin"

# Main site static assets (required for the UI)
app.mount("/static", StaticFiles(directory=str(_STATIC_DIR)), name="static")

# Decap: serve config.yml with no-cache so repo/branch changes apply without stale browser cache
_decap_config = _ADMIN_DIR / "config.yml"


@app.get("/admin/config.yml")
async def decap_config_yaml():
    if not _decap_config.is_file():
        raise HTTPException(status_code=404, detail="Decap config missing")
    return FileResponse(
        path=str(_decap_config),
        media_type="application/x-yaml",
        headers={
            "Cache-Control": "no-store, no-cache, must-revalidate",
            "Pragma": "no-cache",
        },
    )


# Decap CMS static UI (register after /admin/config.yml so that route wins)
if _ADMIN_DIR.is_dir() and (_ADMIN_DIR / "index.html").is_file():
    app.mount("/admin", StaticFiles(directory=str(_ADMIN_DIR), html=True), name="decap_admin")
else:
    logger.warning(
        "Decap CMS admin/ missing under %s — build with admin/ or copy admin/ into image.",
        _ADMIN_DIR,
    )

# Configure templates - use shared instance with GA4 support
from app.utils.templates import templates

# Google Analytics 4 Measurement ID (from environment variable)
from app.utils.analytics import get_ga4_context, GA_MEASUREMENT_ID

# Include routers - health first (probes), then auth, web pages, APIs
app.include_router(health.router, tags=["Health"])
app.include_router(auth.router, prefix="/auth", tags=["Authentication"])
app.include_router(auth.router, prefix="/api/auth", tags=["Authentication API"])
app.include_router(web_pages.router, prefix="/tools", tags=["Web Tools"])
app.include_router(coming_soon.router, tags=["Coming Soon Pages"])
app.include_router(leads.router, tags=["Leads"])
app.include_router(dashboards.router, prefix="/api/dashboards", tags=["Dashboards API"])
app.include_router(ingestion.router, prefix="/api/ingestion", tags=["Data Ingestion API"])
app.include_router(eda.router, prefix="/api/eda", tags=["Exploratory Data Analysis"])
app.include_router(lineage.router, prefix="/api/lineage", tags=["Data Lineage API"])
app.include_router(quality.router, prefix="/api/quality", tags=["Data Quality API"])
app.include_router(standardization.router, prefix="/api/standardization", tags=["Data Standardization API"])
app.include_router(mapping.router, prefix="/api/mapping", tags=["Data Mapping API"])
app.include_router(transformation.router, prefix="/api/transformation", tags=["Data Transformation API"])
app.include_router(pipeline.router, prefix="/api/pipeline", tags=["Data Pipeline API"])
app.include_router(jobs.router, prefix="/api/jobs", tags=["Jobs API"])
app.include_router(ml.router, prefix="/api/ml", tags=["ML API"])
app.include_router(models.router, prefix="/api/models", tags=["Models API"])
app.include_router(atlas.router, prefix="/api/atlas", tags=["Atlas"])
app.include_router(shift.router, prefix="/api/shift", tags=["Shift"])
app.include_router(platform.router, prefix="/api/platform", tags=["Platform"])
app.include_router(testing.router, prefix="/api/testing", tags=["Testing Platform API"])
app.include_router(metabase_integration.router, tags=["Metabase Integration"])
app.include_router(seo.router, tags=["SEO"])
app.include_router(blogs.router, tags=["Blog"])
app.include_router(changelog.router, tags=["Changelog"])

# Create necessary directories
os.makedirs("uploads", exist_ok=True)
os.makedirs("uploads/site_leads", exist_ok=True)
os.makedirs("static/reports", exist_ok=True)
os.makedirs("models", exist_ok=True)
os.makedirs("mlruns", exist_ok=True)
os.makedirs("mlartifacts", exist_ok=True)
os.makedirs("output", exist_ok=True)
os.makedirs("config", exist_ok=True)
# Lead lists live under uploads/ so they survive on app-uploads-pvc in prod.
BETA_SIGNUPS_FILE = "uploads/site_leads/beta_signups.json"
NEWSLETTER_SUBSCRIBERS_FILE = "uploads/site_leads/newsletter_subscribers.json"
ATLAS_WAITLIST_FILE = "uploads/site_leads/atlas_waitlist.json"

# Initialize default configurations
from app.utils.config_loader import ConfigLoader
config_loader = ConfigLoader()
config_loader.create_default_configs()

@app.get("/tools")
async def tools_page(request: Request):
    """Public Tools index — six tools (not a redirect to /platform)."""
    return templates.TemplateResponse(
        "pages/tools.html",
        {
            "request": request,
            "shift_public": os.getenv("SHIFT_PUBLIC_ACCESS", "").strip().lower() in ("1", "true", "yes", "on"),
        },
    )


@app.get("/platform")
async def platform_page(request: Request):
    """How it works - Platform overview (fixes 404 from footer Platform link)"""
    return templates.TemplateResponse("pages/how_it_works.html", {"request": request})


def _wants_json(request: Request) -> bool:
    accept = (request.headers.get("accept") or "").lower()
    xrw = (request.headers.get("x-requested-with") or "").lower()
    return "application/json" in accept or xrw == "xmlhttprequest"


def _read_json_list(path: str) -> list:
    if not os.path.exists(path):
        return []
    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, list) else []
    except (json.JSONDecodeError, OSError):
        return []


def _write_json_list(path: str, rows: list) -> None:
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(rows, f, indent=2)


def _store_email(path: str, email: str, extra: dict | None = None) -> None:
    """Append an email once. `extra` is stored with the row (newsletter source, etc.)."""
    from datetime import datetime

    rows = _read_json_list(path)
    if any(isinstance(row, dict) and row.get("email") == email for row in rows):
        return
    record = {"email": email, "created_at": datetime.utcnow().isoformat()}
    if extra:
        record.update(extra)
    rows.append(record)
    _write_json_list(path, rows)


def _capture_email_response(request: Request, email: str, path: str, extra: dict | None = None):
    import re

    email = email.strip().lower()
    if not re.match(r"^[^@]+@[^@]+\.[^@]+$", email):
        if _wants_json(request):
            raise HTTPException(status_code=400, detail="Invalid email address")
        return RedirectResponse(url="/blogs?signup=invalid", status_code=303)
    _store_email(path, email, extra)
    if _wants_json(request):
        return {"status": "success", "message": "Thanks! You're on the list."}
    return RedirectResponse(url="/blogs?signup=success", status_code=303)


@app.post("/api/beta-signup")
async def beta_signup(request: Request, email: str = Form(...), source: str = Form("")):
    """Beta list only. Blog newsletter posts are stored separately so they do not inflate this count."""
    if (source or "").strip() == "blog_newsletter":
        return _capture_email_response(
            request,
            email,
            NEWSLETTER_SUBSCRIBERS_FILE,
            {"source": "blog_newsletter"},
        )
    return _capture_email_response(request, email, BETA_SIGNUPS_FILE)


@app.post("/api/newsletter-subscribe")
async def newsletter_subscribe(
    request: Request,
    email: str = Form(...),
    source: str = Form("blog_newsletter"),
):
    """Blog subscribers. Never written to the beta sign-up file."""
    src = (source or "").strip() or "blog_newsletter"
    return _capture_email_response(
        request,
        email,
        NEWSLETTER_SUBSCRIBERS_FILE,
        {"source": src},
    )


@app.get("/atlas")
async def atlas_waitlist_page(request: Request):
    """Public Atlas early-access waitlist (marketing)."""
    return templates.TemplateResponse("pages/atlas.html", {"request": request})


@app.post("/api/atlas-waitlist")
async def atlas_waitlist(
    request: Request,
    name: str = Form(...),
    email: str = Form(...),
    question: str = Form(...),
    source: str = Form("atlas_waitlist"),
):
    """Atlas waitlist only — separate from beta and newsletter lists."""
    import re
    from datetime import datetime

    name = (name or "").strip()
    email = (email or "").strip().lower()
    question = (question or "").strip()
    src = (source or "").strip() or "atlas_waitlist"

    if not name or not question:
        if _wants_json(request):
            raise HTTPException(status_code=400, detail="Name and question are required")
        return RedirectResponse(url="/atlas?signup=invalid", status_code=303)
    if not re.match(r"^[^@]+@[^@]+\.[^@]+$", email):
        if _wants_json(request):
            raise HTTPException(status_code=400, detail="Invalid email address")
        return RedirectResponse(url="/atlas?signup=invalid", status_code=303)

    rows = _read_json_list(ATLAS_WAITLIST_FILE)
    if not any(isinstance(row, dict) and row.get("email") == email for row in rows):
        rows.append(
            {
                "name": name,
                "email": email,
                "question": question,
                "source": src,
                "created_at": datetime.utcnow().isoformat(),
            }
        )
        _write_json_list(ATLAS_WAITLIST_FILE, rows)

    if _wants_json(request):
        return {"status": "success", "message": "Thanks — you're on the Atlas waitlist."}
    return RedirectResponse(url="/atlas?signup=success", status_code=303)


@app.get("/favicon.ico", include_in_schema=False)
async def favicon_ico():
    """Browsers request the root favicon automatically (audit M12)."""
    return RedirectResponse(url="/static/favicon.ico", status_code=301)


@app.get("/apple-touch-icon.png", include_in_schema=False)
async def apple_touch_icon():
    return RedirectResponse(url="/static/apple-touch-icon.png", status_code=301)


@app.middleware("http")
async def static_cache_headers(request: Request, call_next):
    """Short public cache for unhashed /static assets (audit M11)."""
    response = await call_next(request)
    if (
        request.url.path.startswith("/static/")
        and request.method in ("GET", "HEAD")
        and response.status_code == 200
    ):
        response.headers.setdefault(
            "Cache-Control", "public, max-age=3600, stale-while-revalidate=86400"
        )
    return response


@app.get("/")
async def home(request: Request):
    """Public marketing home for signed-in and signed-out visitors."""
    from app.routers.auth import get_current_user_from_cookie
    from app.database import get_db

    current_user = None
    session_token = request.cookies.get("session_token")
    if session_token:
        try:
            db = next(get_db())
            current_user = await get_current_user_from_cookie(session_token=session_token, db=db)
        except Exception:
            current_user = None

    return templates.TemplateResponse(
        "marketing_home.html",
        {
            "request": request,
            "user": current_user,
            # Flip on when Shift is open to everyone; until then the page says "Launching soon".
            "shift_public": os.getenv("SHIFT_PUBLIC_ACCESS", "").strip().lower() in ("1", "true", "yes", "on"),
        },
    )

@app.get("/dashboard")
async def dashboard_redirect():
    """Redirect /dashboard to /auth/dashboard"""
    return RedirectResponse(url="/auth/dashboard", status_code=302)


def _og_image_response() -> FileResponse:
    path = _STATIC_DIR / "web-assets" / "og-image.png"
    if not path.is_file():
        raise HTTPException(status_code=404, detail="OG image missing")
    return FileResponse(
        path=str(path),
        media_type="image/png",
        headers={"Cache-Control": "public, max-age=86400"},
    )


@app.get("/web-assets/og-image.png")
async def web_assets_og_image():
    """Social preview image referenced by og:image / twitter:image."""
    return _og_image_response()


@app.get("/og-image.png")
async def root_og_image():
    """Alias so leftover /og-image.png references resolve."""
    return _og_image_response()


@app.get("/blog")
async def blog_alias():
    return RedirectResponse(url="/blogs", status_code=301)


@app.get("/signup")
async def signup_alias():
    return RedirectResponse(url="/auth/register", status_code=301)


@app.get("/login")
async def login_alias():
    return RedirectResponse(url="/auth/login", status_code=301)

if __name__ == "__main__":
    uvicorn.run(
        "app.main:app", 
        host="0.0.0.0", 
        port=8000, 
        reload=True,
        # Configure for large file uploads
        limit_concurrency=1000,
        limit_max_requests=10000,
        # Increase timeout for large files
        timeout_keep_alive=300,
        timeout_graceful_shutdown=300
    )