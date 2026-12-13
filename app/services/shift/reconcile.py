"""Plan (and optionally apply) repairs for workflows hurt by the stale-snapshot publication defect.

Before the fix, a scheduled run whose job had succeeded could be recorded as a failed batch:
the run row ended up ``succeeded`` (a later read re-synced it) while the workflow still carried a
"Run failed" blocked attempt, a blocked delivery batch, a blocked timeline and no recovery notification.

``plan_workflow`` only reads. ``apply_plan`` performs exactly the actions in a plan, each of them idempotent,
and never touches a run's brief, a verified-brief pointer, usage records or a genuine failure.
"""

from __future__ import annotations

import copy
from datetime import datetime, timezone
from typing import Any, Dict, List

from sqlalchemy.orm import Session

from app.models.job import Job
from app.models.shift import ShiftRun, ShiftWorkflow

COMPLETED_TIMELINE = [
    ("inspect", "Inspect inputs", "Batch claimed"),
    ("map", "Map fields", "Using approved mappings"),
    ("quality", "Check quality", "Quality passed"),
    ("calculate", "Calculate risk", "Risk calculated"),
    ("verify", "Verify", "Brief verified"),
    ("publish", "Publish", "Published"),
]


def _completed_timeline() -> List[Dict[str, str]]:
    return [{"id": i, "label": label, "status": "completed", "detail": detail} for i, label, detail in COMPLETED_TIMELINE]


def plan_workflow(db: Session, wf: ShiftWorkflow) -> Dict[str, Any]:
    """Read-only. Returns ``{"workflow_id", "actions": [...], "consistent": bool}``."""
    actions: List[Dict[str, Any]] = []
    rules = wf.rules or {}
    runs = db.query(ShiftRun).filter(ShiftRun.workflow_id == wf.workflow_id).order_by(ShiftRun.id.asc()).all()
    by_id = {r.run_id: r for r in runs}

    # 1. A job finished successfully but its run was never recorded as such.
    for run in runs:
        if run.job_id and run.status in ("pending", "running", "failed"):
            job = db.query(Job).filter(Job.job_id == run.job_id).first()
            if job is not None and job.status == "succeeded":
                actions.append(
                    {"action": "sync_run_from_job", "run_id": run.run_id, "job_id": run.job_id, "why": f"job succeeded but run is {run.status}"}
                )

    # 2. A succeeded run is still described as a failed/blocked attempt.
    attempt = rules.get("last_blocked_attempt") or {}
    blamed = by_id.get(attempt.get("run_id")) if attempt.get("run_id") else None
    if blamed is not None and blamed.status == "succeeded" and attempt.get("kind") == "malformed_batch":
        actions.append(
            {
                "action": "clear_false_failure",
                "run_id": blamed.run_id,
                "batch_id": attempt.get("batch_id"),
                "why": f"run {blamed.run_id} succeeded (job {blamed.job_id}) but the workflow records it as '{attempt.get('reason')}'",
                "changes": [
                    "remove last_blocked_attempt",
                    "delivery.status blocked -> consumed",
                    "remove batch from schedule.blocked_batch_ids",
                    "schedule.claim_status -> published, clear last_error",
                    "last_schedule_timeline -> completed",
                    "stamp run.evidence (timeline, schedule_slot_id, batch_id, triggered_by)",
                ],
            }
        )

    # 3. Verified brief not yet evaluated against approved watches.
    latest = by_id.get(wf.last_verified_run_id) if wf.last_verified_run_id else None
    if latest is not None and latest.status == "succeeded":
        watches = [w for w in (rules.get("watches") or []) if not w.get("paused")]
        pending = [w for w in watches if w.get("last_evaluated_run_id") != latest.run_id]
        if pending:
            actions.append(
                {
                    "action": "evaluate_watches",
                    "run_id": latest.run_id,
                    "watch_ids": [w.get("watch_id") for w in pending],
                    "why": "approved watches were never evaluated against the latest verified brief",
                }
            )
    return {"workflow_id": wf.workflow_id, "actions": actions, "consistent": not actions}


def apply_plan(db: Session, wf: ShiftWorkflow, plan: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Apply a plan produced by ``plan_workflow``. Idempotent; returns what was done."""
    from app.services.shift import publication, tools as shift_tools

    done: List[Dict[str, Any]] = []
    for step in plan.get("actions", []):
        kind = step["action"]
        if kind == "sync_run_from_job":
            run = db.query(ShiftRun).filter(ShiftRun.run_id == step["run_id"]).first()
            if run is not None:
                shift_tools.sync_run_from_job(db, run, wf)
                done.append({**step, "result": run.status})
        elif kind == "clear_false_failure":
            run = db.query(ShiftRun).filter(ShiftRun.run_id == step["run_id"]).first()
            if run is None or run.status != "succeeded":
                continue
            rules = copy.deepcopy(wf.rules or {})
            attempt = rules.get("last_blocked_attempt") or {}
            if attempt.get("run_id") != run.run_id:
                continue  # already repaired or superseded
            schedule = dict(rules.get("schedule") or {})
            batch_id = step.get("batch_id")
            schedule["blocked_batch_ids"] = [b for b in schedule.get("blocked_batch_ids") or [] if b != batch_id]
            schedule["claim_status"] = "published"
            schedule["last_error"] = None
            if batch_id:
                schedule["last_batch_id"] = batch_id
            delivery = dict(rules.get("delivery") or {})
            if delivery.get("batch_id") == batch_id:
                delivery.update(status="consumed", blocked_reason=None, message="Batch published into a new verified brief.")
            timeline = _completed_timeline()
            evidence = dict(run.evidence or {})
            evidence.setdefault("timeline", timeline)
            evidence.setdefault("schedule_slot_id", attempt.get("slot_id"))
            evidence.setdefault("batch_id", batch_id)
            evidence.setdefault("triggered_by", "shift_scheduler")
            evidence["reconciled_at"] = datetime.now(timezone.utc).isoformat()
            run.evidence = evidence
            rules["schedule"] = schedule
            rules["delivery"] = delivery
            rules["last_schedule_timeline"] = timeline
            rules.pop("last_blocked_attempt", None)
            wf.rules = rules
            if wf.last_verified_run_id and wf.status == "stale":
                wf.status = "confirmed"
            db.commit()
            if batch_id:
                try:
                    shift_tools.mark_inbox_consumed(wf.user_id, wf.workflow_id, batch_id=batch_id)
                except Exception:
                    pass  # the batch directory may be gone; the database state is what the UI reads
            done.append({**step, "result": "repaired"})
        elif kind == "evaluate_watches":
            run = db.query(ShiftRun).filter(ShiftRun.run_id == step["run_id"]).first()
            if run is not None:
                outcome = publication.finalize_verified(db, wf, run)
                done.append({**step, "result": outcome.get("status"), "notifications": outcome.get("notifications")})
    return done
