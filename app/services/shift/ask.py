"""Ask Shift — bounded tools for brief follow-ups and cover watches."""

from __future__ import annotations

import json
import logging
import math
import os
import re
import threading
import uuid
from datetime import datetime, timezone
from decimal import Decimal, ROUND_HALF_UP
from fractions import Fraction
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from sqlalchemy.orm import Session

from app.models.shift import ShiftRun, ShiftWorkflow
from app.services.shift import tools as shift_tools

logger = logging.getLogger(__name__)

BOUNDED_ASK_TOOLS = (
    "compare_product_across_briefs",
    "compute_extra_units_for_cover",
    "create_cover_watch",
    "list_watches",
    "get_brief_summary",
)


def _utcnow() -> str:
    return datetime.now(timezone.utc).isoformat()


def _runs_succeeded(db: Session, workflow: ShiftWorkflow) -> List[ShiftRun]:
    return (
        db.query(ShiftRun)
        .filter(
            ShiftRun.workflow_id == workflow.workflow_id,
            ShiftRun.user_id == workflow.user_id,
            ShiftRun.status == "succeeded",
        )
        .order_by(ShiftRun.created_at.desc(), ShiftRun.id.desc())
        .all()
    )


def _row_for(brief: Dict[str, Any], product_id: str) -> Optional[Dict[str, Any]]:
    pid = product_id.upper()
    for row in brief.get("rows") or []:
        if str(row.get("product_id", "")).upper() == pid:
            return row
    return None


def _verified_run_for_ask(
    db: Session,
    user_id: int,
    workflow: ShiftWorkflow,
    run_id: Optional[str],
) -> ShiftRun:
    """Resolve a verified brief run owned by this user/workflow."""
    run: Optional[ShiftRun] = None
    if run_id:
        run = shift_tools.get_run_for_user(db, run_id, user_id)
    elif workflow.last_verified_run_id:
        run = shift_tools.get_run_for_user(db, workflow.last_verified_run_id, user_id)
    else:
        succeeded = _runs_succeeded(db, workflow)
        run = succeeded[0] if succeeded else None
    if (
        not run
        or run.workflow_id != workflow.workflow_id
        or run.user_id != user_id
        or run.status != "succeeded"
        or not run.brief_json
    ):
        raise ValueError("Verified brief not found for this workflow")
    return run


def _previous_verified_run(db: Session, workflow: ShiftWorkflow, run: ShiftRun) -> Optional[ShiftRun]:
    evidence = run.evidence if isinstance(run.evidence, dict) else {}
    prev_id = evidence.get("previous_verified_run_id")
    if not prev_id or prev_id == run.run_id:
        return None
    prev = shift_tools.get_run_for_user(db, prev_id, workflow.user_id)
    if (
        not prev
        or prev.workflow_id != workflow.workflow_id
        or prev.status != "succeeded"
        or not prev.brief_json
    ):
        return None
    return prev


_WATCH_LOCKS: Dict[str, threading.Lock] = {}
_WATCH_LOCKS_GUARD = threading.Lock()


def _watch_lock(workflow_id: str) -> threading.Lock:
    with _WATCH_LOCKS_GUARD:
        lock = _WATCH_LOCKS.get(workflow_id)
        if lock is None:
            lock = _WATCH_LOCKS[workflow_id] = threading.Lock()
        return lock


def _brief_link(workflow_id: str, run_id: str) -> str:
    return f"/tools/shift?workflow_id={workflow_id}&run_id={run_id}"


def _annotate_answer(answer: str, *, as_of_date: Optional[str], workflow_id: str, run_id: str) -> str:
    parts = [answer.rstrip()]
    if as_of_date:
        parts.append(f"Data date: {as_of_date}.")
    parts.append(f"Brief: {_brief_link(workflow_id, run_id)}")
    return " ".join(parts)


def compare_product_across_briefs(
    db: Session,
    user_id: int,
    workflow: ShiftWorkflow,
    *,
    product_id: str,
    run_id: Optional[str] = None,
) -> Dict[str, Any]:
    current_run = _verified_run_for_ask(db, user_id, workflow, run_id)
    previous_run = _previous_verified_run(db, workflow, current_run)
    if not previous_run:
        current_brief = shift_tools.get_brief(db, user_id, workflow, run_id=current_run.run_id)
        row = _row_for(current_brief, product_id)
        as_of = current_brief.get("as_of_date")
        if row and row.get("days_remaining") is not None:
            now_line = (
                f"On {as_of}, {product_id} has {row.get('days_remaining')} days of cover "
                f"(stock {row.get('stock_on_hand')}, selling about {row.get('sales_rate')} units/day)."
            )
        else:
            now_line = f"On {as_of}, {product_id} is in this brief."
        answer = (
            "This is your first verified brief, so it sets the baseline and there is nothing earlier to compare yet. "
            f"{now_line} "
            f"Once the next delivery is published, ask why {product_id} changed. "
            f"For now you can ask how many extra units {product_id} needs for 14 days of cover, "
            f"or ask Shift to tell you when {product_id} is back above its threshold."
        )
        answer = _annotate_answer(answer, as_of_date=as_of, workflow_id=workflow.workflow_id, run_id=current_run.run_id)
        return {
            "tool": "compare_product_across_briefs",
            "status": "baseline",
            "product_id": product_id,
            "answer": answer,
            "as_of_date": as_of,
            "brief_url": _brief_link(workflow.workflow_id, current_run.run_id),
            "evidence": {
                "current_run_id": current_run.run_id,
                "previous_run_id": None,
                "baseline": True,
            },
        }
    current = shift_tools.get_brief(db, user_id, workflow, run_id=current_run.run_id)
    previous = shift_tools.get_brief(db, user_id, workflow, run_id=previous_run.run_id)
    cur = _row_for(current, product_id)
    prev = _row_for(previous, product_id)
    if not cur or not prev:
        return {
            "tool": "compare_product_across_briefs",
            "status": "insufficient_data",
            "product_id": product_id,
            "answer": f"{product_id} is missing from one of the last two verified briefs.",
            "evidence": {
                "current_run_id": current.get("run_id"),
                "previous_run_id": previous.get("run_id"),
                "current_row": cur,
                "previous_row": prev,
            },
        }
    newly = product_id.upper() in {p.upper() for p in ((current.get("diff") or {}).get("newly_at_risk") or [])}
    answer = (
        f"{product_id} moved from {prev.get('days_remaining')} days of cover "
        f"(stock {prev.get('stock_on_hand')}, sales rate {prev.get('sales_rate')} units/day on {previous.get('as_of_date')}) "
        f"to {cur.get('days_remaining')} days "
        f"(stock {cur.get('stock_on_hand')}, sales rate {cur.get('sales_rate')} units/day on {current.get('as_of_date')})."
    )
    if newly:
        answer += f" Shift marked {product_id} newly at risk because cover fell below the {workflow.risk_days}-day threshold."
    answer = _annotate_answer(
        answer,
        as_of_date=current.get("as_of_date"),
        workflow_id=workflow.workflow_id,
        run_id=current_run.run_id,
    )
    return {
        "tool": "compare_product_across_briefs",
        "status": "ok",
        "product_id": product_id,
        "answer": answer,
        "as_of_date": current.get("as_of_date"),
        "brief_url": _brief_link(workflow.workflow_id, current_run.run_id),
        "evidence": {
            "current_run_id": current.get("run_id"),
            "previous_run_id": previous.get("run_id"),
            "current": {
                "as_of_date": current.get("as_of_date"),
                "stock_on_hand": cur.get("stock_on_hand"),
                "sales_rate": cur.get("sales_rate"),
                "days_remaining": cur.get("days_remaining"),
                "at_risk": cur.get("at_risk"),
            },
            "previous": {
                "as_of_date": previous.get("as_of_date"),
                "stock_on_hand": prev.get("stock_on_hand"),
                "sales_rate": prev.get("sales_rate"),
                "days_remaining": prev.get("days_remaining"),
                "at_risk": prev.get("at_risk"),
            },
            "diff": current.get("diff"),
            "brief_url": _brief_link(workflow.workflow_id, current_run.run_id),
        },
    }


def extra_units_for_cover(
    *,
    stock_on_hand: float,
    units_sold_in_window: float,
    lookback_days: float,
    target_days: float,
) -> Tuple[int, float]:
    """Exact restock math: target = sales_total * target_days / lookback, then ceil once.

    Returns (extra_whole_units, units_needed). Whole-unit boundaries stay exact so
    8 sold / 7 days × 14 target with stock 10 yields 6, not 7.
    """
    if lookback_days <= 0:
        raise ValueError("lookback_days must be positive")
    needed = Fraction(units_sold_in_window) * Fraction(target_days) / Fraction(lookback_days)
    shortfall = needed - Fraction(stock_on_hand)
    if shortfall <= 0:
        return 0, float(needed)
    # math.ceil on Fraction rounds toward +inf; exact integers stay exact.
    return int(math.ceil(shortfall)), float(needed)


def _load_saved_brief_rows(evidence: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Recover product rows from a run's saved brief artifact or CSV when present."""
    for key in ("brief_artifact", "brief_json_path"):
        rel = evidence.get(key)
        if not rel:
            continue
        path = Path(rel)
        if not path.is_absolute():
            path = Path.cwd() / path
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
        except OSError:
            continue
        rows = payload.get("rows") if isinstance(payload, dict) else None
        if isinstance(rows, list):
            return rows
    csv_rel = evidence.get("brief_csv")
    if csv_rel:
        path = Path(csv_rel)
        if not path.is_absolute():
            path = Path.cwd() / path
        try:
            import csv

            with path.open(encoding="utf-8") as fh:
                return list(csv.DictReader(fh))
        except OSError:
            pass
    return []


def _resolve_sales_inputs(
    *,
    row: Dict[str, Any],
    brief: Dict[str, Any],
    run: ShiftRun,
) -> Tuple[Optional[float], Optional[float], str, Dict[str, Any]]:
    """Resolve (units_sold, lookback_days, precision, meta) for restock math.

    Prefers original window totals. Falls back to recoverable evidence, then the
    rounded display rate (labeled estimate).
    """
    lookback = brief.get("lookback_days") or (run.brief_json or {}).get("lookback_days")
    try:
        lookback_f = float(lookback) if lookback is not None else None
    except (TypeError, ValueError):
        lookback_f = None

    meta: Dict[str, Any] = {"lookback_days": lookback_f}

    raw_units = row.get("units_sold_in_window")
    if raw_units is not None and lookback_f and lookback_f > 0:
        try:
            units = float(raw_units)
        except (TypeError, ValueError):
            units = None
        if units is not None and units > 0:
            meta["source"] = "brief_row"
            return units, lookback_f, "exact", meta

    evidence = run.evidence if isinstance(run.evidence, dict) else {}
    for saved in _load_saved_brief_rows(evidence):
        if str(saved.get("product_id", "")).upper() != str(row.get("product_id", "")).upper():
            continue
        saved_units = saved.get("units_sold_in_window")
        if saved_units is None:
            continue
        try:
            units = float(saved_units)
        except (TypeError, ValueError):
            continue
        if units > 0 and lookback_f and lookback_f > 0:
            meta["source"] = "saved_brief_artifact"
            return units, lookback_f, "exact", meta

    # Historical briefs: recover units from stock ÷ days_remaining × lookback.
    # days_remaining was computed at full precision then rounded for display.
    stock = row.get("stock_on_hand")
    days = row.get("days_remaining")
    if (
        stock is not None
        and days not in (None, 0)
        and lookback_f
        and lookback_f > 0
    ):
        try:
            recovered = (float(stock) / float(days)) * lookback_f
        except (TypeError, ValueError, ZeroDivisionError):
            recovered = None
        if recovered is not None and recovered > 0:
            # Snap near-integers produced by rounded cover (e.g. 8.0000002 → 8).
            nearest = Decimal(str(recovered)).quantize(Decimal("1"), rounding=ROUND_HALF_UP)
            if abs(recovered - float(nearest)) < 1e-6:
                units = float(nearest)
            else:
                units = recovered
            meta["source"] = "recovered_from_cover"
            meta["recovered_units_sold_in_window"] = units
            return units, lookback_f, "exact", meta

    rate = row.get("sales_rate")
    if rate not in (None, 0) and lookback_f and lookback_f > 0:
        try:
            rate_f = float(rate)
        except (TypeError, ValueError):
            rate_f = None
        if rate_f and rate_f > 0:
            units = rate_f * lookback_f
            meta["source"] = "rounded_sales_rate"
            return units, lookback_f, "estimate", meta

    return None, lookback_f, "missing", meta


def compute_extra_units_for_cover(
    db: Session,
    user_id: int,
    workflow: ShiftWorkflow,
    *,
    product_id: str,
    target_days: float = 14,
    run_id: Optional[str] = None,
) -> Dict[str, Any]:
    verified = _verified_run_for_ask(db, user_id, workflow, run_id)
    brief = shift_tools.get_brief(db, user_id, workflow, run_id=verified.run_id)
    row = _row_for(brief, product_id)
    if not row:
        return {
            "tool": "compute_extra_units_for_cover",
            "status": "insufficient_data",
            "product_id": product_id,
            "answer": f"{product_id} is not in the verified brief.",
            "evidence": {"run_id": brief.get("run_id"), "as_of_date": brief.get("as_of_date")},
        }
    if row.get("incomplete") or row.get("sales_rate") in (None, 0) or row.get("stock_on_hand") is None:
        reason = "missing sales" if row.get("sales_status") == "missing" else (
            "recorded zero sales" if row.get("sales_status") == "zero" else "incomplete inputs"
        )
        return {
            "tool": "compute_extra_units_for_cover",
            "status": "insufficient_data",
            "product_id": product_id,
            "answer": f"Cannot compute extra units for {product_id}: {reason}.",
            "evidence": {"run_id": brief.get("run_id"), "as_of_date": brief.get("as_of_date"), "row": row},
        }

    units_sold, lookback_days, precision, input_meta = _resolve_sales_inputs(
        row=row, brief=brief, run=verified
    )
    if units_sold is None or not lookback_days:
        return {
            "tool": "compute_extra_units_for_cover",
            "status": "insufficient_data",
            "product_id": product_id,
            "answer": f"Cannot compute extra units for {product_id}: sales inputs are incomplete.",
            "evidence": {
                "run_id": brief.get("run_id"),
                "as_of_date": brief.get("as_of_date"),
                "row": row,
                "input_meta": input_meta,
            },
        }

    stock = float(row["stock_on_hand"])
    display_rate = float(row["sales_rate"])
    extra, needed = extra_units_for_cover(
        stock_on_hand=stock,
        units_sold_in_window=units_sold,
        lookback_days=lookback_days,
        target_days=float(target_days),
    )
    estimate_note = " Estimate — original sales total was not stored on this brief." if precision == "estimate" else ""
    answer = (
        f"{product_id} has stock {stock:g} and sales rate {display_rate:g} units/day "
        f"({row.get('days_remaining')} days of cover; {units_sold:g} sold over {lookback_days:g} days). "
        f"To reach {float(target_days):g} days of cover needs {needed:g} units on hand, "
        f"so {extra} extra whole unit{'s' if extra != 1 else ''}.{estimate_note}"
    )
    answer = _annotate_answer(
        answer,
        as_of_date=brief.get("as_of_date"),
        workflow_id=workflow.workflow_id,
        run_id=verified.run_id,
    )
    return {
        "tool": "compute_extra_units_for_cover",
        "status": "ok" if precision == "exact" else "estimate",
        "product_id": product_id,
        "answer": answer,
        "extra_units": extra,
        "precision": precision,
        "as_of_date": brief.get("as_of_date"),
        "brief_url": _brief_link(workflow.workflow_id, verified.run_id),
        "evidence": {
            "run_id": brief.get("run_id"),
            "as_of_date": brief.get("as_of_date"),
            "brief_url": _brief_link(workflow.workflow_id, verified.run_id),
            "stock_on_hand": stock,
            "sales_rate": display_rate,
            "units_sold_in_window": units_sold,
            "lookback_days": lookback_days,
            "days_remaining": row.get("days_remaining"),
            "target_days": float(target_days),
            "units_needed": needed,
            "extra_units": extra,
            "precision": precision,
            "input_meta": input_meta,
        },
    }


def create_cover_watch(
    db: Session,
    workflow: ShiftWorkflow,
    *,
    product_id: str,
    threshold_days: float = 7,
    approved: bool = False,
) -> Dict[str, Any]:
    product_id = product_id.upper()
    proposal = {
        "product_id": product_id,
        "condition": "days_remaining_gte",
        "threshold_days": float(threshold_days),
        "summary": f"Notify when {product_id} reaches {threshold_days:g}+ days of cover.",
    }
    if not approved:
        for w in (workflow.rules or {}).get("watches") or []:
            if (
                str(w.get("product_id", "")).upper() == product_id
                and w.get("condition", "days_remaining_gte") == "days_remaining_gte"
                and abs(float(w.get("threshold_days") or 0) - float(threshold_days)) < 1e-9
                and w.get("status") in ("active", "waiting", "paused")
            ):
                return {
                    "tool": "create_cover_watch",
                    "status": "ok",
                    "already_exists": True,
                    "answer": f"Already watching {product_id} for ≥ {threshold_days:g} days of cover. Nothing to approve.",
                    "watch": w,
                }
        return {
            "tool": "create_cover_watch",
            "status": "needs_approval",
            "answer": (
                f"Proposed watch: {proposal['summary']} "
                "Approve to save it. Shift will evaluate after each new verified brief."
            ),
            "proposal": proposal,
        }
    # Approving the same proposal twice (double-click, retry, second tab) must not
    # create a second watch. Serialize per workflow and re-read the stored rules.
    with _watch_lock(workflow.workflow_id):
        db.refresh(workflow)
        rules = dict(workflow.rules or {})
        watches = list(rules.get("watches") or [])
        existing = next(
            (
                w
                for w in watches
                if str(w.get("product_id", "")).upper() == product_id
                and w.get("condition", "days_remaining_gte") == "days_remaining_gte"
                and abs(float(w.get("threshold_days") or 0) - float(threshold_days)) < 1e-9
                and w.get("status") in ("active", "waiting", "paused")
            ),
            None,
        )
        if existing:
            return {
                "tool": "create_cover_watch",
                "status": "ok",
                "already_exists": True,
                "answer": f"Already watching {product_id} for ≥ {threshold_days:g} days of cover.",
                "watch": existing,
            }
        watch_id = str(uuid.uuid4())
        watch = {
            "watch_id": watch_id,
            "product_id": product_id,
            "condition": "days_remaining_gte",
            "threshold_days": float(threshold_days),
            "status": "active",
            "created_at": _utcnow(),
            "triggered_at": None,
            "triggered_run_id": None,
            "paused": False,
        }
        watches.append(watch)
        rules["watches"] = watches
        workflow.rules = rules
        db.commit()
        db.refresh(workflow)
    return {
        "tool": "create_cover_watch",
        "status": "ok",
        "answer": f"Watch saved for {product_id} ≥ {threshold_days:g} days of cover.",
        "watch": watch,
    }


def list_watches(workflow: ShiftWorkflow) -> Dict[str, Any]:
    rules = workflow.rules or {}
    watches = list(rules.get("watches") or [])
    notes = list(rules.get("notifications") or [])
    return {
        "tool": "list_watches",
        "status": "ok",
        "watches": watches,
        "notifications": notes,
        "answer": f"{sum(1 for w in watches if w.get('status') == 'active' and not w.get('paused'))} active watches, "
        f"{sum(1 for w in watches if w.get('status') == 'triggered')} triggered.",
    }


def set_watch_paused(db: Session, workflow: ShiftWorkflow, watch_id: str, paused: bool) -> Dict[str, Any]:
    rules = dict(workflow.rules or {})
    watches = list(rules.get("watches") or [])
    found = None
    for watch in watches:
        if watch.get("watch_id") == watch_id:
            watch["paused"] = paused
            if paused and watch.get("status") == "active":
                watch["status"] = "paused"
            elif not paused and watch.get("status") == "paused":
                watch["status"] = "active"
            found = watch
            break
    if not found:
        raise ValueError("Watch not found")
    rules["watches"] = watches
    workflow.rules = rules
    db.commit()
    db.refresh(workflow)
    return {"watch": found}


def evaluate_watches_after_brief(db: Session, workflow: ShiftWorkflow, run: ShiftRun) -> List[Dict[str, Any]]:
    """Evaluate active watches against a new verified brief. One notification per watch×run."""
    with _watch_lock(workflow.workflow_id):
        db.refresh(workflow)
        return _evaluate_watches_locked(db, workflow, run)


def _evaluate_watches_locked(db: Session, workflow: ShiftWorkflow, run: ShiftRun) -> List[Dict[str, Any]]:
    if run.status != "succeeded" or not run.brief_json:
        return []
    rules = dict(workflow.rules or {})
    watches = list(rules.get("watches") or [])
    notifications = list(rules.get("notifications") or [])
    existing_keys = {(n.get("watch_id"), n.get("run_id")) for n in notifications}
    # Identical recoveries from duplicate watches (older data) still alert once.
    existing_events = {
        (str(n.get("product_id", "")).upper(), n.get("run_id"), float(n.get("threshold_days") or 0))
        for n in notifications
    }
    brief = run.brief_json if isinstance(run.brief_json, dict) else {}
    rows = brief.get("rows") or []
    posted: List[Dict[str, Any]] = []

    # Exact predecessor recorded when this brief was published — never infer from created_at.
    prev_run = _previous_verified_run(db, workflow, run)
    prev_brief = prev_run.brief_json if prev_run and isinstance(prev_run.brief_json, dict) else {}

    changed = False
    for watch in watches:
        if watch.get("paused") or watch.get("status") not in ("active", "waiting"):
            continue
        if (watch.get("watch_id"), run.run_id) in existing_keys:
            continue
        pid = str(watch.get("product_id", "")).upper()
        row = next((r for r in rows if str(r.get("product_id", "")).upper() == pid), None)
        if not row or row.get("incomplete") or row.get("days_remaining") is None:
            watch["status"] = "waiting"
            changed = True
            continue
        current = float(row["days_remaining"])
        threshold = float(watch.get("threshold_days") or 7)
        prev_row = next(
            (r for r in (prev_brief.get("rows") or []) if str(r.get("product_id", "")).upper() == pid),
            None,
        )
        previous = prev_row.get("days_remaining") if prev_row else None
        # Require a verifiable previous value so same-second / missing baselines stay waiting.
        if previous is None:
            watch["status"] = "waiting"
            changed = True
            continue
        try:
            previous_f = float(previous)
        except (TypeError, ValueError):
            watch["status"] = "waiting"
            changed = True
            continue
        crossed = current >= threshold and previous_f < threshold
        if not crossed:
            watch["status"] = "active"
            changed = True
            continue
        event_key = (pid, run.run_id, float(threshold))
        if event_key in existing_events:
            # Another watch already announced this exact recovery.
            watch["status"] = "triggered"
            watch["triggered_run_id"] = run.run_id
            changed = True
            continue
        existing_events.add(event_key)
        note = {
            "notification_id": str(uuid.uuid4()),
            "watch_id": watch.get("watch_id"),
            "run_id": run.run_id,
            "product_id": pid,
            "message": (
                f"{pid} reached {current} days of cover (threshold {threshold:g}). "
                f"Previously {previous_f}."
            ),
            "previous": previous_f,
            "current": current,
            "threshold_days": threshold,
            "brief_run_id": run.run_id,
            "previous_run_id": prev_run.run_id if prev_run else None,
            "as_of_date": brief.get("as_of_date"),
            "brief_url": _brief_link(workflow.workflow_id, run.run_id),
            "created_at": _utcnow(),
            "read": False,
        }
        notifications.append(note)
        watch["status"] = "triggered"
        watch["triggered_at"] = note["created_at"]
        watch["triggered_run_id"] = run.run_id
        posted.append(note)
        changed = True

    if changed or posted:
        rules["watches"] = watches
        rules["notifications"] = notifications[-50:]
        workflow.rules = rules
        db.commit()
        db.refresh(workflow)
    return posted


def _rule_route(question: str) -> Tuple[str, Dict[str, Any]]:
    text = (question or "").strip()
    lower = text.lower()
    m_prod = re.search(r"\b(p\d+)\b", lower, re.I)
    product = (m_prod.group(1) if m_prod else "P2").upper()
    if re.search(r"extra units|how many.*(units|more).*cover|give .+ \d+ days", lower):
        m_days = re.search(r"(\d+(?:\.\d+)?)\s*days?", lower)
        target = float(m_days.group(1)) if m_days else 14.0
        return "compute_extra_units_for_cover", {"product_id": product, "target_days": target}
    if re.search(r"tell me when|watch|notify|gets? back|reaches?", lower):
        m_days = re.search(r"(\d+(?:\.\d+)?)\s*days?", lower)
        threshold = float(m_days.group(1)) if m_days else 7.0
        return "create_cover_watch", {"product_id": product, "threshold_days": threshold, "approved": False}
    if re.search(r"list watch|my watches|active watch", lower):
        return "list_watches", {}
    if re.search(r"which products|what.*at risk|products at risk|summary|status", lower) and not re.search(
        r"\bwhy\b|changed|became", lower
    ):
        return "get_brief_summary", {}
    if re.search(r"why|newly at risk|became|changed", lower):
        return "compare_product_across_briefs", {"product_id": product}
    return "compare_product_across_briefs", {"product_id": product}


def _model_route(question: str) -> Optional[Tuple[str, Dict[str, Any], Dict[str, Any]]]:
    if os.getenv("SHIFT_LLM_DISABLED", "").lower() in ("1", "true", "yes"):
        return None
    api_key = os.getenv("SHIFT_LLM_API_KEY") or os.getenv("OPENAI_API_KEY") or os.getenv("ATLAS_LLM_API_KEY")
    if not api_key:
        return None
    provider = os.getenv("SHIFT_LLM_PROVIDER") or os.getenv("ATLAS_LLM_PROVIDER") or "openai"
    model = os.getenv("SHIFT_LLM_MODEL") or os.getenv("ATLAS_LLM_MODEL") or "gpt-4o-mini"
    base_url = os.getenv("SHIFT_LLM_BASE_URL") or os.getenv("ATLAS_LLM_BASE_URL") or None
    try:
        from openai import OpenAI

        client = OpenAI(api_key=api_key, base_url=base_url)
        prompt = (
            "Choose one tool from "
            + ", ".join(BOUNDED_ASK_TOOLS)
            + " and return JSON "
            '{"tool":"...","args":{...}} for this Shift question. '
            "Args may include product_id, target_days, threshold_days, approved(bool).\n"
            f"Question: {question}"
        )
        resp = client.chat.completions.create(
            model=model,
            messages=[
                {"role": "system", "content": "Return only compact JSON."},
                {"role": "user", "content": prompt},
            ],
            temperature=0,
        )
        raw = (resp.choices[0].message.content or "").strip()
        raw = raw.removeprefix("```json").removeprefix("```").removesuffix("```").strip()
        parsed = json.loads(raw)
        tool = parsed.get("tool")
        args = parsed.get("args") or {}
        if tool not in BOUNDED_ASK_TOOLS:
            return None
        return tool, args, {"provider": provider, "model": model, "used_model": True}
    except Exception as exc:
        name = type(exc).__name__
        reason = "rate_limited" if "RateLimit" in name else "provider_unavailable"
        logger.info("Ask Shift model route fell back (%s)", reason)
        return None


def ask_shift(
    db: Session,
    user_id: int,
    workflow: ShiftWorkflow,
    *,
    question: str,
    run_id: Optional[str] = None,
    approve_watch: bool = False,
    watch_product_id: Optional[str] = None,
    watch_threshold_days: Optional[float] = None,
) -> Dict[str, Any]:
    tool_calls: List[Dict[str, Any]] = []
    meta = {"provider": None, "model": None, "used_model": False, "fallback_reason": None}
    routed = _model_route(question)
    if routed:
        tool, args, meta = routed
    else:
        tool, args = _rule_route(question)
        meta["fallback_reason"] = meta.get("fallback_reason") or "rules"
        meta["used_model"] = False

    if approve_watch:
        tool = "create_cover_watch"
        args = {
            "product_id": watch_product_id or args.get("product_id") or "P2",
            "threshold_days": watch_threshold_days if watch_threshold_days is not None else args.get("threshold_days", 7),
            "approved": True,
        }

    if tool == "compare_product_across_briefs":
        result = compare_product_across_briefs(
            db,
            user_id,
            workflow,
            product_id=str(args.get("product_id") or "P2"),
            run_id=run_id,
        )
    elif tool == "compute_extra_units_for_cover":
        result = compute_extra_units_for_cover(
            db,
            user_id,
            workflow,
            product_id=str(args.get("product_id") or "P2"),
            target_days=float(args.get("target_days") or 14),
            run_id=run_id,
        )
    elif tool == "create_cover_watch":
        result = create_cover_watch(
            db,
            workflow,
            product_id=str(args.get("product_id") or "P2"),
            threshold_days=float(args.get("threshold_days") or 7),
            approved=bool(args.get("approved")),
        )
    elif tool == "list_watches":
        result = list_watches(workflow)
    else:
        verified = _verified_run_for_ask(db, user_id, workflow, run_id)
        brief = shift_tools.get_brief(db, user_id, workflow, run_id=verified.run_id)
        at_risk = [r["product_id"] for r in brief.get("rows") or [] if r.get("at_risk")]
        answer = f"As-of {brief.get('as_of_date')}: {len(at_risk)} products at risk ({', '.join(at_risk) or 'none'})."
        answer = _annotate_answer(
            answer,
            as_of_date=brief.get("as_of_date"),
            workflow_id=workflow.workflow_id,
            run_id=verified.run_id,
        )
        result = {
            "tool": "get_brief_summary",
            "status": "ok",
            "answer": answer,
            "as_of_date": brief.get("as_of_date"),
            "brief_url": _brief_link(workflow.workflow_id, verified.run_id),
            "evidence": {"run_id": brief.get("run_id"), "as_of_date": brief.get("as_of_date"), "at_risk": at_risk},
        }

    tool_calls.append(
        {
            "at": _utcnow(),
            "tool": result.get("tool") or tool,
            "status": result.get("status") or "ok",
            "input": args,
            "result": {k: result.get(k) for k in ("extra_units", "proposal", "watch", "evidence") if k in result},
            "explanation": result.get("answer"),
        }
    )
    rules = dict(workflow.rules or {})
    history = list((rules.get("ask_history") or []))
    history.append(
        {
            "at": _utcnow(),
            "question": question,
            "answer": result.get("answer"),
            "tool_calls": tool_calls,
            "interpreter": "model" if meta.get("used_model") else "rules",
            "interpreter_meta": meta,
        }
    )
    rules["ask_history"] = history[-20:]
    workflow.rules = rules
    db.commit()

    return {
        "workflow_id": workflow.workflow_id,
        "question": question,
        "answer": result.get("answer"),
        "status": result.get("status"),
        "tool_calls": tool_calls,
        "evidence": result.get("evidence"),
        "proposal": result.get("proposal"),
        "watch": result.get("watch"),
        "extra_units": result.get("extra_units"),
        "precision": result.get("precision") or (result.get("evidence") or {}).get("precision"),
        "as_of_date": result.get("as_of_date") or (result.get("evidence") or {}).get("as_of_date"),
        "brief_url": result.get("brief_url") or (result.get("evidence") or {}).get("brief_url"),
        "run_id": (result.get("evidence") or {}).get("run_id")
        or (result.get("evidence") or {}).get("current_run_id"),
        "interpreter": "model" if meta.get("used_model") else "rules",
        "interpreter_meta": meta,
        "watches": list_watches(workflow).get("watches"),
        "notifications": list_watches(workflow).get("notifications"),
    }
