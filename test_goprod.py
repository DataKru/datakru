from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.util import get_remote_address

# 2. Add Health Check Endpoint
@router.get("/health")
async def health_check():
    return {"status": "healthy", "timestamp": datetime.now()}

# 3. Add Input Validation
from pydantic import BaseModel, validator

# 4. Add Structured Logging
import logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)