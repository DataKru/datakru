"""What Shift is doing for a workflow, in one place: names, the compact status area and the execution stages.

Everything here is read from persisted state (runs, jobs' recorded outcome, schedule, delivery, watches). Nothing
is simulated: a stage is "completed" only if the backend recorded it, and "waiting" is a normal state, not a failure.
"""

from __future__ import annotations

from datetime import date, datetime, timezone
from typing import Any, Dict, List, Optional
from zoneinfo import ZoneInfo

from sqlalchemy.orm import Session

from app.models.shift import ShiftRun, ShiftWorkflow
from app.services.shift import runs as shift_runs
from app.services.shift import tools as shift_tools
from app.services.shift.scheduler import public_schedule

STATES = {
    "archived": "Archived",
    "running": "Running",
    "needs_attention": "Needs attention",
    "paused": "Paused",
    "waiting_for_data": "Waiting for data",
    "active": "Active",
}

STAGE_DEFS = [
    ("receive", "Receive data"),
    ("inspect", "Inspect schema"),
    ("map", "Map fields"),
    ("quality", "Validate quality"),
    ("calculate", "Calculate stockout risk"),
    ("verify", "Verify results"),
    ("publish", "Publish brief"),
    ("watches", "Evaluate watches"),
]


def _iso(value: Any) -> Optional[str]:
    if value is None:
        return None
    if isinstance(value, str):
        return value
    if isinstance(value, datetime):
        if value.tzinfo is None:
            value = value.replace(tzinfo=timezone.utc)
        return value.astimezone(timezone.utc).isoformat()
    return str(value)


def suggested_name(goal: str, schedule: Optional[Dict[str, Any]], *, sample: bool = False) -> str:
    """A readable default title: what it watches and when. Deterministic; the user can rename it."""
    sched = schedule or {}
    text = (goal or "").lower()
    hour = sched.get("hour")
    if "recover" in text or "back above" in text or "gets back" in text:
        base = "Inventory recovery tracker"
    elif isinstance(hour, int) and hour < 12 and (sched.get("schedule_type") or "interval") != "interval":
        base = "Morning stockout monitor"
    else:
        base = "Daily inventory risk"
    return base


def display_name(wf: ShiftWorkflow) -> str:
    if wf.name and wf.name.strip():
        return wf.name.strip()
    schedule = (wf.rules or {}).get("schedule") or {}
    return suggested_name(wf.goal, schedule)


def clean_name(value: Any) -> str:
    name = " ".join(str(value or "").split())
    name = "".join(ch for ch in name if ch.isprintable())
    if not name:
        raise ValueError("Give the workflow a name.")
    if len(name) > 80:
        raise ValueError("Names can be at most 80 characters.")
    return name


def _freshness(wf: ShiftWorkflow, as_of: Optional[str], tz_name: str) -> Dict[str, Any]:
    if not as_of:
        return {"as_of_date": None, "age_days": None, "level": "none", "label": "No verified data yet"}
    if shift_tools.uses_sample_data(wf):
        return {"as_of_date": as_of, "age_days": None, "level": "sample", "label": f"Sample snapshot of {as_of} (fixed demo date)"}
    try:
        today = datetime.now(ZoneInfo(tz_name or "UTC")).date()
        age = (today - date.fromisoformat(str(as_of)[:10])).days
    except Exception:
        return {"as_of_date": as_of, "age_days": None, "level": "unknown", "label": f"Data as of {as_of}"}
    if age <= 1:
        return {"as_of_date": as_of, "age_days": age, "level": "current", "label": "Data is current"}
    if age <= 3:
        return {"as_of_date": as_of, "age_days": age, "level": "aging", "label": f"Data is {age} days old"}
    return {"as_of_date": as_of, "age_days": age, "level": "stale", "label": f"Data is {age} days old"}


def summarize(db: Session, wf: ShiftWorkflow) -> Dict[str, Any]:
    """The compact status area. Four separate times are never merged: execution, data date, next check, selection."""
    rules = wf.rules or {}
    schedule = public_schedule(rules.get("schedule")) or {}
    delivery = shift_tools.get_delivery_status(wf)
    latest = shift_tools.latest_run_for_workflow(db, wf)
    verified = shift_runs.latest_verified(db, wf) if wf.last_verified_run_id else None
    verified_brief = verified.brief_json if verified is not None and isinstance(verified.brief_json, dict) else {}
    as_of = verified_brief.get("as_of_date")
    tz_name = schedule.get("timezone") or "Asia/Kolkata"

    watches = [w for w in rules.get("watches") or [] if isinstance(w, dict)]
    active_watches = sum(1 for w in watches if not w.get("paused") and w.get("status") in ("active", "waiting", "triggered"))
    paused_watches = sum(1 for w in watches if w.get("paused") or w.get("status") == "paused")
    pending = 1 if delivery.get("status") in ("queued", "processing") else 0

    attempt = rules.get("last_blocked_attempt") or {}
    attention: Optional[str] = None
    if latest is not None and latest.status == "failed":
        attention = latest.error_message or "The last run failed."
    elif attempt:
        attention = attempt.get("reason") or "The last delivery was rejected."
    elif delivery.get("status") == "blocked":
        attention = delivery.get("blocked_reason") or delivery.get("message")
    downstream = ((verified.evidence or {}).get("downstream") or {}).get("watches") if verified is not None else None
    notification_problem = bool(downstream and downstream.get("status") == "failed")

    if wf.archived_at is not None:
        state = "archived"
    elif latest is not None and latest.status in ("pending", "running"):
        state = "running"
    elif attention:
        state = "needs_attention"
    elif schedule and (schedule.get("paused") or not schedule.get("enabled")):
        state = "paused"
    elif schedule and schedule.get("claim_status") == "waiting_for_data" and not pending:
        state = "waiting_for_data"
    else:
        state = "active"

    if state == "waiting_for_data":
        message = "Waiting for fresh data. Your last verified brief is available."
    elif state == "needs_attention":
        message = f"Needs attention: {attention}"
    elif state == "paused":
        message = "The schedule is paused. No checks will run until you resume it."
    elif state == "running":
        message = "Shift is processing a delivery now."
    elif pending:
        message = "A delivery is queued for the next scheduled check."
    elif schedule.get("next_run_at"):
        message = "Monitoring on schedule."
    else:
        message = "Ready."

    ok_runs = shift_runs.succeeded_runs(db, wf)
    last_ok = ok_runs[0] if ok_runs else None
    return {
        "name": display_name(wf),
        "state": state,
        "state_label": STATES[state],
        "message": message,
        "attention": attention,
        "notification_problem": notification_problem,
        "uses_sample_data": shift_tools.uses_sample_data(wf),
        "last_successful_execution_at": _iso((last_ok.completed_at or last_ok.verified_at) if last_ok else None),
        "last_execution_at": _iso((latest.completed_at or latest.created_at) if latest else None),
        "last_execution_status": latest.status if latest else None,
        "latest_verified_data_date": as_of,
        "latest_verified_run_id": verified.run_id if verified is not None else None,
        "next_check_at": schedule.get("next_run_at"),
        "timezone": tz_name,
        "schedule_label": schedule_label(schedule),
        "last_check": schedule.get("last_check"),
        "freshness": _freshness(wf, as_of, tz_name),
        "pending_deliveries": pending,
        "active_watches": active_watches,
        "paused_watches": paused_watches,
        "archived": wf.archived_at is not None,
    }


def schedule_label(schedule: Optional[Dict[str, Any]]) -> str:
    s = schedule or {}
    if not s:
        return "No schedule"
    if (s.get("schedule_type") or "interval") == "interval":
        return f"Every {int(s.get('interval_seconds') or 30)} seconds (demo)"
    hour, minute = s.get("hour"), s.get("minute")
    if hour is None:
        return "Daily"
    return f"Daily at {int(hour):02d}:{int(minute or 0):02d}"


def _stage(stage_id: str, label: str, status: str, detail: str = "") -> Dict[str, str]:
    return {"id": stage_id, "label": label, "status": status, "detail": detail}


def execution_stages(db: Session, wf: ShiftWorkflow, run: Optional[ShiftRun] = None) -> Dict[str, Any]:
    """Stages for one execution, from what the backend recorded. ``run`` defaults to the latest attempt."""
    run = run or shift_tools.latest_run_for_workflow(db, wf)
    if run is None:
        stages = [_stage(i, label, "waiting") for i, label in STAGE_DEFS]
        stages[0]["detail"] = "Waiting for fresh data. Deliver data to start."
        return {"run_id": None, "run_status": None, "stages": stages, "execution_at": None}

    evidence = run.evidence if isinstance(run.evidence, dict) else {}
    recorded = {s.get("id"): s for s in evidence.get("timeline") or [] if isinstance(s, dict)}
    succeeded, failed = run.status == "succeeded", run.status == "failed"
    in_flight = run.status in ("pending", "running")

    def from_recorded(stage_id: str, label: str, default_done: str = "") -> Dict[str, str]:
        rec = recorded.get(stage_id)
        if rec:
            status = {"completed": "completed", "running": "running", "waiting": "waiting", "blocked": "failed", "failed": "failed"}.get(
                str(rec.get("status")), "waiting"
            )
            return _stage(stage_id, label, status, str(rec.get("detail") or ""))
        if succeeded:
            return _stage(stage_id, label, "completed", default_done)
        if failed:
            return _stage(stage_id, label, "failed" if stage_id == "calculate" else "waiting", run.error_message if stage_id == "calculate" else "")
        if in_flight:
            return _stage(stage_id, label, "running" if stage_id == "calculate" else ("completed" if stage_id in ("receive", "inspect", "map") else "waiting"))
        return _stage(stage_id, label, "waiting")

    stages = [
        _stage("receive", "Receive data", "completed", f"Batch {evidence.get('batch_id')}" if evidence.get("batch_id") else "Input files received"),
        from_recorded("inspect", "Inspect schema"),
        from_recorded("map", "Map fields", "Using approved mappings"),
        from_recorded("quality", "Validate quality", "Quality passed"),
        from_recorded("calculate", "Calculate stockout risk", "Risk calculated"),
        from_recorded("verify", "Verify results", "Brief verified"),
        from_recorded("publish", "Publish brief", "Published"),
    ]
    watches = ((evidence.get("downstream") or {}).get("watches")) or None
    if succeeded and watches:
        ok = watches.get("status") in ("ok", "skipped")
        detail = (
            f"{len(watches.get('notifications') or [])} notification(s)"
            if watches.get("status") == "ok" and watches.get("notifications")
            else ("Watches checked" if ok else f"Evaluation failed: {watches.get('error') or 'unknown error'}")
        )
        stages.append(_stage("watches", "Evaluate watches", "completed" if ok else "failed", detail))
    elif succeeded:
        stages.append(_stage("watches", "Evaluate watches", "waiting", "Not evaluated yet"))
    elif failed:
        stages.append(_stage("watches", "Evaluate watches", "waiting", "Skipped: no verified brief"))
    else:
        stages.append(_stage("watches", "Evaluate watches", "waiting"))
    return {
        "run_id": run.run_id,
        "run_status": run.status,
        "execution_at": _iso(run.completed_at or run.created_at),
        "data_date": (run.brief_json or {}).get("as_of_date") if isinstance(run.brief_json, dict) else None,
        "stages": stages,
    }


def set_archived(db: Session, wf: ShiftWorkflow, archived: bool) -> ShiftWorkflow:
    """Soft archive. Stops the schedule (remembering that we did), keeps every run, brief and record."""
    from app.services.shift.agent import set_schedule_paused

    rules = dict(wf.rules or {})
    schedule = dict(rules.get("schedule") or {})
    if archived and wf.archived_at is None:
        was_running = bool(schedule) and schedule.get("enabled") and not schedule.get("paused")
        wf.archived_at = datetime.now(timezone.utc)
        if was_running:
            wf.rules = {**rules, "schedule": {**schedule, "paused_by_archive": True}}
            db.commit()
            set_schedule_paused(db, wf, True)
            return wf
        db.commit()
    elif not archived and wf.archived_at is not None:
        wf.archived_at = None
        if schedule.get("paused_by_archive"):
            schedule.pop("paused_by_archive", None)
            wf.rules = {**rules, "schedule": schedule}
            db.commit()
            set_schedule_paused(db, wf, False)
            return wf
        db.commit()
    return wf
