from __future__ import annotations

from typing import List, Optional

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, status
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.user import User
from app.routers.auth import get_current_user_from_cookie
from app.schemas.job import JobArtifactResponse, JobCreate, JobListResponse, JobLogResponse, JobResponse
from app.services.job_runner import run_job_by_id, validate_job_parameters
from app.services.job_queue import schedule_job
from app.services.job_service import JobService

router = APIRouter()


def _job_to_response(job) -> JobResponse:
    return JobResponse(
        job_id=job.job_id,
        job_type=job.job_type,
        status=job.status,
        parameters=job.parameters or {},
        result_summary=job.result_summary,
        error_message=job.error_message,
        triggered_by=job.triggered_by,
        progress_message=job.progress_message,
        parent_job_id=job.parent_job_id,
        created_at=job.created_at,
        started_at=job.started_at,
        completed_at=job.completed_at,
        duration_seconds=job.duration_seconds,
        artifacts=[JobArtifactResponse.model_validate(a) for a in (job.artifacts or [])],
    )


@router.post("", response_model=JobResponse, status_code=status.HTTP_201_CREATED)
async def create_job(
    body: JobCreate,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user_from_cookie),
):
    if not current_user:
        raise HTTPException(status_code=401, detail="Authentication required")

    try:
        validate_job_parameters(body.job_type, body.parameters)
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
        job_type=body.job_type,
        parameters=body.parameters,
        triggered_by=body.triggered_by or "api",
    )

    if body.run_async:
        schedule_job(job.job_id, background_tasks=background_tasks)
        return _job_to_response(job)

    run_job_by_id(job.job_id)
    db.expire_all()
    refreshed = service.get_job_for_user(job.job_id, current_user.id)
    return _job_to_response(refreshed or job)


@router.post("/", response_model=JobResponse, include_in_schema=False)
async def create_job_slash(
    body: JobCreate,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user_from_cookie),
):
    return await create_job(body, background_tasks, db, current_user)


@router.get("", response_model=JobListResponse)
async def list_jobs(
    job_type: Optional[str] = Query(None),
    status_filter: Optional[str] = Query(None, alias="status"),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user_from_cookie),
):
    if not current_user:
        raise HTTPException(status_code=401, detail="Authentication required")

    service = JobService(db)
    jobs, total = service.list_jobs_for_user(
        current_user.id,
        job_type=job_type,
        status=status_filter,
        limit=limit,
        offset=offset,
    )
    return JobListResponse(jobs=[_job_to_response(j) for j in jobs], total=total)


@router.get("/{job_id}", response_model=JobResponse)
async def get_job(
    job_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user_from_cookie),
):
    if not current_user:
        raise HTTPException(status_code=401, detail="Authentication required")

    service = JobService(db)
    job = service.get_job_for_user(job_id, current_user.id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    return _job_to_response(job)


@router.get("/{job_id}/logs", response_model=List[JobLogResponse])
async def get_job_logs(
    job_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user_from_cookie),
):
    if not current_user:
        raise HTTPException(status_code=401, detail="Authentication required")

    service = JobService(db)
    logs = service.list_logs(job_id, current_user.id)
    if logs is None:
        raise HTTPException(status_code=404, detail="Job not found")
    job = service.get_job_for_user(job_id, current_user.id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    return [JobLogResponse.model_validate(log) for log in logs]


@router.get("/{job_id}/artifacts", response_model=List[JobArtifactResponse])
async def get_job_artifacts(
    job_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user_from_cookie),
):
    if not current_user:
        raise HTTPException(status_code=401, detail="Authentication required")

    service = JobService(db)
    job = service.get_job_for_user(job_id, current_user.id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    artifacts = service.list_artifacts(job_id, current_user.id)
    return [JobArtifactResponse.model_validate(a) for a in artifacts]
