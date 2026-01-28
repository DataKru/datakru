from fastapi import APIRouter, Request, Depends, HTTPException
from fastapi.responses import HTMLResponse, RedirectResponse
from app.routers.auth import get_current_user_from_cookie
from app.models.user import User
from app.database import get_db
from sqlalchemy.orm import Session
from typing import Optional
from app.utils.templates import templates  # Use shared templates with GA4 support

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
        
    return templates.TemplateResponse(
        "tools/lineage.html", 
        {"request": request, "user": user_or_redirect, "title": "Data Lineage"}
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
        
    return templates.TemplateResponse(
        "tools/lineage-dashboard.html", 
        {"request": request, "user": user_or_redirect, "title": "OpenLineage Dashboard"}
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

@router.get("/visualization")
async def visualization_redirect(request: Request, db: Session = Depends(get_db)):
    """Redirect to Metabase visualization dashboard"""
    user_or_redirect = await get_user_or_redirect(request, db)
    if isinstance(user_or_redirect, RedirectResponse):
        return user_or_redirect
    
    # Get Metabase URL from environment or use default
    import os
    metabase_url = os.getenv("METABASE_URL", "http://206.189.130.253:3001")
    
    # Redirect to Metabase (opens in new tab via target="_blank" in template)
    return RedirectResponse(url=metabase_url, status_code=302) 