"""Watch evaluation and in-app notifications for Shift.

Rules (defined here, documented in docs/SHIFT_LLM.md and tested in tests/test_shift_reliability.py):

* A watch is "days of cover >= N for product P". It is evaluated exactly once per newly verified brief, in the
  same code path that publishes the brief (job completion), not by a timer and never by the browser.
* It notifies on a *crossing*: the last known state was below N and the new verified value is at least N.
  Staying above N, or staying below N, notifies nothing.
* Recurring: after it fires it is "triggered". When a later brief shows the product below N again the watch
  re-arms (status active) and notifies again on the next recovery. One notification per crossing.
* Missing sales, recorded zero sales, invalid stock or a product absent from the brief give no reliable cover
  value. The watch becomes "waiting" with the reason, keeps its last known state, and never notifies.
* A paused watch is not evaluated and creates no notification. Resuming re-baselines it against the latest
  verified brief without notifying, so an event that happened while paused is not announced later.
* Idempotent: a watch records ``last_evaluated_run_id`` and a notification's ``event_key`` is unique
  (watch x producing brief), so retries, duplicate deliveries and concurrent workers cannot repeat anything.
"""

from __future__ import annotations

import copy
import logging
import threading
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.shift import ShiftNotification, ShiftRun, ShiftWorkflow

logger = logging.getLogger(__name__)

_LOCKS: Dict[str, threading.Lock] = {}
_LOCKS_GUARD = threading.Lock()


def watch_lock(workflow_id: str) -> threading.Lock:
    """One in-process lock per workflow. The database unique key is the cross-process guarantee."""
    with _LOCKS_GUARD:
        lock = _LOCKS.get(workflow_id)
        if lock is None:
            lock = _LOCKS[workflow_id] = threading.Lock()
        return lock


def utcnow() -> str:
    return datetime.now(timezone.utc).isoformat()


def brief_link(workflow_id: str, run_id: str) -> str:
    return f"/tools/shift?workflow_id={workflow_id}&run_id={run_id}"


def _num(value: Any) -> Optional[float]:
    try:
        return None if value is None else float(value)
    except (TypeError, ValueError):
        return None


def _fmt(value: Optional[float]) -> str:
    return "unknown" if value is None else f"{value:.2f}".rstrip("0").rstrip(".")


def _row(brief: Dict[str, Any], product_id: str) -> Optional[Dict[str, Any]]:
    pid = str(product_id).upper()
    for row in (brief or {}).get("rows") or []:
        if str(row.get("product_id", "")).upper() == pid:
            return row
    return None


def reading(brief: Optional[Dict[str, Any]], product_id: str) -> Dict[str, Any]:
    """The cover value a brief gives for one product, or why it gives none."""
    row = _row(brief or {}, product_id)
    if row is None:
        return {"value": None, "reason": "not_in_brief"}
    days = _num(row.get("days_remaining"))
    if row.get("incomplete") or days is None:
        status = str(row.get("sales_status") or "incomplete")
        return {"value": None, "reason": {"missing": "missing_sales", "zero": "zero_sales", "invalid": "invalid_inputs"}.get(status, "incomplete")}
    return {"value": days, "reason": None}


_REASON_TEXT = {
    "not_in_brief": "the product is not in this brief",
    "missing_sales": "no sales were delivered for it (missing sales are not treated as zero demand)",
    "zero_sales": "zero units sold were recorded, so cover cannot be estimated reliably",
    "invalid_inputs": "its stock or sales values are invalid",
    "incomplete": "its inputs are incomplete",
}


def _state(value: Optional[float], threshold: float) -> Optional[str]:
    if value is None:
        return None
    return "at_or_above" if value >= threshold else "below"


def _previous_brief(db: Session, workflow: ShiftWorkflow, run: ShiftRun) -> Optional[ShiftRun]:
    evidence = run.evidence if isinstance(run.evidence, dict) else {}
    prev_id = evidence.get("previous_verified_run_id")
    if not prev_id or prev_id == run.run_id:
        return None
    prev = (
        db.query(ShiftRun)
        .filter(ShiftRun.run_id == prev_id, ShiftRun.workflow_id == workflow.workflow_id, ShiftRun.user_id == workflow.user_id)
        .first()
    )
    return prev if prev and prev.status == "succeeded" and prev.brief_json else None


def _brief_of(run: Optional[ShiftRun]) -> Dict[str, Any]:
    return run.brief_json if run is not None and isinstance(run.brief_json, dict) else {}


def baseline(watch: Dict[str, Any], run: Optional[ShiftRun]) -> None:
    """Record where a watch starts, from a verified brief, without notifying anyone."""
    if run is None:
        return
    threshold = float(watch.get("threshold_days") or 7)
    got = reading(_brief_of(run), watch.get("product_id", ""))
    watch["last_evaluated_at"] = utcnow()
    watch["last_evaluated_run_id"] = run.run_id
    watch["data_status"] = "ok" if got["value"] is not None else got["reason"]
    if got["value"] is not None:
        watch["last_value"] = got["value"]
        watch["state"] = _state(got["value"], threshold)
        watch["status"] = "active"
    else:
        watch["status"] = "waiting"
    watch["last_as_of_date"] = _brief_of(run).get("as_of_date")


def _message(product: str, previous: Optional[float], current: float, threshold: float) -> str:
    verb = "exceeding" if current > threshold else "reaching"
    before = f"from {_fmt(previous)} days " if previous is not None else ""
    return (
        f"Good news. {product} has recovered.\n\n"
        f"Stock cover increased {before}to {_fmt(current)} days, {verb} your {threshold:g}-day recovery threshold."
    )


def _post_notification(db: Session, workflow: ShiftWorkflow, watch: Dict[str, Any], run: ShiftRun, *, previous, current, threshold, prev_run) -> Optional[ShiftNotification]:
    product = str(watch.get("product_id", "")).upper()
    brief = _brief_of(run)
    row = ShiftNotification(
        notification_id=str(uuid.uuid4()),
        event_key=f"recovery:{workflow.workflow_id}:{watch.get('watch_id')}:{run.run_id}",
        user_id=workflow.user_id,
        workflow_id=workflow.workflow_id,
        watch_id=watch.get("watch_id"),
        run_id=run.run_id,
        kind="recovery",
        title=f"{product} has recovered",
        message=_message(product, previous, current, threshold),
        evidence={
            "product_id": product,
            "condition": "days_remaining_gte",
            "comparison": "at_least",
            "threshold_days": threshold,
            "previous_days": previous,
            "current_days": current,
            "run_id": run.run_id,
            "job_id": run.job_id,
            "previous_run_id": prev_run.run_id if prev_run else None,
            "as_of_date": brief.get("as_of_date"),
            "brief_url": brief_link(workflow.workflow_id, run.run_id),
            "watch_id": watch.get("watch_id"),
        },
    )
    try:
        with db.begin_nested():
            db.add(row)
            db.flush()
    except IntegrityError:
        return None  # already announced (retry, duplicate delivery or another worker)
    return row


def evaluate_after_brief(db: Session, workflow: ShiftWorkflow, run: ShiftRun) -> Dict[str, Any]:
    """Evaluate approved watches against ``run`` once. Safe to call any number of times."""
    with watch_lock(workflow.workflow_id):
        db.refresh(workflow)
        if run.status != "succeeded" or not run.brief_json:
            return {"status": "skipped", "reason": "run_not_verified", "notifications": []}
        if workflow.last_verified_run_id and workflow.last_verified_run_id != run.run_id:
            # A newer verified brief already holds the pointer; an older late run must not announce anything.
            return {"status": "skipped", "reason": "not_latest_verified", "notifications": []}
        rules = copy.deepcopy(workflow.rules or {})
        watches = list(rules.get("watches") or [])
        if not watches:
            return {"status": "ok", "evaluated": 0, "notifications": []}

        prev_run = _previous_brief(db, workflow, run)
        brief = _brief_of(run)
        posted: List[ShiftNotification] = []
        evaluated = 0
        for watch in watches:
            if watch.get("paused") or watch.get("status") == "paused":
                continue
            if watch.get("last_evaluated_run_id") == run.run_id:
                continue
            evaluated += 1
            threshold = float(watch.get("threshold_days") or 7)
            got = reading(brief, watch.get("product_id", ""))
            now = utcnow()
            watch["last_evaluated_at"] = now
            watch["last_evaluated_run_id"] = run.run_id
            watch["last_as_of_date"] = brief.get("as_of_date")
            if got["value"] is None:
                watch["data_status"] = got["reason"]
                watch["status"] = "waiting"
                continue
            current = got["value"]
            new_state = _state(current, threshold)
            prev_state, prev_value = watch.get("state"), _num(watch.get("last_value"))
            if prev_state not in ("below", "at_or_above"):
                # No history on the watch itself: use the exact predecessor brief.
                before = reading(_brief_of(prev_run), watch.get("product_id", "")) if prev_run else {"value": None}
                prev_value = before.get("value")
                prev_state = _state(prev_value, threshold)
            watch["data_status"] = "ok"
            watch["last_value"] = current
            watch["state"] = new_state
            if prev_state == "below" and new_state == "at_or_above":
                note = _post_notification(db, workflow, watch, run, previous=prev_value, current=current, threshold=threshold, prev_run=prev_run)
                watch["status"] = "triggered"
                watch["triggered_at"] = now
                watch["triggered_run_id"] = run.run_id
                watch["trigger_count"] = int(watch.get("trigger_count") or 0) + 1
                if note is not None:
                    posted.append(note)
            elif new_state == "below":
                if watch.get("status") == "triggered":
                    watch["rearmed_at"] = now
                    watch["rearm_count"] = int(watch.get("rearm_count") or 0) + 1
                watch["status"] = "active"
            elif watch.get("status") != "triggered":
                watch["status"] = "active"
        rules["watches"] = watches
        workflow.rules = rules
        db.commit()
        db.refresh(workflow)
        return {"status": "ok", "evaluated": evaluated, "notifications": [notification_view(n) for n in posted]}


# ----- controls -------------------------------------------------------------------------------------------------


def set_paused(db: Session, workflow: ShiftWorkflow, watch_id: str, paused: bool) -> Dict[str, Any]:
    """Pause or resume exactly one watch. Never touches the schedule or any other watch."""
    from app.services.shift import runs as shift_runs

    with watch_lock(workflow.workflow_id):
        db.refresh(workflow)
        rules = copy.deepcopy(workflow.rules or {})
        watches = list(rules.get("watches") or [])
        watch = next((w for w in watches if w.get("watch_id") == watch_id), None)
        if watch is None:
            raise ValueError("Watch not found")
        if bool(watch.get("paused")) != bool(paused):
            watch["paused"] = bool(paused)
            if paused:
                watch["status_before_pause"] = watch.get("status") if watch.get("status") != "paused" else "active"
                watch["status"] = "paused"
                watch["paused_at"] = utcnow()
            else:
                watch["status"] = "active"
                watch.pop("status_before_pause", None)
                watch["resumed_at"] = utcnow()
                # Do not announce anything that happened while paused: start again from the latest verified brief.
                baseline(watch, shift_runs.latest_verified(db, workflow))
        rules["watches"] = watches
        workflow.rules = rules
        db.commit()
        db.refresh(workflow)
        saved = next(w for w in (workflow.rules or {}).get("watches", []) if w.get("watch_id") == watch_id)
        return {"watch": watch_view(saved)}


def watch_view(watch: Dict[str, Any]) -> Dict[str, Any]:
    """The watch as the UI shows it: stored fields plus a plain-language state."""
    out = dict(watch)
    threshold = float(watch.get("threshold_days") or 7)
    product = str(watch.get("product_id", ""))
    value = _num(watch.get("last_value"))
    status = watch.get("status")
    if watch.get("paused") or status == "paused":
        label = f"Paused. Not checking {product}."
    elif status == "waiting":
        reason = _REASON_TEXT.get(str(watch.get("data_status")), "there is not enough data yet")
        label = f"Waiting for data: {reason}." if watch.get("last_evaluated_at") else f"Waiting for the next verified brief to check {product}."
    elif status == "triggered":
        label = f"Recovered: {product} reached {_fmt(value)} days (threshold {threshold:g}). Watching for the next dip."
    elif watch.get("state") == "below":
        label = f"Watching: {product} has {_fmt(value)} days of cover. You will be told when it reaches {threshold:g}+ days."
    elif watch.get("state") == "at_or_above":
        label = f"Watching: {product} has {_fmt(value)} days, already at or above {threshold:g}. You will be told when it recovers after a dip."
    else:
        label = f"Watching {product} for {threshold:g}+ days of cover. First check on the next verified brief."
    out["state_label"] = label
    out["current_days"] = value
    return out


# ----- notifications -------------------------------------------------------------------------------------------


def notification_view(row: ShiftNotification) -> Dict[str, Any]:
    ev = dict(row.evidence or {})
    return {
        "notification_id": row.notification_id,
        "kind": row.kind,
        "title": row.title,
        "message": row.message,
        "watch_id": row.watch_id,
        "run_id": row.run_id,
        "brief_run_id": row.run_id,
        "product_id": ev.get("product_id"),
        "previous": ev.get("previous_days"),
        "current": ev.get("current_days"),
        "threshold_days": ev.get("threshold_days"),
        "as_of_date": ev.get("as_of_date"),
        "brief_url": ev.get("brief_url") or brief_link(row.workflow_id, row.run_id),
        "evidence": ev,
        "read": row.read_at is not None,
        "created_at": _utc_iso(row.created_at),
    }


def _utc_iso(value) -> Optional[str]:
    """MySQL hands back naive UTC datetimes; label them so browsers do not read them as local time."""
    if value is None:
        return None
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc).isoformat()


def list_notifications(db: Session, workflow: ShiftWorkflow, *, limit: int = 50) -> List[Dict[str, Any]]:
    rows = (
        db.query(ShiftNotification)
        .filter(ShiftNotification.workflow_id == workflow.workflow_id, ShiftNotification.user_id == workflow.user_id)
        .order_by(ShiftNotification.id.desc())
        .limit(limit)
        .all()
    )
    return [notification_view(r) for r in rows]


def mark_read(db: Session, workflow: ShiftWorkflow, notification_ids: Optional[List[str]] = None) -> int:
    q = db.query(ShiftNotification).filter(
        ShiftNotification.workflow_id == workflow.workflow_id,
        ShiftNotification.user_id == workflow.user_id,
        ShiftNotification.read_at.is_(None),
    )
    if notification_ids:
        q = q.filter(ShiftNotification.notification_id.in_(notification_ids))
    now = datetime.now(timezone.utc)
    count = 0
    for row in q.all():
        row.read_at = now
        count += 1
    db.commit()
    return count
