"""
Google Analytics 4 (GA4) utility functions
"""
import os

# Try to load from dotenv first
try:
    from dotenv import load_dotenv
    # Try multiple paths for .env file
    import pathlib
    current_dir = pathlib.Path(__file__).parent.parent.parent
    # Try current directory, parent, and common locations
    load_dotenv(dotenv_path=current_dir / ".env")
    load_dotenv(dotenv_path=current_dir.parent / ".env")
    load_dotenv()  # Also try default locations
except ImportError:
    pass

# Google Analytics 4 Measurement ID (from environment variable)
# Check system environment first, then dotenv
GA_MEASUREMENT_ID = os.getenv("GA_MEASUREMENT_ID", "")

# Debug: Log if empty (can be removed later)
if not GA_MEASUREMENT_ID:
    import logging
    logger = logging.getLogger(__name__)
    logger.warning("GA4: GA_MEASUREMENT_ID is empty. Check environment variable or .env file.")

def get_ga4_context(additional_context: dict = None) -> dict:
    """
    Get context dictionary with GA4 measurement ID included.
    
    Args:
        additional_context: Additional context variables to include
        
    Returns:
        Dictionary with ga_measurement_id and any additional context
    """
    context = additional_context.copy() if additional_context else {}
    context["ga_measurement_id"] = GA_MEASUREMENT_ID
    return context
