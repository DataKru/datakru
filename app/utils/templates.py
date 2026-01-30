"""
Shared templates instance with GA4 support
All routers should import templates from here instead of creating their own
"""
from fastapi.templating import Jinja2Templates
from typing import Dict, Any, Optional

# Create shared templates instance
templates = Jinja2Templates(directory="templates")

# Monkey patch to automatically include GA4 ID
original_template_response = templates.TemplateResponse

def template_response_with_ga4(template_name: str, context: Optional[Dict[str, Any]] = None, **kwargs):
    """Wrapper to add GA4 ID to all template contexts"""
    if context is None:
        context = {}
    if "ga_measurement_id" not in context:
        # Import here to ensure analytics module has loaded environment variables
        from app.utils.analytics import GA_MEASUREMENT_ID
        # Always set it, even if empty (let template handle the condition)
        context["ga_measurement_id"] = GA_MEASUREMENT_ID
        # Debug: log if empty (remove after fixing)
        if not GA_MEASUREMENT_ID:
            import logging
            logging.warning(f"GA4: GA_MEASUREMENT_ID is empty when rendering {template_name}")
    return original_template_response(template_name, context, **kwargs)

templates.TemplateResponse = template_response_with_ga4
