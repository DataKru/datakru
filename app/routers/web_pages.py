import logging
import os
from fastapi import APIRouter, Request, Depends, HTTPException
from fastapi.responses import HTMLResponse, RedirectResponse
from app.routers.auth import get_current_user_from_cookie, _sync_user_to_metabase
from app.models.user import User
from app.database import get_db
from sqlalchemy.orm import Session
from typing import Optional
from app.utils.templates import templates  # Use shared templates with GA4 support

logger = logging.getLogger(__name__)

router = APIRouter()

async def get_user_or_redirect(request: Request, db: Session = Depends(get_db)):
    """Get user from cookie or redirect to login"""
    session_token = request.cookies.get("session_token")
    if not session_token:
        return RedirectResponse(url="/auth/login", status_code=302)
    
    current_user = await get_current_user_from_cookie(session_token=session_token, db=db)
    if not current_user:
        return RedirectResponse(url="/auth/login", status_code=302)
    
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


@router.get("/mlflow")
async def mlflow_ui_redirect():
    """Same MLflow experiments view as the Tracking UI (local default)."""
    from app.services.mlflow_config import get_experiments_url

    return RedirectResponse(url=get_experiments_url(), status_code=302)


@router.get("/visualization")
async def visualization_redirect(request: Request, db: Session = Depends(get_db)):
    """Redirect to Metabase using the existing cookie-based session.
    
    If the browser already carries a metabase.SESSION cookie we just redirect.
    Otherwise we attempt a lightweight sync (needs the user's DataKru session)
    so they land in Metabase already authenticated.
    """
    user_or_redirect = await get_user_or_redirect(request, db)
    if isinstance(user_or_redirect, RedirectResponse):
        return user_or_redirect

    metabase_url = os.getenv("METABASE_URL", "https://metabase.datakru.com")

    existing_mb_session = request.cookies.get("metabase.SESSION")
    if existing_mb_session:
        return RedirectResponse(url=metabase_url, status_code=302)

    # No Metabase cookie — the user logged in before we added the sync,
    # or the cookie expired. Try to get a fresh session via admin API.
    from app.services.metabase_auth_service import metabase_auth
    user = user_or_redirect
    session_token = metabase_auth.get_user_session(user.email, "")
    if not session_token:
        # Cannot auto-login (password not available outside login flow).
        # Redirect anyway; Metabase will show its own login page.
        logger.info("No Metabase session for %s; redirecting without cookie.", user.username)
        return RedirectResponse(url=metabase_url, status_code=302)

    response = RedirectResponse(url=metabase_url, status_code=302)
    response.set_cookie(
        key="metabase.SESSION",
        value=session_token,
        httponly=True,
        secure=True,
        samesite="lax",
        max_age=86400 * 14,
        domain=".datakru.com",
    )
    return response