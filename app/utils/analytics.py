"""
Google Analytics 4 (GA4) utility functions
"""
import os

# Google Analytics 4 Measurement ID (from environment variable)
GA_MEASUREMENT_ID = os.getenv("GA_MEASUREMENT_ID", "")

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
