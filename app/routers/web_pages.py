import hashlib
import logging
import os
from pathlib import Path

from fastapi import APIRouter, Request, Depends, HTTPException
from fastapi.responses import HTMLResponse, RedirectResponse
from app.routers.auth import get_current_user_from_cookie, _metabase_name_parts
from app.models.user import User
from app.database import get_db
from sqlalchemy.orm import Session
from typing import Optional
from app.utils.observability_urls import metabase_public_url
from app.utils.runtime_security import attach_metabase_session_cookie
from app.utils.templates import templates  # Use shared templates with GA4 support

logger = logging.getLogger(__name__)

router = APIRouter()

_REPO_ROOT = Path(__file__).resolve().parents[2]


def _static_fingerprint(rel_path: str) -> str:
    """Content fingerprint so updated templates pull matching static assets."""
    path = _REPO_ROOT / "static" / rel_path
    try:
        digest = hashlib.sha1(path.read_bytes()).hexdigest()[:12]
        return digest
    except OSError:
        return "1"

def _login_redirect(request: Request) -> str:
    """Send the user to login and bring them back to this tool afterwards (audit M2)."""
    from urllib.parse import quote

    target = request.url.path + (f"?{request.url.query}" if request.url.query else "")
    return f"/auth/login?next={quote(target, safe='')}"


async def get_user_or_redirect(request: Request, db: Session = Depends(get_db)):
    """Get user from cookie or redirect to login"""
    session_token = request.cookies.get("session_token")
    if not session_token:
        return RedirectResponse(url=_login_redirect(request), status_code=302)
    
    current_user = await get_current_user_from_cookie(session_token=session_token, db=db)
    if not current_user:
        return RedirectResponse(url=_login_redirect(request), status_code=302)
    
    return current_user

@router.get("/ingestion", response_class=HTMLResponse)
@router.head("/ingestion")
async def ingestion_page(request: Request, db: Session = Depends(get_db)):
    """Data Ingestion web interface"""
    user_or_redirect = await get_user_or_redirect(request, db)
    if isinstance(user_or_redirect, RedirectResponse):
        return user_or_redirect
    
    # For HEAD requests, return empty response
    if request.method == "HEAD":
        return HTMLResponse(status_code=200)
        
    return templates.TemplateResponse(
        "tools/ingestion.html", 
        {"request": request, "user": user_or_redirect, "title": "Data Ingestion"}
    )

@router.get("/quality", response_class=HTMLResponse)
@router.head("/quality")
async def quality_page(request: Request, db: Session = Depends(get_db)):
    """Data Quality web interface"""
    user_or_redirect = await get_user_or_redirect(request, db)
    if isinstance(user_or_redirect, RedirectResponse):
        return user_or_redirect
    
    # For HEAD requests, return empty response
    if request.method == "HEAD":
        return HTMLResponse(status_code=200)
        
    return templates.TemplateResponse(
        "tools/quality.html", 
        {"request": request, "user": user_or_redirect, "title": "Data Quality"}
    )

@router.get("/standardization", response_class=HTMLResponse)
@router.head("/standardization")
async def standardization_page(request: Request, db: Session = Depends(get_db)):
    """Data Standardization web interface"""
    user_or_redirect = await get_user_or_redirect(request, db)
    if isinstance(user_or_redirect, RedirectResponse):
        return user_or_redirect
    
    # For HEAD requests, return empty response
    if request.method == "HEAD":
        return HTMLResponse(status_code=200)
        
    return templates.TemplateResponse(
        "tools/standardization.html", 
        {"request": request, "user": user_or_redirect, "title": "Data Standardization"}
    )

@router.get("/mapping", response_class=HTMLResponse)
@router.head("/mapping")
async def mapping_page(request: Request, db: Session = Depends(get_db)):
    """Data Mapping web interface"""
    user_or_redirect = await get_user_or_redirect(request, db)
    if isinstance(user_or_redirect, RedirectResponse):
        return user_or_redirect
    
    # For HEAD requests, return empty response
    if request.method == "HEAD":
        return HTMLResponse(status_code=200)
        
    return templates.TemplateResponse(
        "tools/mapping.html", 
        {"request": request, "user": user_or_redirect, "title": "Data Mapping"}
    )

@router.get("/transformation", response_class=HTMLResponse)
@router.head("/transformation")
async def transformation_page(request: Request, db: Session = Depends(get_db)):
    """Data Transformation web interface"""
    user_or_redirect = await get_user_or_redirect(request, db)
    if isinstance(user_or_redirect, RedirectResponse):
        return user_or_redirect
    
    # For HEAD requests, return empty response
    if request.method == "HEAD":
        return HTMLResponse(status_code=200)
        
    return templates.TemplateResponse(
        "tools/transformation.html", 
        {"request": request, "user": user_or_redirect, "title": "Data Transformation"}
    )

@router.get("/eda", response_class=HTMLResponse)
@router.head("/eda")
async def eda_page(request: Request, db: Session = Depends(get_db)):
    """Exploratory Data Analysis web interface"""
    user_or_redirect = await get_user_or_redirect(request, db)
    if isinstance(user_or_redirect, RedirectResponse):
        return user_or_redirect
    
    # For HEAD requests, return empty response
    if request.method == "HEAD":
        return HTMLResponse(status_code=200)
        
    return templates.TemplateResponse(
        "tools/eda.html", 
        {"request": request, "user": user_or_redirect, "title": "Exploratory Data Analysis"}
    )

@router.get("/pipeline", response_class=HTMLResponse)
@router.head("/pipeline")
async def pipeline_page(request: Request, db: Session = Depends(get_db)):
    """Data Pipeline web interface"""
    user_or_redirect = await get_user_or_redirect(request, db)
    if isinstance(user_or_redirect, RedirectResponse):
        return user_or_redirect
    
    # For HEAD requests, return empty response
    if request.method == "HEAD":
        return HTMLResponse(status_code=200)
        
    return templates.TemplateResponse(
        "tools/pipeline.html", 
        {"request": request, "user": user_or_redirect, "title": "Data Pipeline"}
    )

@router.get("/lineage", response_class=HTMLResponse)
@router.head("/lineage")
async def lineage_page(request: Request, db: Session = Depends(get_db)):
    """Data Lineage web interface"""
    user_or_redirect = await get_user_or_redirect(request, db)
    if isinstance(user_or_redirect, RedirectResponse):
        return user_or_redirect
    
    # For HEAD requests, return empty response
    if request.method == "HEAD":
        return HTMLResponse(status_code=200)
    marquez_ui_url = os.getenv("MARQUEZ_UI_URL", "https://marquez.datakru.com")

    return templates.TemplateResponse(
        "tools/lineage.html", 
        {
            "request": request,
            "user": user_or_redirect,
            "title": "Data Lineage",
            "marquez_ui_url": marquez_ui_url,
        }
    )

@router.get("/lineage-dashboard", response_class=HTMLResponse)
@router.head("/lineage-dashboard")
async def lineage_dashboard_page(request: Request, db: Session = Depends(get_db)):
    """OpenLineage Dashboard web interface"""
    user_or_redirect = await get_user_or_redirect(request, db)
    if isinstance(user_or_redirect, RedirectResponse):
        return user_or_redirect
    
    # For HEAD requests, return empty response
    if request.method == "HEAD":
        return HTMLResponse(status_code=200)
    marquez_ui_url = os.getenv("MARQUEZ_UI_URL", "https://marquez.datakru.com")

    return templates.TemplateResponse(
        "tools/lineage-dashboard.html", 
        {
            "request": request,
            "user": user_or_redirect,
            "title": "OpenLineage Dashboard",
            "marquez_ui_url": marquez_ui_url,
        }
    )

@router.get("/testing", response_class=HTMLResponse)
@router.head("/testing")
async def testing_page(request: Request, db: Session = Depends(get_db)):
    """Testing Platform web interface"""
    user_or_redirect = await get_user_or_redirect(request, db)
    if isinstance(user_or_redirect, RedirectResponse):
        return user_or_redirect
    
    # For HEAD requests, return empty response
    if request.method == "HEAD":
        return HTMLResponse(status_code=200)
        
    return templates.TemplateResponse(
        "tools/testing.html", 
        {"request": request, "user": user_or_redirect, "title": "Testing Platform"}
    )

@router.get("/jobs", response_class=HTMLResponse)
@router.head("/jobs")
async def jobs_page(request: Request, db: Session = Depends(get_db)):
    """Unified job runs UI (pipeline / quality via /api/jobs)."""
    user_or_redirect = await get_user_or_redirect(request, db)
    if isinstance(user_or_redirect, RedirectResponse):
        return user_or_redirect

    if request.method == "HEAD":
        return HTMLResponse(status_code=200)

    return templates.TemplateResponse(
        "tools/jobs.html",
        {"request": request, "user": user_or_redirect, "title": "Job runs"},
    )


@router.get("/ml", response_class=HTMLResponse)
@router.head("/ml")
async def ml_page(request: Request, db: Session = Depends(get_db)):
    """ML Studio — train, predict, links to MLflow Tracking UI."""
    user_or_redirect = await get_user_or_redirect(request, db)
    if isinstance(user_or_redirect, RedirectResponse):
        return user_or_redirect

    if request.method == "HEAD":
        return HTMLResponse(status_code=200)

    return templates.TemplateResponse(
        "tools/ml.html",
        {"request": request, "user": user_or_redirect, "title": "ML Studio"},
    )


@router.get("/models", response_class=HTMLResponse)
@router.head("/models")
async def models_page(request: Request, db: Session = Depends(get_db)):
    """Models (dbt) — company-grade SQL models on DuckDB."""
    user_or_redirect = await get_user_or_redirect(request, db)
    if isinstance(user_or_redirect, RedirectResponse):
        return user_or_redirect

    if request.method == "HEAD":
        return HTMLResponse(status_code=200)

    return templates.TemplateResponse(
        "tools/models.html",
        {"request": request, "user": user_or_redirect, "title": "Models"},
    )


@router.get("/atlas", response_class=HTMLResponse)
@router.head("/atlas")
async def atlas_page(request: Request, db: Session = Depends(get_db)):
    """Atlas — context graph ask UI (early access)."""
    user_or_redirect = await get_user_or_redirect(request, db)
    if isinstance(user_or_redirect, RedirectResponse):
        return user_or_redirect

    if request.method == "HEAD":
        return HTMLResponse(status_code=200)

    return templates.TemplateResponse(
        "tools/atlas.html",
        {"request": request, "user": user_or_redirect, "title": "Atlas"},
    )


@router.get("/shift", response_class=HTMLResponse)
@router.head("/shift")
async def shift_page(request: Request, db: Session = Depends(get_db)):
    """Shift — guided stockout workflows over DataKru tools."""
    user_or_redirect = await get_user_or_redirect(request, db)
    if isinstance(user_or_redirect, RedirectResponse):
        return user_or_redirect

    if request.method == "HEAD":
        return HTMLResponse(status_code=200)

    return templates.TemplateResponse(
        "tools/shift.html",
        {
            "request": request,
            "user": user_or_redirect,
            "title": "Shift",
            "shift_ui_v": _static_fingerprint("js/shift_ui.js"),
        },
    )


@router.get("/mlflow")
async def mlflow_ui_redirect():
    """Same MLflow experiments view as the Tracking UI (local default)."""
    from app.services.mlflow_config import get_experiments_url

    return RedirectResponse(url=get_experiments_url(), status_code=302)


@router.get("/visualization")
async def visualization_redirect(request: Request, db: Session = Depends(get_db)):
    """Open Metabase already signed in as the DataKru user."""
    user_or_redirect = await get_user_or_redirect(request, db)
    if isinstance(user_or_redirect, RedirectResponse):
        return user_or_redirect

    from app.services.metabase_auth_service import metabase_auth

    user = user_or_redirect
    first_name, last_name = _metabase_name_parts(user)
    result = metabase_auth.ensure_user_session(
        datakru_user_id=user.id,
        email=user.email,
        first_name=first_name,
        last_name=last_name,
    )
    metabase_url = metabase_public_url()
    response = RedirectResponse(url=metabase_url, status_code=302)
    if result.get("session_token"):
        attach_metabase_session_cookie(response, result["session_token"])
    else:
        logger.info("No Metabase session for %s; redirecting without cookie.", user.username)
    return response