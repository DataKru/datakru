from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates

router = APIRouter()
templates = Jinja2Templates(directory="templates")

# List of pages that should show "Coming Soon"
COMING_SOON_PAGES = [
    "about",
    "blog", 
    "careers",
    "partners",
    "pricing",
    "contact",
    "docs",
    "guides",
    "tutorials",
    "api",
    "support",
    "privacy",
    "terms",
    "cookies",
    "security",
    "compliance"
]

@router.get("/about")
async def about_page(request: Request):
    """About Us - Coming Soon"""
    return templates.TemplateResponse("coming_soon.html", {
        "request": request,
        "page_name": "About Us"
    })

@router.get("/blog")
async def blog_page(request: Request):
    """Blog - Coming Soon"""
    return templates.TemplateResponse("coming_soon.html", {
        "request": request,
        "page_name": "Blog"
    })

@router.get("/careers")
async def careers_page(request: Request):
    """Careers - Coming Soon"""
    return templates.TemplateResponse("coming_soon.html", {
        "request": request,
        "page_name": "Careers"
    })

@router.get("/partners")
async def partners_page(request: Request):
    """Partners - Coming Soon"""
    return templates.TemplateResponse("coming_soon.html", {
        "request": request,
        "page_name": "Partners"
    })

@router.get("/pricing")
async def pricing_page(request: Request):
    """Pricing - Coming Soon"""
    return templates.TemplateResponse("coming_soon.html", {
        "request": request,
        "page_name": "Pricing"
    })

@router.get("/contact")
async def contact_page(request: Request):
    """Contact - Coming Soon"""
    return templates.TemplateResponse("coming_soon.html", {
        "request": request,
        "page_name": "Contact"
    })

@router.get("/docs")
async def docs_page(request: Request):
    """Documentation - Coming Soon"""
    return templates.TemplateResponse("coming_soon.html", {
        "request": request,
        "page_name": "Documentation"
    })

@router.get("/guides")
async def guides_page(request: Request):
    """Guides - Coming Soon"""
    return templates.TemplateResponse("coming_soon.html", {
        "request": request,
        "page_name": "Guides"
    })

@router.get("/tutorials")
async def tutorials_page(request: Request):
    """Tutorials - Coming Soon"""
    return templates.TemplateResponse("coming_soon.html", {
        "request": request,
        "page_name": "Tutorials"
    })

@router.get("/api")
async def api_page(request: Request):
    """API Reference - Coming Soon"""
    return templates.TemplateResponse("coming_soon.html", {
        "request": request,
        "page_name": "API Reference"
    })

@router.get("/support")
async def support_page(request: Request):
    """Support - Coming Soon"""
    return templates.TemplateResponse("coming_soon.html", {
        "request": request,
        "page_name": "Support"
    })

@router.get("/privacy")
async def privacy_page(request: Request):
    """Privacy Policy - Coming Soon"""
    return templates.TemplateResponse("coming_soon.html", {
        "request": request,
        "page_name": "Privacy Policy"
    })

@router.get("/terms")
async def terms_page(request: Request):
    """Terms of Service - Coming Soon"""
    return templates.TemplateResponse("coming_soon.html", {
        "request": request,
        "page_name": "Terms of Service"
    })

@router.get("/cookies")
async def cookies_page(request: Request):
    """Cookie Policy - Coming Soon"""
    return templates.TemplateResponse("coming_soon.html", {
        "request": request,
        "page_name": "Cookie Policy"
    })

@router.get("/security")
async def security_page(request: Request):
    """Security - Coming Soon"""
    return templates.TemplateResponse("coming_soon.html", {
        "request": request,
        "page_name": "Security"
    })

@router.get("/compliance")
async def compliance_page(request: Request):
    """Compliance - Coming Soon"""
    return templates.TemplateResponse("coming_soon.html", {
        "request": request,
        "page_name": "Compliance"
    })

@router.get("/code-review")
async def code_review_page(request: Request):
    """Code Review - Coming Soon"""
    return templates.TemplateResponse("coming_soon.html", {
        "request": request,
        "page_name": "Code Review"
    })
