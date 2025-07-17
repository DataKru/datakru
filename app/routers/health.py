from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from sqlalchemy import text
from app.database import get_db
import time

router = APIRouter()

@router.get("/health")
async def health_check():
    """
    Simple health check endpoint for Kubernetes liveness probe
    """
    return {
        "status": "healthy",
        "timestamp": time.time(),
        "service": "DataKru Data Engineering Application"
    }

@router.get("/health/db")
async def database_health_check(db: Session = Depends(get_db)):
    """
    Database health check endpoint for Kubernetes readiness probe
    """
    try:
        # Test database connection
        db.execute(text("SELECT 1"))
        return {
            "status": "healthy",
            "database": "connected",
            "timestamp": time.time()
        }
    except Exception as e:
        raise HTTPException(
            status_code=503,
            detail={
                "status": "unhealthy",
                "database": "disconnected",
                "error": str(e),
                "timestamp": time.time()
            }
        ) 