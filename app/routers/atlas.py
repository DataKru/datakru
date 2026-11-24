"""DataKru Atlas API — refresh graph store and ask (text-to-Cypher / motifs)."""

from __future__ import annotations

from typing import Any, Dict, Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.atlas.motifs import materialize_leads, run_motif
from app.atlas.pack import load_pack, schema_prompt_fragment, starter_chips
from app.atlas.paths import duckdb_path
from app.atlas.store import list_tables
from app.atlas.text2cypher import ask as atlas_ask
from app.database import get_db
from app.models.user import User
from app.routers.auth import get_current_user_from_cookie
from app.services.job_queue import schedule_job
from app.services.job_runner import run_job_by_id, validate_job_parameters
from app.services.job_service import JobService

router = APIRouter(tags=["Atlas"])


class AtlasRefreshRequest(BaseModel):
    pack_id: str = "auto_v0"
    use_synthetic: bool = True
    source_dir: Optional[str] = None
    run_async: bool = False


class AtlasAskRequest(BaseModel):
    question: str = Field(..., min_length=1)
    pack_id: str = "auto_v0"
    motif_id: Optional[str] = None


@router.get("/pack")
async def get_pack(
    pack_id: str = "auto_v0",
    current_user: User = Depends(get_current_user_from_cookie),
):
    if not current_user:
        raise HTTPException(status_code=401, detail="Authentication required")
    try:
        pack = load_pack(pack_id)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return {
        "pack_id": pack_id,
        "domain": pack.get("domain"),
        "entities": list((pack.get("entities") or {}).keys()),
        "edges": list((pack.get("edges") or {}).keys()),
        "starters": starter_chips(pack_id),
        "schema_prompt": schema_prompt_fragment(pack_id),
    }


@router.get("/status")
async def atlas_status(
    pack_id: str = "auto_v0",
    current_user: User = Depends(get_current_user_from_cookie),
):
    if not current_user:
        raise HTTPException(status_code=401, detail="Authentication required")
    path = duckdb_path(current_user.id, pack_id)
    if not path.is_file():
        return {
            "ready": False,
            "pack_id": pack_id,
            "duckdb_path": str(path),
            "tables": [],
            "starters": starter_chips(pack_id),
        }
    return {
        "ready": True,
        "pack_id": pack_id,
        "duckdb_path": str(path),
        "tables": list_tables(current_user.id, pack_id),
        "starters": starter_chips(pack_id),
    }


@router.post("/refresh")
async def refresh_atlas(
    body: AtlasRefreshRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user_from_cookie),
):
    if not current_user:
        raise HTTPException(status_code=401, detail="Authentication required")

    parameters: Dict[str, Any] = {
        "pack_id": body.pack_id,
        "use_synthetic": body.use_synthetic,
    }
    if body.source_dir:
        parameters["source_dir"] = body.source_dir

    try:
        validate_job_parameters("atlas_refresh", parameters)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    from app.utils.fair_use import FairUseViolation, check_job_create_allowed

    try:
        check_job_create_allowed(db, current_user.id)
    except FairUseViolation as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc

    service = JobService(db)
    job = service.create_job(
        user_id=current_user.id,
        job_type="atlas_refresh",
        parameters=parameters,
        triggered_by="api",
    )
    if body.run_async:
        schedule_job(job.job_id)
        return {"job_id": job.job_id, "status": job.status, "run_async": True}

    run_job_by_id(job.job_id)
    db.expire_all()
    refreshed = service.get_job_for_user(job.job_id, current_user.id)
    return {
        "job_id": job.job_id,
        "status": refreshed.status if refreshed else "unknown",
        "result_summary": refreshed.result_summary if refreshed else None,
        "error_message": refreshed.error_message if refreshed else None,
        "run_async": False,
    }


@router.post("/ask")
async def ask_atlas(
    body: AtlasAskRequest,
    current_user: User = Depends(get_current_user_from_cookie),
):
    if not current_user:
        raise HTTPException(status_code=401, detail="Authentication required")
    path = duckdb_path(current_user.id, body.pack_id)
    if not path.is_file():
        raise HTTPException(
            status_code=400,
            detail="Atlas store not ready. POST /api/atlas/refresh with use_synthetic=true first.",
        )
    try:
        return atlas_ask(
            current_user.id,
            body.question,
            pack_id=body.pack_id,
            motif_id=body.motif_id,
        )
    except FileNotFoundError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/motifs/{motif_id}")
async def get_motif(
    motif_id: str,
    pack_id: str = "auto_v0",
    current_user: User = Depends(get_current_user_from_cookie),
):
    if not current_user:
        raise HTTPException(status_code=401, detail="Authentication required")
    try:
        return run_motif(current_user.id, motif_id, pack_id=pack_id)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/leads/materialize")
async def rematerialize_leads(
    pack_id: str = "auto_v0",
    current_user: User = Depends(get_current_user_from_cookie),
):
    if not current_user:
        raise HTTPException(status_code=401, detail="Authentication required")
    try:
        return materialize_leads(current_user.id, pack_id=pack_id)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
