"""Models (dbt) API — project storage and job kickoff."""

from __future__ import annotations

import os
import tempfile
from typing import Optional

from fastapi import APIRouter, BackgroundTasks, Depends, File, Form, HTTPException, UploadFile, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.user import User
from app.routers.auth import get_current_user_from_cookie
from app.routers.jobs import _job_to_response
from app.schemas.job import JobResponse
from app.services import models_projects
from app.services.job_queue import schedule_job
from app.services.job_runner import run_job_by_id, validate_job_parameters
from app.services.job_service import JobService
from app.utils.fair_use import FairUseViolation, check_job_create_allowed

router = APIRouter()


class SampleProjectRequest(BaseModel):
    slug: Optional[str] = Field(None, description="Optional project folder name")


class RunModelsRequest(BaseModel):
    project_path: str
    select: Optional[str] = None
    full_refresh: bool = False
    run_tests: bool = True
    run_async: bool = True


def _require_user(user: Optional[User]) -> User:
    if not user:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Authentication required")
    return user


@router.get("/projects")
async def list_model_projects(current_user: User = Depends(get_current_user_from_cookie)):
    user = _require_user(current_user)
    return {"projects": models_projects.list_projects(user.id)}


@router.post("/sample")
async def create_sample_project(
    body: SampleProjectRequest | None = None,
    current_user: User = Depends(get_current_user_from_cookie),
):
    user = _require_user(current_user)
    slug = body.slug if body else None
    project = models_projects.write_sample_project(user.id, slug=slug)
    return {"status": "success", "project": project}


@router.post("/upload")
async def upload_model_project(
    file: UploadFile = File(...),
    slug: Optional[str] = Form(None),
    current_user: User = Depends(get_current_user_from_cookie),
):
    user = _require_user(current_user)
    filename = file.filename or "project.zip"
    if not filename.lower().endswith(".zip"):
        raise HTTPException(status_code=400, detail="Upload a .zip of a dbt project")

    models_projects.ensure_models_root(user.id)
    with tempfile.NamedTemporaryFile(suffix=".zip", delete=False) as tmp:
        tmp_path = tmp.name
        while True:
            chunk = await file.read(1024 * 1024)
            if not chunk:
                break
            tmp.write(chunk)
    try:
        project = models_projects.unpack_project_zip(user.id, tmp_path, slug=slug)
    except (ValueError, OSError) as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    finally:
        try:
            os.unlink(tmp_path)
        except OSError:
            pass
    return {"status": "success", "project": project}


@router.post("/run", response_model=JobResponse, status_code=status.HTTP_201_CREATED)
async def run_model_project(
    body: RunModelsRequest,
    background_tasks: BackgroundTasks,
    current_user: User = Depends(get_current_user_from_cookie),
    db: Session = Depends(get_db),
):
    user = _require_user(current_user)
    try:
        project_path = models_projects.resolve_project_path(user.id, body.project_path)
    except (PermissionError, FileNotFoundError) as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    parameters = {
        "project_path": project_path,
        "select": body.select,
        "full_refresh": body.full_refresh,
        "run_tests": body.run_tests,
    }
    try:
        validate_job_parameters("dbt_run", parameters)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    try:
        check_job_create_allowed(db, user.id)
    except FairUseViolation as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc

    service = JobService(db)
    job = service.create_job(
        user_id=user.id,
        job_type="dbt_run",
        parameters=parameters,
        triggered_by="ui",
    )
    if body.run_async:
        schedule_job(job.job_id, background_tasks=background_tasks)
        return _job_to_response(job)

    run_job_by_id(job.job_id)
    db.expire_all()
    refreshed = service.get_job_for_user(job.job_id, user.id)
    return _job_to_response(refreshed or job)
