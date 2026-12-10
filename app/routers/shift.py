"""DataKru Shift API — guided stockout workflows."""

from __future__ import annotations

import os
from typing import List, Optional

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.shift import ShiftRun, ShiftWorkflow
from app.models.user import User
from app.routers.auth import get_current_user_from_cookie
from app.schemas.job import JobResponse
from app.schemas.shift import (
    AgentActivateRequest,
    BriefResponse,
    EvidenceResponse,
    MappingConfirm,
    PlanResponse,
    ProposeMappingsResponse,
    QualityCheckResponse,
    RerunRequest,
    ResumeResponse,
    RunRequest,
    SampleLoadResponse,
    ScheduleUpdateRequest,
    SchemaInspectResponse,
    ShiftRunResponse,
    ShiftWorkflowResponse,
    WorkflowCreate,
    WorkflowUpdatePaths,
)
from app.services.job_service import JobService
from app.services.shift import tools as shift_tools
from app.services.shift.agent import activate_continuous_workflow, interpret_instruction, set_schedule_paused
from app.services.shift.planner import interpret_goal
from app.services.shift.scheduler import poll_once
from app.utils.user_paths import UserPathError

router = APIRouter()


def _require_user(user: Optional[User]) -> User:
    if not user:
        raise HTTPException(status_code=401, detail="Authentication required")
    return user


def _http_from_path_error(exc: UserPathError) -> HTTPException:
    return HTTPException(status_code=exc.status_code, detail=str(exc))


def _workflow_response(db: Session, wf: ShiftWorkflow) -> ShiftWorkflowResponse:
    last_brief = None
    if wf.last_verified_run_id:
        try:
            last_brief = BriefResponse(**shift_tools.get_brief(db, wf.user_id, wf, run_id=wf.last_verified_run_id))
        except Exception:
            last_brief = None
    enrichment = shift_tools.enrich_workflow_dict(db, wf)
    return ShiftWorkflowResponse(
        workflow_id=wf.workflow_id,
        goal=wf.goal,
        status=wf.status,
        sales_path=wf.sales_path,
        inventory_path=wf.inventory_path,
        lookback_days=wf.lookback_days,
        risk_days=wf.risk_days,
        as_of_date=wf.as_of_date,
        as_of_needs_confirmation=enrichment["as_of_needs_confirmation"],
        mapping=wf.mapping,
        rules=wf.rules,
        plan=wf.plan,
        last_verified_run_id=wf.last_verified_run_id,
        last_run_status=enrichment["last_run_status"],
        last_run_id=enrichment["last_run_id"],
        last_job_id=enrichment["last_job_id"],
        open_url=enrichment["open_url"],
        ui_step=enrichment["ui_step"],
        created_at=wf.created_at,
        updated_at=wf.updated_at,
        last_verified_brief=last_brief,
    )


@router.post("/plan", response_model=PlanResponse)
async def plan_goal(
    body: WorkflowCreate,
    current_user: User = Depends(get_current_user_from_cookie),
):
    _require_user(current_user)
    return interpret_goal(body.goal)


@router.post("/agent/interpret")
async def agent_interpret(
    body: AgentActivateRequest,
    current_user: User = Depends(get_current_user_from_cookie),
):
    _require_user(current_user)
    return interpret_instruction(body.instruction)


@router.post("/agent/activate")
async def agent_activate(
    body: AgentActivateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user_from_cookie),
):
    user = _require_user(current_user)
    from app.utils.fair_use import FairUseViolation, check_job_create_allowed

    try:
        check_job_create_allowed(db, user.id)
    except FairUseViolation as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc
    try:
        result = activate_continuous_workflow(
            db,
            user.id,
            instruction=body.instruction,
            sales_path=body.sales_path,
            inventory_path=body.inventory_path,
            timezone_name=body.timezone,
            schedule_type="interval" if body.schedule_type == "interval" else "cron_daily",
            interval_seconds=body.interval_seconds,
            hour=body.hour,
            minute=body.minute,
            mapping_overrides=body.mapping,
            run_now=body.run_now,
            run_async=body.run_async,
        )
    except UserPathError as exc:
        raise _http_from_path_error(exc) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    wf = result.get("workflow")
    payload = {
        "workflow_id": result.get("workflow_id"),
        "status": result.get("status"),
        "decisions_needed": result.get("decisions_needed") or [],
        "tool_calls": result.get("tool_calls") or [],
        "timeline": result.get("timeline") or [],
        "activation": result.get("activation"),
        "inbox": result.get("inbox"),
        "workflow": _workflow_response(db, wf) if wf is not None else None,
        "brief": result.get("brief"),
        "run": ShiftRunResponse.model_validate(result["run"]).model_dump() if result.get("run") is not None else None,
    }
    return payload


@router.post("/workflows/{workflow_id}/schedule")
async def update_schedule(
    workflow_id: str,
    body: ScheduleUpdateRequest,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user_from_cookie),
):
    user = _require_user(current_user)
    wf = shift_tools.get_workflow_for_user(db, workflow_id, user.id)
    if not wf:
        raise HTTPException(status_code=404, detail="Workflow not found")
    rules = dict(wf.rules or {})
    schedule = dict(rules.get("schedule") or {})
    if body.paused is not None:
        wf = set_schedule_paused(db, wf, body.paused)
        rules = dict(wf.rules or {})
        schedule = dict(rules.get("schedule") or {})
    if body.enabled is not None:
        schedule["enabled"] = body.enabled
        schedule["paused"] = not body.enabled
    if body.interval_seconds is not None:
        schedule["interval_seconds"] = body.interval_seconds
    if body.hour is not None:
        schedule["hour"] = body.hour
    if body.minute is not None:
        schedule["minute"] = body.minute
    if body.timezone is not None:
        schedule["timezone"] = body.timezone
    rules["schedule"] = schedule
    wf.rules = rules
    db.commit()
    db.refresh(wf)

    run_payload = None
    if body.run_now:
        from app.utils.fair_use import FairUseViolation, check_job_create_allowed

        try:
            check_job_create_allowed(db, user.id)
        except FairUseViolation as exc:
            raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc
        try:
            run, _job = shift_tools.build_and_run_stockout(
                db,
                user.id,
                wf,
                background_tasks=background_tasks,
                run_async=body.run_async,
                triggered_by="shift_run_now",
            )
            run_payload = ShiftRunResponse.model_validate(run).model_dump()
        except (UserPathError, ValueError) as exc:
            if isinstance(exc, UserPathError):
                raise _http_from_path_error(exc) from exc
            raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {"workflow": _workflow_response(db, wf), "schedule": schedule, "run": run_payload}


@router.get("/workflows/{workflow_id}/timeline")
async def get_timeline(
    workflow_id: str,
    run_id: Optional[str] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user_from_cookie),
):
    user = _require_user(current_user)
    wf = shift_tools.get_workflow_for_user(db, workflow_id, user.id)
    if not wf:
        raise HTTPException(status_code=404, detail="Workflow not found")
    brief = shift_tools.get_brief(db, user.id, wf, run_id=run_id)
    return {
        "workflow_id": workflow_id,
        "run_id": brief.get("run_id"),
        "timeline": brief.get("timeline") or (wf.rules or {}).get("last_schedule_timeline") or [],
        "tool_calls": brief.get("tool_calls") or ((wf.rules or {}).get("agent") or {}).get("tool_calls") or [],
        "schedule": (wf.rules or {}).get("schedule"),
    }


@router.post("/scheduler/tick")
async def scheduler_tick(
    current_user: User = Depends(get_current_user_from_cookie),
):
    """Manual/demo tick for the persistent Shift scheduler (also runs in-process)."""
    user = _require_user(current_user)
    if not getattr(user, "is_admin", False) and os.getenv("SHIFT_ALLOW_TICK", "1") != "1":
        raise HTTPException(status_code=403, detail="Scheduler tick not allowed")
    return poll_once()


@router.get("/datasets")
async def list_datasets(current_user: User = Depends(get_current_user_from_cookie)):
    user = _require_user(current_user)
    return {"datasets": shift_tools.list_datasets(user.id)}


@router.post("/samples", response_model=SampleLoadResponse)
async def load_samples(
    fixture: str = Query("A"),
    current_user: User = Depends(get_current_user_from_cookie),
):
    user = _require_user(current_user)
    try:
        loaded = shift_tools.load_sample_datasets(user.id, fixture=fixture.upper())
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return SampleLoadResponse(**loaded)


@router.get("/inspect", response_model=SchemaInspectResponse)
async def inspect_schema(
    file_path: str,
    current_user: User = Depends(get_current_user_from_cookie),
):
    user = _require_user(current_user)
    try:
        return SchemaInspectResponse(**shift_tools.inspect_schema(user.id, file_path))
    except UserPathError as exc:
        raise _http_from_path_error(exc) from exc
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/workflows", response_model=ShiftWorkflowResponse, status_code=status.HTTP_201_CREATED)
async def create_workflow(
    body: WorkflowCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user_from_cookie),
):
    user = _require_user(current_user)
    try:
        wf = shift_tools.create_workflow(
            db,
            user.id,
            goal=body.goal,
            sales_path=body.sales_path,
            inventory_path=body.inventory_path,
            use_samples=body.use_samples,
            lookback_days=body.lookback_days,
            risk_days=body.risk_days,
            as_of_date=body.as_of_date,
        )
    except UserPathError as exc:
        raise _http_from_path_error(exc) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return _workflow_response(db, wf)


@router.get("/workflows", response_model=List[ShiftWorkflowResponse])
async def list_workflows(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user_from_cookie),
):
    user = _require_user(current_user)
    rows = (
        db.query(ShiftWorkflow)
        .filter(ShiftWorkflow.user_id == user.id)
        .order_by(ShiftWorkflow.updated_at.desc())
        .limit(50)
        .all()
    )
    return [_workflow_response(db, wf) for wf in rows]


@router.get("/workflows/{workflow_id}", response_model=ShiftWorkflowResponse)
async def get_workflow(
    workflow_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user_from_cookie),
):
    user = _require_user(current_user)
    wf = shift_tools.get_workflow_for_user(db, workflow_id, user.id)
    if not wf:
        raise HTTPException(status_code=404, detail="Workflow not found")
    return _workflow_response(db, wf)


@router.get("/workflows/{workflow_id}/resume", response_model=ResumeResponse)
async def resume_workflow(
    workflow_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user_from_cookie),
):
    user = _require_user(current_user)
    wf = shift_tools.get_workflow_for_user(db, workflow_id, user.id)
    if not wf:
        raise HTTPException(status_code=404, detail="Workflow not found")
    try:
        payload = shift_tools.resume_workflow(db, user.id, wf)
    except UserPathError as exc:
        raise _http_from_path_error(exc) from exc
    wf_resp = _workflow_response(db, payload["workflow"])
    latest = payload.get("latest_run")
    return ResumeResponse(
        workflow=wf_resp,
        latest_run=ShiftRunResponse.model_validate(latest) if latest else None,
        brief=BriefResponse(**payload["brief"]) if payload.get("brief") else None,
        evidence=EvidenceResponse(**payload["evidence"]) if payload.get("evidence") else None,
        proposals=ProposeMappingsResponse(**payload["proposals"]) if payload.get("proposals") else None,
        quality=QualityCheckResponse(**payload["quality"]) if payload.get("quality") else None,
    )


@router.patch("/workflows/{workflow_id}/paths", response_model=ShiftWorkflowResponse)
async def update_paths(
    workflow_id: str,
    body: WorkflowUpdatePaths,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user_from_cookie),
):
    user = _require_user(current_user)
    wf = shift_tools.get_workflow_for_user(db, workflow_id, user.id)
    if not wf:
        raise HTTPException(status_code=404, detail="Workflow not found")
    try:
        if body.sales_path:
            from app.utils.user_paths import relative_to_cwd, resolve_user_upload

            wf.sales_path = relative_to_cwd(resolve_user_upload(user.id, body.sales_path))
        if body.inventory_path:
            from app.utils.user_paths import relative_to_cwd, resolve_user_upload

            wf.inventory_path = relative_to_cwd(resolve_user_upload(user.id, body.inventory_path))
    except UserPathError as exc:
        raise _http_from_path_error(exc) from exc
    db.commit()
    db.refresh(wf)
    return _workflow_response(db, wf)


@router.post("/workflows/{workflow_id}/propose-mappings", response_model=ProposeMappingsResponse)
async def propose_mappings(
    workflow_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user_from_cookie),
):
    user = _require_user(current_user)
    wf = shift_tools.get_workflow_for_user(db, workflow_id, user.id)
    if not wf:
        raise HTTPException(status_code=404, detail="Workflow not found")
    try:
        return shift_tools.propose_mappings(user.id, wf)
    except UserPathError as exc:
        raise _http_from_path_error(exc) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/workflows/{workflow_id}/confirm-mappings", response_model=ShiftWorkflowResponse)
async def confirm_mappings(
    workflow_id: str,
    body: MappingConfirm,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user_from_cookie),
):
    user = _require_user(current_user)
    wf = shift_tools.get_workflow_for_user(db, workflow_id, user.id)
    if not wf:
        raise HTTPException(status_code=404, detail="Workflow not found")
    try:
        wf = shift_tools.confirm_mappings(db, user.id, wf, body)
    except UserPathError as exc:
        raise _http_from_path_error(exc) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return _workflow_response(db, wf)


@router.post("/workflows/{workflow_id}/quality", response_model=QualityCheckResponse)
async def run_quality(
    workflow_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user_from_cookie),
):
    user = _require_user(current_user)
    wf = shift_tools.get_workflow_for_user(db, workflow_id, user.id)
    if not wf:
        raise HTTPException(status_code=404, detail="Workflow not found")
    try:
        result = shift_tools.run_quality_checks(user.id, wf)
    except UserPathError as exc:
        raise _http_from_path_error(exc) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return QualityCheckResponse(**result)


@router.post("/workflows/{workflow_id}/run", response_model=ShiftRunResponse, status_code=status.HTTP_201_CREATED)
async def run_workflow(
    workflow_id: str,
    body: RunRequest,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user_from_cookie),
):
    user = _require_user(current_user)
    wf = shift_tools.get_workflow_for_user(db, workflow_id, user.id)
    if not wf:
        raise HTTPException(status_code=404, detail="Workflow not found")
    from app.utils.fair_use import FairUseViolation, check_job_create_allowed

    try:
        check_job_create_allowed(db, user.id)
    except FairUseViolation as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc
    try:
        run, _job = shift_tools.build_and_run_stockout(
            db,
            user.id,
            wf,
            background_tasks=background_tasks,
            run_async=body.run_async,
        )
    except UserPathError as exc:
        raise _http_from_path_error(exc) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    db.refresh(run)
    return ShiftRunResponse.model_validate(run)


@router.post("/workflows/{workflow_id}/rerun", response_model=ShiftRunResponse, status_code=status.HTTP_201_CREATED)
async def rerun_workflow(
    workflow_id: str,
    body: RerunRequest,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user_from_cookie),
):
    user = _require_user(current_user)
    wf = shift_tools.get_workflow_for_user(db, workflow_id, user.id)
    if not wf:
        raise HTTPException(status_code=404, detail="Workflow not found")
    from app.utils.fair_use import FairUseViolation, check_job_create_allowed

    try:
        check_job_create_allowed(db, user.id)
    except FairUseViolation as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc
    try:
        run, _job = shift_tools.build_and_run_stockout(
            db,
            user.id,
            wf,
            inventory_path=body.inventory_path,
            sales_path=body.sales_path,
            as_of_date=body.as_of_date,
            lookback_days=body.lookback_days,
            background_tasks=background_tasks,
            run_async=body.run_async,
        )
    except UserPathError as exc:
        raise _http_from_path_error(exc) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    db.refresh(run)
    return ShiftRunResponse.model_validate(run)


@router.get("/workflows/{workflow_id}/brief", response_model=BriefResponse)
async def get_brief(
    workflow_id: str,
    run_id: Optional[str] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user_from_cookie),
):
    user = _require_user(current_user)
    wf = shift_tools.get_workflow_for_user(db, workflow_id, user.id)
    if not wf:
        raise HTTPException(status_code=404, detail="Workflow not found")
    return BriefResponse(**shift_tools.get_brief(db, user.id, wf, run_id=run_id))


@router.get("/workflows/{workflow_id}/evidence", response_model=EvidenceResponse)
async def get_evidence(
    workflow_id: str,
    run_id: Optional[str] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user_from_cookie),
):
    user = _require_user(current_user)
    wf = shift_tools.get_workflow_for_user(db, workflow_id, user.id)
    if not wf:
        raise HTTPException(status_code=404, detail="Workflow not found")
    return EvidenceResponse(**shift_tools.get_evidence(db, user.id, wf, run_id=run_id))


@router.get("/workflows/{workflow_id}/runs", response_model=List[ShiftRunResponse])
async def list_runs(
    workflow_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user_from_cookie),
):
    user = _require_user(current_user)
    wf = shift_tools.get_workflow_for_user(db, workflow_id, user.id)
    if not wf:
        raise HTTPException(status_code=404, detail="Workflow not found")
    rows = (
        db.query(ShiftRun)
        .filter(ShiftRun.workflow_id == workflow_id, ShiftRun.user_id == user.id)
        .order_by(ShiftRun.created_at.desc())
        .limit(50)
        .all()
    )
    return [ShiftRunResponse.model_validate(r) for r in rows]


@router.get("/workflows/{workflow_id}/runs/{run_id}", response_model=ShiftRunResponse)
async def get_run(
    workflow_id: str,
    run_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user_from_cookie),
):
    user = _require_user(current_user)
    wf = shift_tools.get_workflow_for_user(db, workflow_id, user.id)
    if not wf:
        raise HTTPException(status_code=404, detail="Workflow not found")
    run = shift_tools.get_run_for_user(db, run_id, user.id)
    if not run or run.workflow_id != workflow_id:
        raise HTTPException(status_code=404, detail="Run not found")
    if run.job_id:
        shift_tools.sync_run_from_job(db, run, wf)
        db.refresh(run)
    return ShiftRunResponse.model_validate(run)


@router.get("/workflows/{workflow_id}/job", response_model=JobResponse)
async def get_latest_job(
    workflow_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user_from_cookie),
):
    user = _require_user(current_user)
    wf = shift_tools.get_workflow_for_user(db, workflow_id, user.id)
    if not wf:
        raise HTTPException(status_code=404, detail="Workflow not found")
    run = (
        db.query(ShiftRun)
        .filter(ShiftRun.workflow_id == workflow_id, ShiftRun.user_id == user.id)
        .order_by(ShiftRun.created_at.desc())
        .first()
    )
    if not run or not run.job_id:
        raise HTTPException(status_code=404, detail="No job for this workflow yet")
    job = JobService(db).get_job_for_user(run.job_id, user.id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    from app.routers.jobs import _job_to_response

    return _job_to_response(job)
