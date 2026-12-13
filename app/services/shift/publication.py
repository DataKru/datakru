"""Settling and publishing a Shift run: one authoritative place for "did it succeed, and what follows".

Two production defects came from deciding too early or in the wrong place:

* A scheduler session held a database snapshot taken *before* its job ran. On MySQL (REPEATABLE READ) every
  later read in that transaction still saw the job as pending, so a job that had succeeded was recorded as a
  failed batch. ``settle_run`` always ends the snapshot first and re-reads the authoritative persisted state.
* Everything after the brief (watches, notifications) lived inside the scheduler's success branch, so one
  skipped branch meant no recovery notification. ``finalize_verified`` is idempotent and is called from job
  completion itself, so every newly verified brief is evaluated no matter which path published it. Its
  failures are recorded separately and never change the run.
"""

from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Any, Dict, Optional

from sqlalchemy.orm import Session

from app.models.shift import ShiftRun, ShiftWorkflow

logger = logging.getLogger(__name__)

TERMINAL = ("succeeded", "failed")


def end_snapshot(db: Session) -> None:
    """Finish the current transaction so the next read sees what other sessions committed meanwhile."""
    db.commit()


def settle_run(db: Session, run_id: str, user_id: int) -> Optional[ShiftRun]:
    """Re-read a run from the database (never from this session's stale snapshot) and sync it from its job."""
    from app.services.shift import tools as shift_tools

    end_snapshot(db)
    db.expire_all()
    run = shift_tools.get_run_for_user(db, run_id, user_id)
    if run is None:
        return None
    workflow = shift_tools.get_workflow_for_user(db, run.workflow_id, user_id)
    if workflow is not None and run.job_id:
        shift_tools.sync_run_from_job(db, run, workflow)
        end_snapshot(db)
        db.expire_all()
        run = shift_tools.get_run_for_user(db, run_id, user_id) or run
    return run


def finalize_verified(db: Session, workflow: ShiftWorkflow, run: ShiftRun) -> Dict[str, Any]:
    """Downstream work for a newly verified brief. Idempotent; never raises; never alters the run's status."""
    if run.status != "succeeded":
        return {"status": "skipped", "reason": "run_not_verified"}
    from app.services.shift import watches

    outcome: Dict[str, Any]
    try:
        result = watches.evaluate_after_brief(db, workflow, run)
        outcome = {
            "status": result.get("status", "ok"),
            "evaluated": result.get("evaluated", 0),
            "notifications": [n.get("notification_id") for n in result.get("notifications") or []],
        }
        if result.get("reason"):
            outcome["reason"] = result["reason"]
    except Exception as exc:  # reported separately: the verified brief stays verified
        logger.exception("Shift watch evaluation failed for run %s", run.run_id)
        try:
            db.rollback()
        except Exception:
            pass
        outcome = {"status": "failed", "error": f"{type(exc).__name__}: {exc}"[:300]}
    outcome["at"] = datetime.now(timezone.utc).isoformat()
    try:
        fresh = db.query(ShiftRun).filter(ShiftRun.run_id == run.run_id).first()
        if fresh is not None:
            evidence = dict(fresh.evidence or {})
            downstream = dict(evidence.get("downstream") or {})
            previous = downstream.get("watches") or {}
            # Keep the first successful evaluation's notification ids when a harmless repeat evaluates nothing.
            if previous.get("status") == "ok" and outcome.get("status") == "ok" and not outcome.get("notifications"):
                outcome["notifications"] = previous.get("notifications") or []
            downstream["watches"] = outcome
            evidence["downstream"] = downstream
            fresh.evidence = evidence
            db.commit()
    except Exception:
        logger.exception("Could not record downstream status for run %s", run.run_id)
        try:
            db.rollback()
        except Exception:
            pass
    return outcome
