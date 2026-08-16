"""Liveness and readiness health endpoints."""

from __future__ import annotations

import time

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.database import get_db

router = APIRouter(tags=["Health"])


@router.get("/health")
async def health_check():
    """Kubernetes liveness + UptimeRobot. Keep payload minimal and stable."""
    return {"status": "healthy"}


@router.get("/health/db")
async def database_health_check(db: Session = Depends(get_db)):
    """
    Deep check for readiness / optional monitors.
    Returns 503 when the database is unreachable.
    """
    try:
        db.execute(text("SELECT 1"))
        return {
            "status": "healthy",
            "database": "connected",
            "timestamp": time.time(),
        }
    except Exception as exc:
        raise HTTPException(
            status_code=503,
            detail={
                "status": "unhealthy",
                "database": "disconnected",
                "error": str(exc),
                "timestamp": time.time(),
            },
        ) from exc
