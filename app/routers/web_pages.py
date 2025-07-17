from fastapi import APIRouter, Request, Depends
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates
from app.routers.auth import get_current_user_from_cookie
from app.models.user import User
from typing import Optional

router = APIRouter()
templates = Jinja2Templates(directory="templates")

@router.get("/ingestion", response_class=HTMLResponse)
async def ingestion_page(request: Request, current_user: Optional[User] = Depends(get_current_user_from_cookie)):
    """Data Ingestion web interface"""
    return templates.TemplateResponse(
        "tools/ingestion.html", 
        {"request": request, "user": current_user, "title": "Data Ingestion"}
    )

@router.get("/quality", response_class=HTMLResponse)
async def quality_page(request: Request, current_user: Optional[User] = Depends(get_current_user_from_cookie)):
    """Data Quality web interface"""
    return templates.TemplateResponse(
        "tools/quality.html", 
        {"request": request, "user": current_user, "title": "Data Quality"}
    )

@router.get("/standardization", response_class=HTMLResponse)
async def standardization_page(request: Request, current_user: Optional[User] = Depends(get_current_user_from_cookie)):
    """Data Standardization web interface"""
    return templates.TemplateResponse(
        "tools/standardization.html", 
        {"request": request, "user": current_user, "title": "Data Standardization"}
    )

@router.get("/mapping", response_class=HTMLResponse)
async def mapping_page(request: Request, current_user: Optional[User] = Depends(get_current_user_from_cookie)):
    """Data Mapping web interface"""
    return templates.TemplateResponse(
        "tools/mapping.html", 
        {"request": request, "user": current_user, "title": "Data Mapping"}
    )

@router.get("/transformation", response_class=HTMLResponse)
async def transformation_page(request: Request, current_user: Optional[User] = Depends(get_current_user_from_cookie)):
    """Data Transformation web interface"""
    return templates.TemplateResponse(
        "tools/transformation.html", 
        {"request": request, "user": current_user, "title": "Data Transformation"}
    )

@router.get("/eda", response_class=HTMLResponse)
async def eda_page(request: Request, current_user: Optional[User] = Depends(get_current_user_from_cookie)):
    """Exploratory Data Analysis web interface"""
    return templates.TemplateResponse(
        "tools/eda.html", 
        {"request": request, "user": current_user, "title": "Exploratory Data Analysis"}
    )

@router.get("/pipeline", response_class=HTMLResponse)
async def pipeline_page(request: Request, current_user: Optional[User] = Depends(get_current_user_from_cookie)):
    """Data Pipeline web interface"""
    return templates.TemplateResponse(
        "tools/pipeline.html", 
        {"request": request, "user": current_user, "title": "Data Pipeline"}
    ) 