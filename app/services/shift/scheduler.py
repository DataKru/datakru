"""Persistent Shift schedule poller — smallest background trigger for continuous runs."""

from __future__ import annotations

import logging
import os
import threading
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional, Tuple
from zoneinfo import ZoneInfo

from sqlalchemy.orm import Session

from app.database import SessionLocal
from app.models.shift import ShiftWorkflow
from app.services.shift import tools as shift_tools

logger = logging.getLogger(__name__)

_poller_stop = threading.Event()
_poller_thread: Optional[threading.Thread] = None


def compute_next_run_at(
    *,
    schedule_type: str,
    interval_seconds: int,
    hour: int,
    minute: int,
    timezone_name: str,
    after: Optional[datetime] = None,
) -> str:
    now = after or datetime.now(timezone.utc)
    if schedule_type == "interval":
        nxt = now + timedelta(seconds=max(5, int(interval_seconds)))
        return nxt.astimezone(timezone.utc).isoformat()

    try:
        tz = ZoneInfo(timezone_name or "Asia/Kolkata")
    except Exception:
        tz = ZoneInfo("Asia/Kolkata")
    local_now = now.astimezone(tz)
    candidate = local_now.replace(hour=int(hour), minute=int(minute), second=0, microsecond=0)
    if candidate <= local_now:
        candidate = candidate + timedelta(days=1)
    return candidate.astimezone(timezone.utc).isoformat()


def schedule_int(schedule: Dict[str, Any], key: str, default: int) -> int:
    """Read an int schedule field without treating 0 (midnight, minute :00) as missing."""
    value = (schedule or {}).get(key)
    if value is None or value == "":
        return int(default)
    try:
        return int(value)
    except (TypeError, ValueError):
        return int(default)


def public_schedule(schedule: Optional[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    """Schedule view for clients: a paused/disabled schedule has no pending check."""
    if schedule is None:
        return None
    out = dict(schedule)
    if out.get("paused") or not out.get("enabled"):
        out["next_run_at"] = None
    return out


def _parse_iso(value: Optional[str]) -> Optional[datetime]:
    if not value:
        return None
    try:
        dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt
    except Exception:
        return None


def _slot_id(schedule: Dict[str, Any]) -> str:
    return str(schedule.get("next_run_at") or "")


def claim_due_workflows(db: Session, *, now: Optional[datetime] = None) -> List[Tuple[ShiftWorkflow, Dict[str, Any]]]:
    """Atomically claim due schedules. Same slot cannot be claimed twice."""
    now = now or datetime.now(timezone.utc)
    claimed: List[Tuple[ShiftWorkflow, Dict[str, Any]]] = []
    rows = (
        db.query(ShiftWorkflow)
        .filter(ShiftWorkflow.status.in_(("confirmed", "stale", "draft")))
        .order_by(ShiftWorkflow.updated_at.asc())
        .limit(200)
        .all()
    )
    for wf in rows:
        rules = dict(wf.rules or {})
        schedule = dict(rules.get("schedule") or {})
        if not schedule.get("enabled") or schedule.get("paused"):
            continue
        next_run = _parse_iso(schedule.get("next_run_at"))
        if not next_run or next_run > now:
            continue
        slot = _slot_id(schedule)
        if not slot:
            continue
        if schedule.get("last_slot_id") == slot and schedule.get("claim_status") == "published":
            # Already published for this slot — advance
            schedule["next_run_at"] = compute_next_run_at(
                schedule_type=schedule.get("schedule_type") or "interval",
                interval_seconds=int(schedule.get("interval_seconds") or 30),
                hour=schedule_int(schedule, "hour", 9),
                minute=schedule_int(schedule, "minute", 0),
                timezone_name=schedule.get("timezone") or "Asia/Kolkata",
                after=now,
            )
            rules["schedule"] = schedule
            wf.rules = rules
            continue
        if schedule.get("claim_status") == "running" and schedule.get("claimed_slot_id") == slot:
            claimed_until = _parse_iso(schedule.get("claimed_until"))
            if claimed_until and claimed_until > now:
                continue
        schedule["claim_status"] = "running"
        schedule["claimed_slot_id"] = slot
        schedule["claimed_until"] = (now + timedelta(minutes=10)).isoformat()
        schedule["last_run_at"] = now.isoformat()
        rules["schedule"] = schedule
        wf.rules = rules
        claimed.append((wf, schedule))
    if claimed:
        db.commit()
        for wf, _ in claimed:
            db.refresh(wf)
    else:
        db.commit()
    return claimed


def execute_scheduled_workflow(db: Session, workflow: ShiftWorkflow, schedule: Dict[str, Any]) -> Dict[str, Any]:
    """Run one scheduled slot. Deterministic by construction: executed inside ``llm.no_model_calls`` so a
    model can never be reached from here, and a ledger row records that this run made none."""
    from app.services.shift import llm, usage as shift_usage

    with llm.no_model_calls("scheduled_processing") as guard:
        result = _execute_scheduled_workflow(db, workflow, schedule)
    if (result or {}).get("status") != "skipped_duplicate":
        try:
            shift_usage.record_scheduled(db, workflow, guard, str((result or {}).get("status") or "unknown"))
        except Exception:  # accounting must never affect publication
            logger.exception("Shift scheduled-run usage record failed for %s", workflow.workflow_id)
    return result


def _execute_scheduled_workflow(db: Session, workflow: ShiftWorkflow, schedule: Dict[str, Any]) -> Dict[str, Any]:
    """Pick up inbox files if present, validate, run once for this slot, never double-publish."""
    user_id = workflow.user_id
    slot = schedule.get("claimed_slot_id") or _slot_id(schedule)
    rules = dict(workflow.rules or {})
    schedule = dict(rules.get("schedule") or schedule)

    if schedule.get("last_slot_id") == slot and schedule.get("claim_status") == "published":
        return {"status": "skipped_duplicate", "slot_id": slot}

    schedule = {**schedule, "require_fresh_inbox": True}
    discovery = shift_tools.discover_inbox_inputs(user_id, workflow.workflow_id, schedule)
    sales_path = discovery.get("sales_path") or workflow.sales_path
    inventory_path = discovery.get("inventory_path") or workflow.inventory_path
    blocked = discovery.get("blocked")
    batch_id = discovery.get("batch_id")
    if batch_id:
        schedule["claimed_batch_id"] = batch_id

    timeline = [
        {"id": "inspect", "label": "Inspect inputs", "status": "running", "detail": discovery.get("message") or ""},
        {"id": "map", "label": "Map fields", "status": "waiting", "detail": ""},
        {"id": "quality", "label": "Check quality", "status": "waiting", "detail": ""},
        {"id": "calculate", "label": "Calculate risk", "status": "waiting", "detail": ""},
        {"id": "verify", "label": "Verify", "status": "waiting", "detail": ""},
        {"id": "publish", "label": "Publish", "status": "waiting", "detail": ""},
    ]

    def _retry_delay_seconds(sched: Dict[str, Any]) -> int:
        if (sched.get("schedule_type") or "interval") == "interval":
            return max(5, int(sched.get("interval_seconds") or 30))
        return 300

    if blocked:
        timeline[0]["status"] = "blocked"
        timeline[0]["detail"] = blocked
        for step in timeline[1:]:
            step["status"] = "blocked"
            step["detail"] = "Waiting for valid inputs"
        # Missing delivery: bounded transient retries (do not burn a malformed-batch record).
        schedule["retry_count"] = int(schedule.get("retry_count") or 0) + 1
        schedule["last_error"] = blocked
        schedule["claim_status"] = "blocked"
        schedule["claimed_batch_id"] = None
        max_retries = int(schedule.get("max_retries") or 3)
        if schedule["retry_count"] >= max_retries:
            schedule["next_run_at"] = compute_next_run_at(
                schedule_type=schedule.get("schedule_type") or "interval",
                interval_seconds=int(schedule.get("interval_seconds") or 30),
                hour=schedule_int(schedule, "hour", 9),
                minute=schedule_int(schedule, "minute", 0),
                timezone_name=schedule.get("timezone") or "Asia/Kolkata",
            )
            schedule["retry_count"] = 0
            schedule["last_slot_id"] = slot
            schedule["claim_status"] = "exhausted"
        else:
            schedule["next_run_at"] = (
                datetime.now(timezone.utc) + timedelta(seconds=_retry_delay_seconds(schedule))
            ).isoformat()
        rules["schedule"] = schedule
        rules["last_schedule_timeline"] = timeline
        rules["last_blocked_attempt"] = {
            "at": datetime.now(timezone.utc).isoformat(),
            "slot_id": slot,
            "reason": blocked,
            "timeline": timeline,
            "verified_run_id": workflow.last_verified_run_id,
            "kind": "missing_delivery",
        }
        delivery = dict(rules.get("delivery") or {})
        if delivery:
            delivery["status"] = "blocked"
            delivery["blocked_reason"] = blocked
            delivery["message"] = blocked
            rules["delivery"] = delivery
        workflow.rules = rules
        workflow.status = "stale" if workflow.last_verified_run_id else workflow.status
        db.commit()
        return {
            "status": "blocked",
            "slot_id": slot,
            "blocked": blocked,
            "timeline": timeline,
            "verified_run_id": workflow.last_verified_run_id,
        }

    timeline[0]["status"] = "completed"
    timeline[1]["status"] = "completed"
    timeline[1]["detail"] = "Using approved mappings"
    timeline[2]["status"] = "running"
    delivery = dict(rules.get("delivery") or {})
    if delivery:
        delivery["status"] = "processing"
        delivery["batch_id"] = batch_id or delivery.get("batch_id")
        delivery["message"] = f"Scheduler is processing batch {batch_id or delivery.get('batch_id') or ''}.".strip()
        rules["delivery"] = delivery
        rules["schedule"] = schedule
        workflow.rules = rules
        db.commit()

    def _record_malformed(reason: str, *, run_id: Optional[str] = None) -> Dict[str, Any]:
        """Record a malformed batch once, then wait for a replacement batch."""
        nonlocal schedule, rules, delivery, timeline
        for step in timeline:
            if step["status"] == "waiting":
                step["status"] = "blocked"
        timeline[2]["status"] = "blocked"
        timeline[2]["detail"] = reason
        if batch_id:
            shift_tools.mark_batch_blocked(user_id, workflow.workflow_id, batch_id, reason)
            blocked_ids = list(schedule.get("blocked_batch_ids") or [])
            if batch_id not in blocked_ids:
                blocked_ids.append(batch_id)
            schedule["blocked_batch_ids"] = blocked_ids[-20:]
        schedule["claimed_batch_id"] = None
        schedule["last_error"] = reason
        schedule["claim_status"] = "blocked_malformed"
        schedule["retry_count"] = 0
        schedule["next_run_at"] = (
            datetime.now(timezone.utc) + timedelta(seconds=_retry_delay_seconds(schedule))
        ).isoformat()
        rules["schedule"] = schedule
        rules["last_schedule_timeline"] = timeline
        rules["last_blocked_attempt"] = {
            "at": datetime.now(timezone.utc).isoformat(),
            "slot_id": slot,
            "batch_id": batch_id,
            "reason": reason,
            "timeline": timeline,
            "verified_run_id": workflow.last_verified_run_id,
            "run_id": run_id,
            "kind": "malformed_batch",
        }
        if delivery:
            delivery["status"] = "blocked"
            delivery["batch_id"] = batch_id or delivery.get("batch_id")
            delivery["blocked_reason"] = reason
            delivery["message"] = reason
            rules["delivery"] = delivery
        workflow.rules = rules
        workflow.status = "stale" if workflow.last_verified_run_id else workflow.status
        db.commit()
        return {
            "status": "blocked",
            "slot_id": slot,
            "batch_id": batch_id,
            "blocked": reason,
            "timeline": timeline,
            "verified_run_id": workflow.last_verified_run_id,
        }

    def _in_progress(run) -> Dict[str, Any]:
        """The job has not reached a terminal state yet. That is not a failure: keep the claim short and re-check."""
        nonlocal schedule, rules
        db.refresh(workflow)
        rules = dict(workflow.rules or {})
        schedule = dict(rules.get("schedule") or schedule)
        schedule["claim_status"] = "running"
        schedule["claimed_slot_id"] = slot
        schedule["claimed_until"] = (datetime.now(timezone.utc) + timedelta(seconds=30)).isoformat()
        rules["schedule"] = schedule
        workflow.rules = rules
        db.commit()
        return {"status": "in_progress", "slot_id": slot, "batch_id": batch_id, "run_id": run.run_id, "job_id": run.job_id}

    def _publish(run) -> Dict[str, Any]:
        """Record a verified, published run. Idempotent: safe to repeat for the same slot."""
        nonlocal schedule, rules, delivery
        db.refresh(run)
        db.refresh(workflow)
        rules = dict(workflow.rules or {})
        schedule = dict(rules.get("schedule") or schedule)
        delivery = dict(rules.get("delivery") or {})
        for i, detail in enumerate(("Quality passed", "Risk calculated", "Brief verified", "Published")):
            timeline[i + 2]["status"] = "completed"
            timeline[i + 2]["detail"] = detail
        schedule["retry_count"] = 0
        schedule["last_error"] = None
        schedule["last_slot_id"] = slot
        schedule["claim_status"] = "published"
        schedule["claimed_batch_id"] = None
        schedule["last_batch_id"] = batch_id
        schedule["next_run_at"] = compute_next_run_at(
            schedule_type=schedule.get("schedule_type") or "interval",
            interval_seconds=int(schedule.get("interval_seconds") or 30),
            hour=schedule_int(schedule, "hour", 9),
            minute=schedule_int(schedule, "minute", 0),
            timezone_name=schedule.get("timezone") or "Asia/Kolkata",
        )
        evidence = dict(run.evidence or {})
        evidence["timeline"] = timeline
        evidence["schedule_slot_id"] = slot
        evidence["triggered_by"] = "shift_scheduler"
        evidence["batch_id"] = batch_id
        run.evidence = evidence
        if batch_id:
            shift_tools.mark_inbox_consumed(user_id, workflow.workflow_id, batch_id=batch_id)
        elif discovery.get("consumed"):
            shift_tools.mark_inbox_consumed(user_id, workflow.workflow_id, discovery.get("consumed") or [])
        if delivery:
            delivery["status"] = "consumed"
            delivery["batch_id"] = batch_id or delivery.get("batch_id")
            delivery["message"] = "Batch published into a new verified brief."
            delivery["blocked_reason"] = None
            rules["delivery"] = delivery
        rules.pop("last_blocked_attempt", None)
        rules["schedule"] = schedule
        rules["last_schedule_timeline"] = timeline
        workflow.rules = rules
        db.commit()
        # Watches and notifications run after the brief is safely published and are reported separately.
        downstream = publication.finalize_verified(db, workflow, run)
        db.refresh(workflow)
        return {
            "status": run.status,
            "slot_id": slot,
            "batch_id": batch_id,
            "run_id": run.run_id,
            "job_id": run.job_id,
            "timeline": timeline,
            "sales_path": sales_path,
            "inventory_path": inventory_path,
            "triggered_by": "shift_scheduler",
            "downstream": downstream,
        }

    from app.services.shift import publication

    # A run left active by an earlier attempt of this slot is settled first instead of tripping the
    # "run already in progress" guard and being recorded as a bad batch.
    run = None
    active = shift_tools.active_run_for(db, workflow)
    if active is not None:
        run = publication.settle_run(db, active.run_id, user_id)
        if run is not None and run.status not in publication.TERMINAL:
            return _in_progress(run)
    if run is None:
        try:
            run, _job = shift_tools.build_and_run_stockout(
                db,
                user_id,
                workflow,
                sales_path=sales_path,
                inventory_path=inventory_path,
                run_async=False,
                triggered_by="shift_scheduler",
            )
        except ValueError as exc:
            return _record_malformed(str(exc))
        # The job ran in another session: read its outcome from the database, not from this snapshot.
        run = publication.settle_run(db, run.run_id, user_id) or run

    db.refresh(workflow)
    if run.status == "succeeded":
        return _publish(run)
    if run.status == "failed":
        # A genuine failure of the calculation: keep the failure visible and wait for a replacement batch.
        return _record_malformed(run.error_message or "Run failed", run_id=run.run_id)
    return _in_progress(run)


def poll_once() -> Dict[str, Any]:
    db = SessionLocal()
    try:
        claimed = claim_due_workflows(db)
        results = []
        for wf, schedule in claimed:
            try:
                results.append(
                    {
                        "workflow_id": wf.workflow_id,
                        **execute_scheduled_workflow(db, wf, schedule),
                    }
                )
            except Exception as exc:
                logger.exception("Scheduled Shift run failed for %s", wf.workflow_id)
                results.append({"workflow_id": wf.workflow_id, "status": "error", "error": str(exc)})
        return {"claimed": len(claimed), "results": results}
    finally:
        db.close()


def _poll_loop() -> None:
    interval = float(os.getenv("SHIFT_SCHEDULER_POLL_SECONDS", "5"))
    logger.info("Shift scheduler poller started (every %ss)", interval)
    while not _poller_stop.wait(interval):
        try:
            summary = poll_once()
            if summary.get("claimed"):
                logger.info("Shift scheduler claimed=%s results=%s", summary.get("claimed"), summary.get("results"))
        except Exception:
            logger.exception("Shift scheduler poll failed")


def start_shift_scheduler() -> None:
    global _poller_thread
    if os.getenv("SHIFT_SCHEDULER_DISABLED", "").lower() in ("1", "true", "yes"):
        logger.info("Shift scheduler disabled via SHIFT_SCHEDULER_DISABLED")
        return
    if _poller_thread and _poller_thread.is_alive():
        return
    _poller_stop.clear()
    _poller_thread = threading.Thread(target=_poll_loop, name="shift-scheduler", daemon=True)
    _poller_thread.start()


def stop_shift_scheduler() -> None:
    _poller_stop.set()
