"""Deterministic run selection for Shift.

Two facts are kept separate everywhere:

* the **latest verified brief** - ``ShiftWorkflow.last_verified_run_id`` is the single authoritative pointer;
* the **latest execution attempt** - the most recently *created* run, whatever its status.

Chronology is the run table's auto-increment ``id`` (insertion order). ``created_at`` only has one-second
resolution on some databases, so two runs created in the same second would otherwise tie; UUID ``run_id``
values are random and carry no ordering at all.
"""

from __future__ import annotations

from typing import List, Optional

from sqlalchemy.orm import Session

from app.models.shift import ShiftRun, ShiftWorkflow

# Newest first. ``id`` is monotonic per insert, ``created_at`` is only a human-readable label.
RUN_ORDER = (ShiftRun.id.desc(),)


def workflow_runs(db: Session, workflow: ShiftWorkflow):
    return db.query(ShiftRun).filter(
        ShiftRun.workflow_id == workflow.workflow_id, ShiftRun.user_id == workflow.user_id
    )


def latest_attempt(db: Session, workflow: ShiftWorkflow) -> Optional[ShiftRun]:
    """The most recently created run, whatever its state."""
    return workflow_runs(db, workflow).order_by(*RUN_ORDER).first()


def succeeded_runs(db: Session, workflow: ShiftWorkflow) -> List[ShiftRun]:
    """Verified runs, newest first."""
    return workflow_runs(db, workflow).filter(ShiftRun.status == "succeeded").order_by(*RUN_ORDER).all()


def latest_verified(db: Session, workflow: ShiftWorkflow) -> Optional[ShiftRun]:
    """The authoritative latest verified run.

    ``last_verified_run_id`` wins. Only for older rows that never recorded it (or whose pointer is dangling)
    fall back to the newest succeeded run, so those workflows stay readable.
    """
    run_id = workflow.last_verified_run_id
    if run_id:
        run = (
            workflow_runs(db, workflow)
            .filter(ShiftRun.run_id == run_id, ShiftRun.status == "succeeded")
            .first()
        )
        if run is not None:
            return run
    return workflow_runs(db, workflow).filter(
        ShiftRun.status == "succeeded", ShiftRun.brief_json.isnot(None)
    ).order_by(*RUN_ORDER).first()


def may_advance_verified(db: Session, workflow: Optional[ShiftWorkflow], run: ShiftRun) -> bool:
    """A run may become the latest verified brief only if no *newer* verified run already holds the pointer.

    Prevents a late-finishing older run from rolling the workflow back to an earlier brief."""
    if workflow is None:
        return False
    current_id = workflow.last_verified_run_id
    if not current_id or current_id == run.run_id:
        return True
    current = (
        db.query(ShiftRun)
        .filter(ShiftRun.run_id == current_id, ShiftRun.workflow_id == workflow.workflow_id)
        .first()
    )
    if current is None or current.status != "succeeded":
        return True
    return (current.id or 0) <= (run.id or 0)
