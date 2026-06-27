from __future__ import annotations

from fastapi import APIRouter

from app.platform_info import platform_version_payload

router = APIRouter()


@router.get("/version")
async def get_platform_version():
    """Public read-only platform / dependency identity for ops verification."""
    return platform_version_payload()
