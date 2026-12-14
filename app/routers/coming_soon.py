from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse, RedirectResponse

from app.utils.site_flags import shift_public
from app.utils.templates import templates  # Use shared templates with GA4 support

router = APIRouter()


def _html_404(
    request: Request,
    *,
    heading: str = "Page not found",
    message: str = "This page does not exist, or it is not ready yet.",
) -> HTMLResponse:
    return templates.TemplateResponse(
        "pages/not_found.html",
        {"request": request, "heading": heading, "message": message},
        status_code=404,
    )


@router.get("/about")
async def about_page(request: Request):
    """About Us - Real page"""
    return templates.TemplateResponse("pages/about.html", {"request": request})


@router.get("/careers")
async def careers_page(request: Request):
    """Careers is not published yet — honest 404 instead of a fake page."""
    return _html_404(
        request,
        heading="Careers is not open yet",
        message="We are not hiring through this page right now. Reach us at hello@datakru.com if you want to get in touch.",
    )


@router.get("/partners")
async def partners_page(request: Request):
    return _html_404(request, heading="Partners page not ready")


@router.get("/pricing")
async def pricing_page(request: Request):
    """Pricing - Real page"""
    return templates.TemplateResponse("pages/pricing.html", {"request": request})


@router.get("/contact")
async def contact_page():
    """Contact lives on Support."""
    return RedirectResponse(url="/support", status_code=301)


@router.get("/docs")
async def docs_page(request: Request):
    """Documentation hub"""
    return templates.TemplateResponse("pages/docs.html", {"request": request})


@router.get("/shift")
async def shift_landing_page(request: Request):
    """Public Shift landing page. Served only once Shift is launched (SHIFT_PUBLIC_ACCESS)."""
    if not shift_public():
        return _html_404(request)
    return templates.TemplateResponse(
        "pages/shift_landing.html",
        {"request": request, "shift_public": True},
    )


@router.get("/docs/shift")
async def shift_guide_page(request: Request):
    """Public guide for Shift: getting started, delivery requirements, watches, limits."""
    return templates.TemplateResponse(
        "pages/shift_guide.html",
        {
            "request": request,
            "shift_public": shift_public(),
        },
    )


@router.get("/guides")
async def guides_page(request: Request):
    return _html_404(request, heading="Guides page not ready")


@router.get("/tutorials")
async def tutorials_page(request: Request):
    return _html_404(request, heading="Tutorials page not ready")


@router.get("/api")
async def api_page():
    """Point the stub at the live OpenAPI UI."""
    return RedirectResponse(url="/api/reference", status_code=301)


@router.get("/support")
async def support_page(request: Request):
    """Support - Real page with contact info"""
    return templates.TemplateResponse("pages/support.html", {"request": request})


@router.get("/privacy")
async def privacy_page(request: Request):
    """Privacy Policy"""
    return templates.TemplateResponse("pages/privacy.html", {"request": request})


@router.get("/terms")
async def terms_page(request: Request):
    """Terms of Service"""
    return templates.TemplateResponse("pages/terms.html", {"request": request})


@router.get("/cookies")
async def cookies_page(request: Request):
    """Cookie Policy"""
    return templates.TemplateResponse("pages/cookies.html", {"request": request})


@router.get("/security")
async def security_page(request: Request):
    """Security - Real page"""
    return templates.TemplateResponse("pages/security.html", {"request": request})


@router.get("/compliance")
async def compliance_page(request: Request):
    return _html_404(request, heading="Compliance page not ready")


@router.get("/code-review")
async def code_review_page(request: Request):
    return _html_404(request, heading="Code review page not ready")
