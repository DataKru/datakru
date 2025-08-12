from fastapi import APIRouter, Request, Depends, HTTPException
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from app.routers.auth import get_current_user_from_cookie
from app.models.user import User
from typing import Optional

router = APIRouter()
templates = Jinja2Templates(directory="templates")

def require_auth(current_user: Optional[User] = Depends(get_current_user_from_cookie)):
    """Require authentication for protected routes"""
    if not current_user:
        raise HTTPException(status_code=302, detail="Authentication required", headers={"Location": "/auth/login"})
    return current_user

@router.get("/ingestion", response_class=HTMLResponse)
async def ingestion_page(request: Request, current_user: User = Depends(require_auth)):
    """Data Ingestion web interface"""
    return templates.TemplateResponse(
        "tools/ingestion.html", 
        {"request": request, "user": current_user, "title": "Data Ingestion"}
    )

@router.get("/quality", response_class=HTMLResponse)
async def quality_page(request: Request, current_user: User = Depends(require_auth)):
    """Data Quality web interface"""
    return templates.TemplateResponse(
        "tools/quality.html", 
        {"request": request, "user": current_user, "title": "Data Quality"}
    )

@router.get("/standardization", response_class=HTMLResponse)
async def standardization_page(request: Request, current_user: User = Depends(require_auth)):
    """Data Standardization web interface"""
    return templates.TemplateResponse(
        "tools/standardization.html", 
        {"request": request, "user": current_user, "title": "Data Standardization"}
    )

@router.get("/mapping", response_class=HTMLResponse)
async def mapping_page(request: Request, current_user: User = Depends(require_auth)):
    """Data Mapping web interface"""
    return templates.TemplateResponse(
        "tools/mapping.html", 
        {"request": request, "user": current_user, "title": "Data Mapping"}
    )

@router.get("/transformation", response_class=HTMLResponse)
async def transformation_page(request: Request, current_user: User = Depends(require_auth)):
    """Data Transformation web interface"""
    return templates.TemplateResponse(
        "tools/transformation.html", 
        {"request": request, "user": current_user, "title": "Data Transformation"}
    )

@router.get("/eda", response_class=HTMLResponse)
async def eda_page(request: Request, current_user: User = Depends(require_auth)):
    """Exploratory Data Analysis web interface"""
    return templates.TemplateResponse(
        "tools/eda.html", 
        {"request": request, "user": current_user, "title": "Exploratory Data Analysis"}
    )

@router.get("/pipeline", response_class=HTMLResponse)
async def pipeline_page(request: Request, current_user: User = Depends(require_auth)):
    """Data Pipeline web interface"""
    return templates.TemplateResponse(
        "tools/pipeline.html", 
        {"request": request, "user": current_user, "title": "Data Pipeline"}
    )

@router.get("/lineage", response_class=HTMLResponse)
async def lineage_page(request: Request, current_user: User = Depends(require_auth)):
    """Data Lineage web interface"""
    return templates.TemplateResponse(
        "tools/lineage.html", 
        {"request": request, "user": current_user, "title": "Data Lineage"}
    ) 