"""DataKru Shift API — guided stockout workflows."""

from __future__ import annotations

import os
import shutil
import tempfile
from typing import List, Optional

from starlette.concurrency import run_in_threadpool
from fastapi import APIRouter, BackgroundTasks, Depends, File, HTTPException, Query, UploadFile, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.shift import ShiftRun, ShiftWorkflow
from app.models.user import User
from app.routers.auth import get_current_user_from_cookie
from app.schemas.job import JobResponse
from app.schemas.shift import (
    AgentActivateRequest,
    AskShiftRequest,
    BriefResponse,
    DeliveryStatusResponse,
    EvidenceResponse,
    MappingConfirm,
    NotificationReadRequest,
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
    WatchPauseRequest,
    WorkflowArchiveRequest,
    WorkflowRenameRequest,
    WorkflowCreate,
    WorkflowUpdatePaths,
)
from app.services.job_service import JobService
from app.services.shift import runs as shift_runs
from app.services.shift import tools as shift_tools
from app.services.shift.agent import (
    activate_continuous_workflow,
    enable_schedule,
    interpret_instruction,
    set_schedule_paused,
)
from app.services.shift import ask_routing, llm, status as status_mod, usage as shift_usage, watches as watches_mod
from app.services.shift.ask import ask_shift, list_watches, set_watch_paused
from app.services.shift.planner import interpret_goal
from app.services.shift.suggestions import build_suggestions
from app.services.shift.scheduler import compute_next_run_at, poll_once, public_schedule, schedule_int
from app.utils.user_paths import UserPathError

router = APIRouter()


def _require_user(user: Optional[User]) -> User:
    if not user:
        raise HTTPException(status_code=401, detail="Authentication required")
    return user


def _http_from_path_error(exc: UserPathError) -> HTTPException:
    return HTTPException(status_code=exc.status_code, detail=str(exc))


def _require_run_in_workflow(db: Session, user: User, workflow_id: str, run_id: Optional[str]) -> None:
    """A run-specific request must name a run that belongs to this user's workflow."""
    if not run_id:
        return
    run = shift_tools.get_run_for_user(db, run_id, user.id)
    if not run or run.workflow_id != workflow_id:
        raise HTTPException(status_code=404, detail="That brief could not be found for this workflow.")


def _require_not_archived(wf: ShiftWorkflow) -> None:
    if wf.archived_at is not None:
        raise HTTPException(status_code=409, detail="This workflow is archived. Restore it before delivering data or running it.")


def _workflow_response(db: Session, wf: ShiftWorkflow) -> ShiftWorkflowResponse:
    last_brief = None
    if wf.last_verified_run_id:
        try:
            last_brief = BriefResponse(**shift_tools.get_brief(db, wf.user_id, wf, run_id=wf.last_verified_run_id))
        except Exception:
            last_brief = None
    enrichment = shift_tools.enrich_workflow_dict(db, wf)
    rules_out = dict(wf.rules) if isinstance(wf.rules, dict) else wf.rules
    if isinstance(rules_out, dict) and isinstance(rules_out.get("schedule"), dict):
        rules_out["schedule"] = public_schedule(rules_out["schedule"])
    return ShiftWorkflowResponse(
        workflow_id=wf.workflow_id,
        name=status_mod.display_name(wf),
        archived=wf.archived_at is not None,
        summary=status_mod.summarize(db, wf),
        goal=wf.goal,
        status=wf.status,
        sales_path=wf.sales_path,
        inventory_path=wf.inventory_path,
        lookback_days=wf.lookback_days,
        risk_days=wf.risk_days,
        as_of_date=wf.as_of_date,
        as_of_needs_confirmation=enrichment["as_of_needs_confirmation"],
        mapping=wf.mapping,
        rules=rules_out,
        plan=wf.plan,
        last_verified_run_id=wf.last_verified_run_id,
        last_run_status=enrichment["last_run_status"],
        last_run_id=enrichment["last_run_id"],
        last_job_id=enrichment["last_job_id"],
        open_url=enrichment["open_url"],
        ui_step=enrichment["ui_step"],
        uses_sample_data=shift_tools.uses_sample_data(wf),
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


@router.get("/llm/status")
async def llm_status(current_user: User = Depends(get_current_user_from_cookie)):
    """Whether live model use is configured. No key, key source or full endpoint is ever returned."""
    _require_user(current_user)
    cfg = llm.get_config()
    return {**cfg.public(), "rules_fallback": True}


@router.post("/agent/interpret")
async def agent_interpret(
    body: AgentActivateRequest,
    current_user: User = Depends(get_current_user_from_cookie),
):
    user = _require_user(current_user)
    # The model call is blocking network I/O: run it in the thread pool, never on the event loop.
    return await run_in_threadpool(interpret_instruction, body.instruction, user_id=user.id)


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
    interpreted = await run_in_threadpool(lambda: interpret_instruction(body.instruction, user_id=user.id, task="interpret"))
    try:
        result = activate_continuous_workflow(
            db,
            user.id,
            interpreted=interpreted,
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
    if wf is not None:
        db.refresh(wf)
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
        "interpreted": result.get("interpreted"),
        "interpreter": (result.get("interpreted") or {}).get("interpreter_meta")
        or {"used_model": False, "fallback_reason": "unknown"},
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
    _require_not_archived(wf)
    rules = dict(wf.rules or {})
    schedule = dict(rules.get("schedule") or {})
    if not schedule.get("schedule_type"):
        # One-time workflow with no schedule yet.
        if body.enabled or body.paused is False:
            wf = enable_schedule(
                db,
                wf,
                timezone_name=body.timezone or "Asia/Kolkata",
                schedule_type=body.schedule_type or "cron_daily",
                interval_seconds=body.interval_seconds or 30,
                hour=body.hour if body.hour is not None else 9,
                minute=body.minute if body.minute is not None else 0,
            )
            rules = dict(wf.rules or {})
            schedule = dict(rules.get("schedule") or {})
            body = body.model_copy(
                update={
                    "paused": None,
                    "enabled": None,
                    "schedule_type": None,
                    "interval_seconds": None,
                    "hour": None,
                    "minute": None,
                    "timezone": None,
                }
            )
        elif body.paused is True or body.enabled is False:
            raise HTTPException(status_code=400, detail="This workflow has no schedule to pause.")
    if body.paused is not None:
        wf = set_schedule_paused(db, wf, body.paused)
        rules = dict(wf.rules or {})
        schedule = dict(rules.get("schedule") or {})
    if body.enabled is not None:
        schedule["enabled"] = body.enabled
        schedule["paused"] = not body.enabled
    if body.schedule_type is not None:
        schedule["schedule_type"] = body.schedule_type
    if body.interval_seconds is not None:
        schedule["interval_seconds"] = body.interval_seconds
    if body.hour is not None:
        schedule["hour"] = body.hour
        schedule["local_time"] = f"{int(body.hour):02d}:{schedule_int(schedule, 'minute', 0):02d}"
    if body.minute is not None:
        schedule["minute"] = body.minute
        schedule["local_time"] = f"{schedule_int(schedule, 'hour', 9):02d}:{int(body.minute):02d}"
    if body.timezone is not None:
        schedule["timezone"] = body.timezone
    # Recompute next run whenever schedule knobs change (unless only pausing).
    if any(
        v is not None
        for v in (body.schedule_type, body.interval_seconds, body.hour, body.minute, body.timezone, body.enabled)
    ) or (body.paused is False):
        if schedule.get("enabled") and not schedule.get("paused"):
            schedule["next_run_at"] = compute_next_run_at(
                schedule_type=schedule.get("schedule_type") or "cron_daily",
                interval_seconds=int(schedule.get("interval_seconds") or 30),
                hour=schedule_int(schedule, "hour", 9),
                minute=schedule_int(schedule, "minute", 0),
                timezone_name=schedule.get("timezone") or "Asia/Kolkata",
            )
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
    return {"workflow": _workflow_response(db, wf), "schedule": public_schedule(schedule), "run": run_payload}


@router.post("/workflows/{workflow_id}/deliver", response_model=DeliveryStatusResponse)
async def deliver_new_data(
    workflow_id: str,
    sales: UploadFile = File(...),
    inventory: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user_from_cookie),
):
    """Upload sales+inventory together for the next scheduled run. Does not run now."""
    user = _require_user(current_user)
    wf = shift_tools.get_workflow_for_user(db, workflow_id, user.id)
    if not wf:
        raise HTTPException(status_code=404, detail="Workflow not found")
    _require_not_archived(wf)
    tmp_dir = tempfile.mkdtemp(prefix="shift_deliver_")
    try:
        sales_path = os.path.join(tmp_dir, "sales.csv")
        inv_path = os.path.join(tmp_dir, "inventory.csv")
        with open(sales_path, "wb") as fh:
            shutil.copyfileobj(sales.file, fh)
        with open(inv_path, "wb") as fh:
            shutil.copyfileobj(inventory.file, fh)
        delivery = shift_tools.deliver_inbox_pair(
            db,
            user.id,
            wf,
            sales_abs=sales_path,
            inventory_abs=inv_path,
            source="upload",
        )
        return DeliveryStatusResponse(**delivery)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)


@router.post("/workflows/{workflow_id}/deliver-sample", response_model=DeliveryStatusResponse)
async def deliver_next_day_sample(
    workflow_id: str,
    fixture: str = Query("D"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user_from_cookie),
):
    """Queue the next-day demo fixture into the inbox. Does not run now."""
    user = _require_user(current_user)
    wf = shift_tools.get_workflow_for_user(db, workflow_id, user.id)
    if not wf:
        raise HTTPException(status_code=404, detail="Workflow not found")
    _require_not_archived(wf)
    try:
        delivery = shift_tools.deliver_fixture_to_inbox(db, user.id, wf, fixture=fixture.upper())
        return DeliveryStatusResponse(**delivery)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/workflows/{workflow_id}/delivery", response_model=DeliveryStatusResponse)
async def get_delivery(
    workflow_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user_from_cookie),
):
    user = _require_user(current_user)
    wf = shift_tools.get_workflow_for_user(db, workflow_id, user.id)
    if not wf:
        raise HTTPException(status_code=404, detail="Workflow not found")
    return DeliveryStatusResponse(**shift_tools.get_delivery_status(wf))


@router.post("/workflows/{workflow_id}/ask")
async def ask_workflow(
    workflow_id: str,
    body: AskShiftRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user_from_cookie),
):
    user = _require_user(current_user)
    wf = shift_tools.get_workflow_for_user(db, workflow_id, user.id)
    if not wf:
        raise HTTPException(status_code=404, detail="Workflow not found")
    _require_run_in_workflow(db, user, workflow_id, body.run_id)
    route = None
    if not body.approve_watch:
        # Blocking provider call: thread pool, not the event loop. Approvals never consult a model.
        route = await run_in_threadpool(ask_routing.model_route, body.question)
    try:
        return ask_shift(
            db,
            user.id,
            wf,
            question=body.question,
            run_id=body.run_id,
            approve_watch=body.approve_watch,
            watch_product_id=body.watch_product_id,
            watch_threshold_days=body.watch_threshold_days,
            proposal_id=body.proposal_id,
            route=route,
        )
    except ValueError as exc:
        # The provider may already have been paid for this question. Make sure that cost is on the ledger
        # (idempotent on the call's event id, so nothing is counted twice if ask_shift had recorded it).
        if route is not None and route.meta:
            shift_usage.record_event(db, user_id=user.id, workflow_id=wf.workflow_id, task="ask", meta=dict(route.meta))
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/workflows/{workflow_id}/llm-usage")
async def get_llm_usage(
    workflow_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user_from_cookie),
):
    """Actual model tokens, latency and cost for this workflow (no credentials, no prompts)."""
    user = _require_user(current_user)
    wf = shift_tools.get_workflow_for_user(db, workflow_id, user.id)
    if not wf:
        raise HTTPException(status_code=404, detail="Workflow not found")
    return shift_usage.workflow_summary(db, wf, with_recent=True)


@router.get("/llm-usage")
async def get_user_llm_usage(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user_from_cookie),
):
    """Everything this user's Shift spent on models, including previews that were never activated."""
    user = _require_user(current_user)
    return shift_usage.user_summary(db, user.id)


@router.get("/workflows/{workflow_id}/watches")
async def get_watches(
    workflow_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user_from_cookie),
):
    user = _require_user(current_user)
    wf = shift_tools.get_workflow_for_user(db, workflow_id, user.id)
    if not wf:
        raise HTTPException(status_code=404, detail="Workflow not found")
    return list_watches(wf, db)


@router.get("/workflows/{workflow_id}/suggestions")
async def get_suggestions(
    workflow_id: str,
    run_id: Optional[str] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user_from_cookie),
):
    """Ask Shift suggestions for the selected brief. Deterministic: no model call, no invented products."""
    user = _require_user(current_user)
    wf = shift_tools.get_workflow_for_user(db, workflow_id, user.id)
    if not wf:
        raise HTTPException(status_code=404, detail="Workflow not found")
    _require_run_in_workflow(db, user, workflow_id, run_id)
    return build_suggestions(db, user.id, wf, run_id=run_id)


@router.get("/workflows/{workflow_id}/notifications")
async def get_notifications(
    workflow_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user_from_cookie),
):
    """Persisted in-app notifications for this workflow (survive reloads and other browsers)."""
    user = _require_user(current_user)
    wf = shift_tools.get_workflow_for_user(db, workflow_id, user.id)
    if not wf:
        raise HTTPException(status_code=404, detail="Workflow not found")
    notes = watches_mod.list_notifications(db, wf)
    return {"notifications": notes, "unread": sum(1 for n in notes if not n["read"])}


@router.post("/workflows/{workflow_id}/notifications/read")
async def read_notifications(
    workflow_id: str,
    body: NotificationReadRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user_from_cookie),
):
    user = _require_user(current_user)
    wf = shift_tools.get_workflow_for_user(db, workflow_id, user.id)
    if not wf:
        raise HTTPException(status_code=404, detail="Workflow not found")
    marked = watches_mod.mark_read(db, wf, body.notification_ids)
    notes = watches_mod.list_notifications(db, wf)
    return {"marked": marked, "notifications": notes, "unread": sum(1 for n in notes if not n["read"])}


@router.post("/workflows/{workflow_id}/watches/{watch_id}")
async def pause_watch(
    workflow_id: str,
    watch_id: str,
    body: WatchPauseRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user_from_cookie),
):
    user = _require_user(current_user)
    wf = shift_tools.get_workflow_for_user(db, workflow_id, user.id)
    if not wf:
        raise HTTPException(status_code=404, detail="Workflow not found")
    try:
        return set_watch_paused(db, wf, watch_id, body.paused)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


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
    include_archived: bool = Query(False),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user_from_cookie),
):
    user = _require_user(current_user)
    query = db.query(ShiftWorkflow).filter(ShiftWorkflow.user_id == user.id)
    if not include_archived:
        query = query.filter(ShiftWorkflow.archived_at.is_(None))
    rows = query.order_by(ShiftWorkflow.updated_at.desc()).limit(50).all()
    return [_workflow_response(db, wf) for wf in rows]


@router.patch("/workflows/{workflow_id}", response_model=ShiftWorkflowResponse)
async def rename_workflow(
    workflow_id: str,
    body: WorkflowRenameRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user_from_cookie),
):
    user = _require_user(current_user)
    wf = shift_tools.get_workflow_for_user(db, workflow_id, user.id)
    if not wf:
        raise HTTPException(status_code=404, detail="Workflow not found")
    try:
        wf.name = status_mod.clean_name(body.name)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    db.commit()
    db.refresh(wf)
    return _workflow_response(db, wf)


@router.post("/workflows/{workflow_id}/archive", response_model=ShiftWorkflowResponse)
async def archive_workflow(
    workflow_id: str,
    body: WorkflowArchiveRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user_from_cookie),
):
    """Archive hides a workflow and stops its schedule; history, briefs and evidence stay. Restore reverses it.

    There is deliberately no permanent delete here."""
    user = _require_user(current_user)
    wf = shift_tools.get_workflow_for_user(db, workflow_id, user.id)
    if not wf:
        raise HTTPException(status_code=404, detail="Workflow not found")
    status_mod.set_archived(db, wf, body.archived)
    db.refresh(wf)
    return _workflow_response(db, wf)


@router.get("/workflows/{workflow_id}/status")
async def workflow_status(
    workflow_id: str,
    run_id: Optional[str] = Query(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user_from_cookie),
):
    """Status area and execution stages for the workflow, or for one selected execution."""
    user = _require_user(current_user)
    wf = shift_tools.get_workflow_for_user(db, workflow_id, user.id)
    if not wf:
        raise HTTPException(status_code=404, detail="Workflow not found")
    _require_run_in_workflow(db, user, workflow_id, run_id)
    run = shift_tools.get_run_for_user(db, run_id, user.id) if run_id else None
    return {"summary": status_mod.summarize(db, wf), "execution": status_mod.execution_stages(db, wf, run)}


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


@router.get("/workflows/{workflow_id}/live")
async def live_status(
    workflow_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user_from_cookie),
):
    """Cheap status snapshot an open workspace polls to stay current."""
    user = _require_user(current_user)
    wf = shift_tools.get_workflow_for_user(db, workflow_id, user.id)
    if not wf:
        raise HTTPException(status_code=404, detail="Workflow not found")
    latest = shift_tools.latest_run_for_workflow(db, wf)
    if latest and latest.job_id and latest.status in ("pending", "running"):
        shift_tools.sync_run_from_job(db, latest, wf)
        db.refresh(latest)
        db.refresh(wf)
    rules = wf.rules or {}
    verified_as_of = None
    if wf.last_verified_run_id:
        verified = shift_tools.get_run_for_user(db, wf.last_verified_run_id, user.id)
        if verified and isinstance(verified.brief_json, dict):
            verified_as_of = verified.brief_json.get("as_of_date")
    return {
        "workflow_id": wf.workflow_id,
        "status": wf.status,
        "last_verified_run_id": wf.last_verified_run_id,
        "verified_as_of_date": verified_as_of,
        "uses_sample_data": shift_tools.uses_sample_data(wf),
        "latest_run_id": latest.run_id if latest else None,
        "latest_run_status": latest.status if latest else None,
        "schedule": public_schedule(rules.get("schedule")),
        "delivery": shift_tools.get_delivery_status(wf),
        "blocked_attempt": rules.get("last_blocked_attempt"),
        "watches": [watches_mod.watch_view(w) for w in (rules.get("watches") or [])],
        "notifications": watches_mod.list_notifications(db, wf),
        "unread_notifications": sum(1 for n in watches_mod.list_notifications(db, wf) if not n["read"]),
        "summary": status_mod.summarize(db, wf),
        "execution": status_mod.execution_stages(db, wf),
    }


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
    wf_obj = payload["workflow"]
    rules = wf_obj.rules or {}
    agent = rules.get("agent") or {}
    delivery = shift_tools.get_delivery_status(wf_obj)
    return ResumeResponse(
        workflow=wf_resp,
        latest_run=ShiftRunResponse.model_validate(latest) if latest else None,
        brief=BriefResponse(**payload["brief"]) if payload.get("brief") else None,
        evidence=EvidenceResponse(**payload["evidence"]) if payload.get("evidence") else None,
        proposals=ProposeMappingsResponse(**payload["proposals"]) if payload.get("proposals") else None,
        quality=QualityCheckResponse(**payload["quality"]) if payload.get("quality") else None,
        delivery=DeliveryStatusResponse(**delivery),
        blocked_attempt=rules.get("last_blocked_attempt"),
        schedule=public_schedule(rules.get("schedule")),
        timeline=(payload.get("brief") or {}).get("timeline")
        or rules.get("last_schedule_timeline")
        or agent.get("timeline"),
        tool_calls=(payload.get("brief") or {}).get("tool_calls") or agent.get("tool_calls"),
        interpreter=(agent.get("interpreted") or {}).get("interpreter_meta")
        or {"used_model": False, "mode": agent.get("interpreted", {}).get("interpreter") if isinstance(agent.get("interpreted"), dict) else None},
        watches=[watches_mod.watch_view(w) for w in (rules.get("watches") or [])],
        notifications=watches_mod.list_notifications(db, wf_obj),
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
    _require_not_archived(wf)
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
    _require_not_archived(wf)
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
    _require_run_in_workflow(db, user, workflow_id, run_id)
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
    _require_run_in_workflow(db, user, workflow_id, run_id)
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
        .order_by(*shift_runs.RUN_ORDER)
        .limit(50)
        .all()
    )
    verified = shift_runs.latest_verified(db, wf)
    out = []
    for index, r in enumerate(rows):
        item = ShiftRunResponse.model_validate(r)
        item.is_latest_verified = bool(verified and r.run_id == verified.run_id)
        item.is_latest_attempt = index == 0
        out.append(item)
    return out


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
        .order_by(*shift_runs.RUN_ORDER)
        .first()
    )
    if not run or not run.job_id:
        raise HTTPException(status_code=404, detail="No job for this workflow yet")
    job = JobService(db).get_job_for_user(run.job_id, user.id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    from app.routers.jobs import _job_to_response

    return _job_to_response(job)
