"""Liveness and readiness health endpoints."""

from __future__ import annotations

import time

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import HTMLResponse, JSONResponse
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.database import get_db
from app.utils.accept import client_wants_html
from app.utils.health_page import database_html, liveness_html

router = APIRouter(tags=["Health"])


@router.get("/health")
async def health_check(request: Request):
    """Kubernetes liveness + UptimeRobot. JSON for monitors; HTML for browsers."""
    payload = {"status": "healthy"}
    if client_wants_html(request.headers.get("accept")):
        return HTMLResponse(liveness_html())
    return JSONResponse(payload)


@router.get("/health/db")
async def database_health_check(request: Request, db: Session = Depends(get_db)):
    """
    Deep check for readiness / optional monitors.
    Returns 503 when the database is unreachable.
    """
    try:
        db.execute(text("SELECT 1"))
        payload = {
            "status": "healthy",
            "database": "connected",
            "timestamp": time.time(),
        }
        if client_wants_html(request.headers.get("accept")):
            return HTMLResponse(database_html(connected=True, detail="connected"))
        return JSONResponse(payload)
    except Exception as exc:
        if client_wants_html(request.headers.get("accept")):
            return HTMLResponse(
                database_html(connected=False, detail=str(exc)),
                status_code=503,
            )
        raise HTTPException(
            status_code=503,
            detail={
                "status": "unhealthy",
                "database": "disconnected",
                "error": str(exc),
                "timestamp": time.time(),
            },
        ) from exc
