"""Ask Shift — bounded tools for brief follow-ups and cover watches."""

from __future__ import annotations

import json
import logging
import math
import os
import re
import threading
import time
import uuid
from datetime import datetime, timedelta, timezone
from decimal import Decimal, ROUND_HALF_UP
from fractions import Fraction
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from sqlalchemy.orm import Session

from app.models.shift import ShiftRun, ShiftWorkflow
from app.services.shift import ask_routing, runs as shift_runs, usage as shift_usage
from app.services.shift import tools as shift_tools
from app.services.shift.ask_routing import RoutedCall, RouteOutcome

logger = logging.getLogger(__name__)

# Registered tools the router (model or rules) may select. Every one is read-only; ``create_cover_watch``
# only returns a proposal. Saving a watch is ``approve_cover_watch``, reachable only from the user's own
# authenticated approval request, never from a model route.
BOUNDED_ASK_TOOLS = tuple(ask_routing.TOOL_ARGS)
PROPOSAL_TTL_SECONDS = 24 * 3600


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
        .order_by(*shift_runs.RUN_ORDER)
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
    else:
        run = shift_runs.latest_verified(db, workflow)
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


def _incomplete_reason(row: Dict[str, Any]) -> str:
    status = row.get("sales_status")
    if status == "missing":
        return "no sales rows in the window; missing sales are not treated as zero demand"
    if status == "zero":
        return "zero units sold were recorded, so a stockout estimate would not be reliable"
    if row.get("stock_on_hand") is None:
        return "stock on hand is missing"
    return "the inputs for this product are incomplete"


def _cover_phrase(row: Dict[str, Any]) -> str:
    """Describe a brief row using only its stored values; never fills in a number."""
    days = row.get("days_remaining")
    if days is not None:
        return (
            f"{days} days of cover (stock {row.get('stock_on_hand')}, "
            f"sales rate {row.get('sales_rate')} units/day)"
        )
    return f"no cover estimate ({_incomplete_reason(row)})"


def _brief_link(workflow_id: str, run_id: str) -> str:
    return f"/tools/shift?workflow_id={workflow_id}&run_id={run_id}"


def _annotate_answer(answer: str, *, as_of_date: Optional[str], workflow_id: str, run_id: str) -> str:
    parts = [answer.rstrip()]
    if as_of_date:
        parts.append(f"Data date: {as_of_date}.")
    # The brief link is returned separately as ``brief_url`` and rendered as an "Open brief" button;
    # the answer text itself stays free of internal URLs.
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
        if row:
            now_line = f"On {as_of}, {product_id} has {_cover_phrase(row)}."
        else:
            now_line = f"On {as_of}, {product_id} is not in this brief."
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
        f"{product_id} moved from {_cover_phrase(prev)} on {previous.get('as_of_date')} "
        f"to {_cover_phrase(cur)} on {current.get('as_of_date')}."
    )
    threshold = f"{workflow.risk_days}-day threshold"
    if newly:
        answer += f" Shift marked {product_id} newly at risk because cover fell below the {threshold}."
    elif cur.get("days_remaining") is not None and prev.get("days_remaining") is not None:
        # State the premise accurately: do not let "why did it become a risk" imply a risk that is not there.
        if cur.get("at_risk") and prev.get("at_risk"):
            answer += f" {product_id} was already below the {threshold} in the previous brief."
        elif prev.get("at_risk") and not cur.get("at_risk"):
            answer += f" {product_id} is no longer at risk: it is back above the {threshold}."
        elif not cur.get("at_risk"):
            answer += f" {product_id} is not at risk in either brief (cover stays above the {threshold})."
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


def _active_watch(watches: List[Dict[str, Any]], product_id: str, threshold_days: float) -> Optional[Dict[str, Any]]:
    return next(
        (
            w
            for w in watches
            if str(w.get("product_id", "")).upper() == product_id.upper()
            and w.get("condition", "days_remaining_gte") == "days_remaining_gte"
            and abs(float(w.get("threshold_days") or 0) - float(threshold_days)) < 1e-9
            and w.get("status") in ("active", "waiting", "paused")
        ),
        None,
    )


def _valid_threshold(value: Any) -> float:
    try:
        number = float(value)
    except (TypeError, ValueError):
        raise ValueError("threshold_days must be a number")
    if not (0 < number <= ask_routing.DAYS_RANGE[1]):
        raise ValueError(f"threshold_days must be greater than 0 and at most {int(ask_routing.DAYS_RANGE[1])}")
    return number


def _parse_ts(value: Any) -> Optional[datetime]:
    try:
        return datetime.fromisoformat(str(value))
    except (TypeError, ValueError):
        return None


_STRICT_WORDING = re.compile(
    r"\b(strictly|above|over|more than|greater than|higher than|exceeds?|exceeding|beyond|longer than)\b", re.I
)


def asks_for_strictly_more(question: Optional[str]) -> bool:
    """True when the wording means 'more than N' rather than 'at least N'."""
    text = str(question or "")
    return bool(_STRICT_WORDING.search(text)) and not re.search(r"\bat least\b|\bor (more|above)\b|>=|≥", text, re.I)


def create_cover_watch(
    db: Session,
    workflow: ShiftWorkflow,
    *,
    user_id: int,
    product_id: str,
    threshold_days: float = 7,
    strict_requested: bool = False,
) -> Dict[str, Any]:
    """Registered tool: PROPOSE a cover watch. It never saves one.

    The proposal is recorded server-side, bound to this user, workflow, action and parameters. Only
    ``approve_cover_watch`` (the user's own approval request) can turn it into a watch.
    """
    product_id = str(product_id).strip()
    threshold = _valid_threshold(threshold_days)
    summary = f"Notify when {product_id} reaches {threshold:g}+ days of cover."
    comparison_note = None
    if strict_requested:
        # Shift's watch fires at "at least N days" (>=). "Strictly above N" is not a supported condition, so the
        # difference is stated up front and nothing is saved until the user confirms the supported condition.
        comparison_note = (
            f"You asked for \"above {threshold:g} days\". Shift watches for at least {threshold:g} days of cover "
            f"(\u2265 {threshold:g}), so it also notifies at exactly {threshold:g}.0 days. It cannot test strictly more than "
            f"{threshold:g}."
        )
    with _watch_lock(workflow.workflow_id):
        db.refresh(workflow)
        rules = dict(workflow.rules or {})
        existing = _active_watch(list(rules.get("watches") or []), product_id, threshold)
        if existing:
            return {
                "tool": "create_cover_watch",
                "status": "ok",
                "already_exists": True,
                "answer": f"Already watching {product_id} for ≥ {threshold:g} days of cover. Nothing to approve.",
                "watch": existing,
            }
        now = datetime.now(timezone.utc)
        proposals = [
            p
            for p in (rules.get("pending_proposals") or [])
            if isinstance(p, dict)
            and not (
                p.get("status") == "pending"
                and (_parse_ts(p.get("expires_at")) or now) < now
            )
        ]
        proposal = next(
            (
                p
                for p in proposals
                if p.get("status") == "pending"
                and p.get("user_id") == user_id
                and p.get("workflow_id") == workflow.workflow_id
                and p.get("action") == "create_cover_watch"
                and str((p.get("params") or {}).get("product_id", "")).upper() == product_id.upper()
                and abs(float((p.get("params") or {}).get("threshold_days") or 0) - threshold) < 1e-9
            ),
            None,
        )
        if proposal is None:
            proposal = {
                "proposal_id": str(uuid.uuid4()),
                "user_id": user_id,
                "workflow_id": workflow.workflow_id,
                "action": "create_cover_watch",
                "params": {"product_id": product_id, "threshold_days": threshold},
                "status": "pending",
                "created_at": _utcnow(),
                "expires_at": (now + timedelta(seconds=PROPOSAL_TTL_SECONDS)).isoformat(),
            }
            proposals.append(proposal)
            rules["pending_proposals"] = proposals[-30:]
            workflow.rules = rules
            db.commit()
            db.refresh(workflow)
    return {
        "tool": "create_cover_watch",
        "status": "needs_approval",
        "answer": (
            f"Proposed watch: {summary} "
            + (f"{comparison_note} Approve only if \u2265 {threshold:g} days is what you want. " if comparison_note else "Approve to save it. ")
            + "Shift will evaluate after each new verified brief."
        ),
        "proposal": {
            "proposal_id": proposal["proposal_id"],
            "action": "create_cover_watch",
            "product_id": product_id,
            "condition": "days_remaining_gte",
            "threshold_days": threshold,
            "comparison": "at_least",
            "requested_comparison": "strictly_above" if strict_requested else "at_least",
            "summary": (summary + " " + comparison_note) if comparison_note else summary,
        },
    }


def approve_cover_watch(
    db: Session,
    workflow: ShiftWorkflow,
    *,
    user_id: int,
    proposal_id: Optional[str] = None,
    product_id: Optional[str] = None,
    threshold_days: Optional[float] = None,
) -> Dict[str, Any]:
    """Save a watch because the authenticated user approved it. Idempotent.

    Called only from the approval request. Nothing a model returns can reach this function. When a
    ``proposal_id`` is given it must belong to this user and workflow, be unexpired, and match any
    parameters sent with the approval; approving the same proposal again returns the same watch.
    """
    with _watch_lock(workflow.workflow_id):
        db.refresh(workflow)
        rules = dict(workflow.rules or {})
        proposals = [p for p in (rules.get("pending_proposals") or []) if isinstance(p, dict)]
        if not proposal_id:
            raise ValueError("Approval must refer to a proposal Shift made. Ask again to get one.")
        proposal = next((p for p in proposals if p.get("proposal_id") == proposal_id), None)
        if (
            proposal is None
            or proposal.get("user_id") != user_id
            or proposal.get("workflow_id") != workflow.workflow_id
            or proposal.get("action") != "create_cover_watch"
        ):
            raise ValueError("This proposal was not found for your workflow. Ask again to get a new one.")
        params = proposal.get("params") or {}
        if product_id is not None and str(product_id).upper() != str(params.get("product_id", "")).upper():
            raise ValueError("This approval does not match the proposal it refers to.")
        if threshold_days is not None and abs(_valid_threshold(threshold_days) - float(params.get("threshold_days") or 0)) > 1e-9:
            raise ValueError("This approval does not match the proposal it refers to.")
        product_id, threshold_days = params.get("product_id"), params.get("threshold_days")
        if proposal.get("status") == "approved" and proposal.get("watch_id"):
            done = next((w for w in (rules.get("watches") or []) if w.get("watch_id") == proposal["watch_id"]), None)
            if done:
                return {
                    "tool": "create_cover_watch",
                    "status": "ok",
                    "already_exists": True,
                    "answer": f"Already watching {done.get('product_id')} for ≥ {float(done.get('threshold_days')):g} days of cover.",
                    "watch": done,
                }
        if proposal.get("status") == "pending":
            expires = _parse_ts(proposal.get("expires_at"))
            if expires and expires < datetime.now(timezone.utc):
                raise ValueError("This proposal has expired. Ask again to get a new one.")
        product_id = str(product_id).strip()
        threshold = _valid_threshold(threshold_days)

        watches = list(rules.get("watches") or [])
        existing = _active_watch(watches, product_id, threshold)
        if existing:
            if proposal.get("status") == "pending":
                proposal.update(status="approved", watch_id=existing.get("watch_id"), approved_at=_utcnow())
                rules["pending_proposals"] = proposals
                workflow.rules = rules
                db.commit()
                db.refresh(workflow)
            return {
                "tool": "create_cover_watch",
                "status": "ok",
                "already_exists": True,
                "answer": f"Already watching {product_id.upper()} for ≥ {threshold:g} days of cover.",
                "watch": existing,
            }
        watch = {
            "watch_id": str(uuid.uuid4()),
            "product_id": product_id.upper(),
            "condition": "days_remaining_gte",
            "threshold_days": threshold,
            "status": "active",
            "created_at": _utcnow(),
            "triggered_at": None,
            "triggered_run_id": None,
            "paused": False,
            "approved_by_user_id": user_id,
            "proposal_id": proposal["proposal_id"],
        }
        watches.append(watch)
        proposal.update(status="approved", watch_id=watch["watch_id"], approved_at=_utcnow())
        rules["watches"] = watches
        rules["pending_proposals"] = proposals[-30:]
        workflow.rules = rules
        db.commit()
        db.refresh(workflow)
    return {
        "tool": "create_cover_watch",
        "status": "ok",
        "answer": f"Watch saved for {watch['product_id']} ≥ {threshold:g} days of cover.",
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


def _verified_products(db: Session, user_id: int, workflow: ShiftWorkflow, run_id: Optional[str]) -> List[str]:
    """Product ids in the brief being asked about ([] when there is no verified brief yet)."""
    try:
        run = _verified_run_for_ask(db, user_id, workflow, run_id)
    except ValueError:
        return []
    brief = run.brief_json if isinstance(run.brief_json, dict) else {}
    return [str(r.get("product_id")) for r in (brief.get("rows") or []) if r.get("product_id") is not None]


def _canonical_product(product_id: Any, known: List[str]) -> Optional[str]:
    wanted = str(product_id or "").strip().lower()
    return next((p for p in known if p.lower() == wanted), None) if wanted else None


def summarize_changes_since_previous_brief(
    db: Session, user_id: int, workflow: ShiftWorkflow, *, run_id: Optional[str] = None
) -> Dict[str, Any]:
    """Compare the shown verified brief with its recorded predecessor. Values come only from the two briefs."""
    current_run = _verified_run_for_ask(db, user_id, workflow, run_id)
    previous_run = _previous_verified_run(db, workflow, current_run)
    current = shift_tools.get_brief(db, user_id, workflow, run_id=current_run.run_id)
    if not previous_run:
        return {
            "tool": "summarize_changes_since_previous_brief",
            "status": "baseline",
            "answer": _annotate_answer(
                "This is your first verified brief, so it sets the baseline and there is nothing earlier to compare "
                "yet. Changes will appear after the next delivery is processed.",
                as_of_date=current.get("as_of_date"),
                workflow_id=workflow.workflow_id,
                run_id=current_run.run_id,
            ),
            "as_of_date": current.get("as_of_date"),
            "brief_url": _brief_link(workflow.workflow_id, current_run.run_id),
            "evidence": {"current_run_id": current_run.run_id, "previous_run_id": None, "baseline": True},
        }
    previous = shift_tools.get_brief(db, user_id, workflow, run_id=previous_run.run_id)
    prev_rows = {str(r.get("product_id")): r for r in previous.get("rows") or []}
    cur_rows = {str(r.get("product_id")): r for r in current.get("rows") or []}
    improved: List[Dict[str, Any]] = []
    worsened: List[Dict[str, Any]] = []
    unchanged: List[str] = []
    not_comparable: List[str] = []
    for pid, cur in cur_rows.items():
        prev = prev_rows.get(pid)
        if prev is None:
            continue
        c, p = cur.get("days_remaining"), prev.get("days_remaining")
        if c is None or p is None:
            not_comparable.append(pid)
        elif float(c) > float(p):
            improved.append({"product_id": pid, "previous_days": p, "current_days": c})
        elif float(c) < float(p):
            worsened.append({"product_id": pid, "previous_days": p, "current_days": c})
        else:
            unchanged.append(pid)
    diff = current.get("diff") or {}
    newly = list(diff.get("newly_at_risk") or [])
    cleared = list(diff.get("cleared_risk") or [])
    added = sorted(set(cur_rows) - set(prev_rows))
    removed = sorted(set(prev_rows) - set(cur_rows))

    def fmt(items: List[Dict[str, Any]]) -> str:
        shown = [f"{i['product_id']} ({i['previous_days']} → {i['current_days']} days)" for i in items[:8]]
        more = f" and {len(items) - 8} more" if len(items) > 8 else ""
        return ", ".join(shown) + more

    parts = [
        f"Compared with the previous verified brief (as of {previous.get('as_of_date')}), "
        f"the brief as of {current.get('as_of_date')} shows:"
    ]
    parts.append(f"Improved (more days of cover): {fmt(improved) if improved else 'none'}.")
    parts.append(f"Worsened (fewer days of cover): {fmt(worsened) if worsened else 'none'}.")
    parts.append(f"Newly at risk: {', '.join(newly) if newly else 'none'}.")
    parts.append(f"Cleared risk: {', '.join(cleared) if cleared else 'none'}.")
    if not_comparable:
        parts.append(f"Not comparable (no cover estimate in one of the briefs): {', '.join(sorted(not_comparable))}.")
    if added or removed:
        parts.append(
            "New in this brief: " + (", ".join(added) or "none") + "; no longer present: " + (", ".join(removed) or "none") + "."
        )
    answer = _annotate_answer(
        " ".join(parts),
        as_of_date=current.get("as_of_date"),
        workflow_id=workflow.workflow_id,
        run_id=current_run.run_id,
    )
    return {
        "tool": "summarize_changes_since_previous_brief",
        "status": "ok",
        "answer": answer,
        "as_of_date": current.get("as_of_date"),
        "brief_url": _brief_link(workflow.workflow_id, current_run.run_id),
        "evidence": {
            "current_run_id": current_run.run_id,
            "previous_run_id": previous_run.run_id,
            "current_as_of_date": current.get("as_of_date"),
            "previous_as_of_date": previous.get("as_of_date"),
            "improved": improved,
            "worsened": worsened,
            "unchanged": unchanged,
            "not_comparable": not_comparable,
            "newly_at_risk": newly,
            "cleared_risk": cleared,
            "added": added,
            "removed": removed,
        },
    }


def list_unassessable_products(
    db: Session, user_id: int, workflow: ShiftWorkflow, *, run_id: Optional[str] = None
) -> Dict[str, Any]:
    """Products the brief could not assess, with the recorded reason for each."""
    run = _verified_run_for_ask(db, user_id, workflow, run_id)
    brief = shift_tools.get_brief(db, user_id, workflow, run_id=run.run_id)
    rows = brief.get("rows") or []
    items = [
        {
            "product_id": r.get("product_id"),
            "sales_status": r.get("sales_status"),
            "reason": _incomplete_reason(r),
            "stock_on_hand": r.get("stock_on_hand"),
        }
        for r in rows
        if r.get("incomplete") or r.get("days_remaining") is None
    ]
    if items:
        listing = "; ".join(f"{i['product_id']} ({i['reason']})" for i in items)
        answer = (
            f"{len(items)} of {len(rows)} products cannot be assessed in the brief as of {brief.get('as_of_date')}: "
            f"{listing}. Shift does not guess these; fix or refresh the data to include them."
        )
    else:
        answer = f"All {len(rows)} products in the brief as of {brief.get('as_of_date')} could be assessed."
    return {
        "tool": "list_unassessable_products",
        "status": "ok",
        "answer": _annotate_answer(
            answer, as_of_date=brief.get("as_of_date"), workflow_id=workflow.workflow_id, run_id=run.run_id
        ),
        "as_of_date": brief.get("as_of_date"),
        "brief_url": _brief_link(workflow.workflow_id, run.run_id),
        "evidence": {"run_id": run.run_id, "as_of_date": brief.get("as_of_date"), "unassessable": items, "total": len(rows)},
    }


def explain_data_sources(
    db: Session, user_id: int, workflow: ShiftWorkflow, *, run_id: Optional[str] = None
) -> Dict[str, Any]:
    """Where the numbers came from, taken from the run's recorded evidence."""
    run = _verified_run_for_ask(db, user_id, workflow, run_id)
    brief = shift_tools.get_brief(db, user_id, workflow, run_id=run.run_id)
    ev = shift_tools.get_evidence(db, user_id, workflow, run_id=run.run_id)
    mapping = ev.get("mapping") or {}
    window = ev.get("sales_window") or {}
    sales_name = os.path.basename(ev.get("sales_path") or "") or "the sales file"
    inv_name = os.path.basename(ev.get("inventory_path") or "") or "the inventory file"
    parts = [
        f"These numbers come from {sales_name} (sales) and {inv_name} (inventory), "
        f"for the brief as of {brief.get('as_of_date')}."
    ]
    if window.get("start") and window.get("end"):
        parts.append(f"Sales were averaged over {window['start']} to {window['end']} ({brief.get('lookback_days')} days).")
    parts.append(
        f"Days of cover = stock on hand ÷ average units sold per day; a product is at risk when cover is below "
        f"{brief.get('risk_days')} days."
    )
    if mapping:
        described = []
        for dataset in ("sales", "inventory"):
            cols = [
                column if column == canonical else f"{column} → {canonical}"
                for canonical, column in (mapping.get(dataset) or {}).items()
            ]
            if cols:
                described.append(f"{dataset} columns " + ", ".join(cols))
        if described:
            parts.append("Mapping used: " + "; ".join(described) + ".")
    quality = brief.get("quality_summary") or {}
    headline = quality.get("headline") or quality.get("status")
    if isinstance(headline, str) and headline:
        parts.append(f"Data quality: {headline}.")
    parts.append("Open the evidence panel for the saved files, the quality report and the lineage graph.")
    return {
        "tool": "explain_data_sources",
        "status": "ok",
        "answer": _annotate_answer(
            " ".join(parts), as_of_date=brief.get("as_of_date"), workflow_id=workflow.workflow_id, run_id=run.run_id
        ),
        "as_of_date": brief.get("as_of_date"),
        "brief_url": _brief_link(workflow.workflow_id, run.run_id),
        "evidence": {
            "run_id": run.run_id,
            "as_of_date": brief.get("as_of_date"),
            "sales_file": sales_name,
            "inventory_file": inv_name,
            "sales_window": window,
            "mapping": mapping,
            "lineage_url": ev.get("lineage_url"),
            "explore_url": ev.get("explore_url"),
            "jobs_url": ev.get("jobs_url"),
        },
    }


CAPABILITIES = (
    "Which products are at risk",
    "Why a product changed (for example: Why did P2 become a risk?)",
    "How many extra units a product needs for N days of cover",
    "What improved or worsened since the previous verified brief",
    "Which products cannot be assessed because data is missing",
    "Where the numbers came from",
    "Notify you when a product gets back to N days of cover (you approve before it is saved)",
)


def _clarify_result(reason: Optional[str], known: List[str]) -> Dict[str, Any]:
    if reason == "no_product":
        hint = f" Products in this brief: {', '.join(known[:12])}{'…' if len(known) > 12 else ''}." if known else ""
        answer = "Which product do you mean? Please name it in your question." + hint
    else:
        answer = "I am not sure what you are asking. Could you rephrase it, naming a product if it is about one?"
    return {"tool": "clarify", "status": "needs_clarification", "answer": answer, "clarification": True}


def _unsupported_result() -> Dict[str, Any]:
    return {
        "tool": "unsupported",
        "status": "unsupported",
        "answer": "I can't answer that from your verified brief. I can help with: " + "; ".join(CAPABILITIES) + ".",
        "clarification": False,
    }


def _stale_note(workflow: ShiftWorkflow, result: Dict[str, Any], latest_verified_id: Optional[str] = None) -> str:
    ev = result.get("evidence") or {}
    answered = ev.get("run_id") or ev.get("current_run_id")
    if answered and latest_verified_id and answered != latest_verified_id:
        return ""  # an explicitly chosen earlier brief: the "last verified" wording would be wrong
    if workflow.status == "stale" and result.get("as_of_date"):
        return (
            f" Note: the latest data refresh did not complete, so this uses the last verified brief "
            f"(as of {result['as_of_date']})."
        )
    return ""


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
    proposal_id: Optional[str] = None,
    route: Optional[RouteOutcome] = None,
) -> Dict[str, Any]:
    """Answer a question with one registered tool, or record the user's explicit watch approval.

    ``route`` lets the API layer run the model call off the event loop first. The model only selects a tool;
    every number in the answer is produced by the tool from stored, verified briefs.
    """
    started = time.monotonic()
    known = _verified_products(db, user_id, workflow, run_id)
    ignored_args: List[str] = []

    if approve_watch:
        # A user's approval. No model is consulted and nothing a model said can reach this branch.
        meta: Dict[str, Any] = {
            "provider": None,
            "model": None,
            "used_model": False,
            "fallback_reason": None,
            "approval": "user",
            "selected_tool": "create_cover_watch",
        }
        tool, args = "create_cover_watch", {"product_id": watch_product_id, "threshold_days": watch_threshold_days}
        if watch_product_id and known and _canonical_product(watch_product_id, known) is None:
            result = _clarify_result("no_product", known)
            result["answer"] = f"{watch_product_id} is not in this verified brief, so no watch was saved."
        else:
            result = approve_cover_watch(
                db,
                workflow,
                user_id=user_id,
                proposal_id=proposal_id,
                product_id=_canonical_product(watch_product_id, known) or watch_product_id,
                threshold_days=watch_threshold_days,
            )
    else:
        outcome = route or ask_routing.model_route(question)
        if outcome.call is not None:
            call, meta = outcome.call, dict(outcome.meta)
        else:
            call = ask_routing.rules_route(question, known)
            meta = dict(outcome.meta)
            meta["used_model"] = False
            meta["fallback_reason"] = meta.get("fallback_reason") or "rules"
            meta["selected_tool"] = call.tool
        tool, args = call.tool, dict(call.args)
        if meta.get("ignored_fields"):
            ignored_args = list(meta["ignored_fields"])

        if tool in ask_routing.PRODUCT_TOOLS:
            canonical = _canonical_product(args.get("product_id"), known) if known else args.get("product_id")
            if not args.get("product_id"):
                tool, result = "clarify", _clarify_result("no_product", known)
            elif known and canonical is None:
                tool = "clarify"
                result = _clarify_result("no_product", known)
                result["answer"] = (
                    f"I can't find {args.get('product_id')} in this verified brief. "
                    f"Products in this brief: {', '.join(known[:12])}{'…' if len(known) > 12 else ''}."
                )
                meta["validation"] = "product_not_in_brief"
            else:
                args["product_id"] = canonical or args["product_id"]
                result = None  # dispatched below
        else:
            result = None

        if result is None:
            if tool == "clarify":
                result = _clarify_result(call.reason, known)
            elif tool == "unsupported":
                result = _unsupported_result()
            elif tool == "compare_product_across_briefs":
                result = compare_product_across_briefs(db, user_id, workflow, product_id=args["product_id"], run_id=run_id)
            elif tool == "compute_extra_units_for_cover":
                result = compute_extra_units_for_cover(
                    db,
                    user_id,
                    workflow,
                    product_id=args["product_id"],
                    target_days=float(args.get("target_days") or 14),
                    run_id=run_id,
                )
            elif tool == "create_cover_watch":
                result = create_cover_watch(
                    db,
                    workflow,
                    user_id=user_id,
                    product_id=args["product_id"],
                    threshold_days=float(args.get("threshold_days") or 7),
                    strict_requested=asks_for_strictly_more(question),
                )
            elif tool == "list_watches":
                result = list_watches(workflow)
            elif tool == "summarize_changes_since_previous_brief":
                result = summarize_changes_since_previous_brief(db, user_id, workflow, run_id=run_id)
            elif tool == "list_unassessable_products":
                result = list_unassessable_products(db, user_id, workflow, run_id=run_id)
            elif tool == "explain_data_sources":
                result = explain_data_sources(db, user_id, workflow, run_id=run_id)
            else:
                verified = _verified_run_for_ask(db, user_id, workflow, run_id)
                brief = shift_tools.get_brief(db, user_id, workflow, run_id=verified.run_id)
                at_risk = [r["product_id"] for r in brief.get("rows") or [] if r.get("at_risk")]
                answer = (
                    f"As-of {brief.get('as_of_date')}: {len(at_risk)} product{'s' if len(at_risk) != 1 else ''} "
                    f"at risk ({', '.join(at_risk) or 'none'})."
                )
                result = {
                    "tool": "get_brief_summary",
                    "status": "ok",
                    "answer": _annotate_answer(
                        answer, as_of_date=brief.get("as_of_date"), workflow_id=workflow.workflow_id, run_id=verified.run_id
                    ),
                    "as_of_date": brief.get("as_of_date"),
                    "brief_url": _brief_link(workflow.workflow_id, verified.run_id),
                    "evidence": {"run_id": brief.get("run_id"), "as_of_date": brief.get("as_of_date"), "at_risk": at_risk},
                }

    note = _stale_note(workflow, result, getattr(shift_runs.latest_verified(db, workflow), "run_id", None))
    if note and result.get("answer"):
        result["answer"] = result["answer"] + note

    meta["selected_tool"] = result.get("tool") or tool
    meta["result"] = result.get("status") or "ok"
    meta["execution_ms"] = int((time.monotonic() - started) * 1000)
    if ignored_args:
        meta["ignored_fields"] = ignored_args

    tool_calls = [
        {
            "at": _utcnow(),
            "tool": result.get("tool") or tool,
            "status": result.get("status") or "ok",
            "input": {k: v for k, v in args.items() if v is not None},
            "result": {k: result.get(k) for k in ("extra_units", "proposal", "watch", "evidence") if k in result},
            "explanation": result.get("answer"),
        }
    ]
    if approve_watch:
        # An approval is the user's own request: recorded as such, with no model involved.
        shift_usage.record_event(db, user_id=user_id, workflow_id=workflow.workflow_id, task="approval", meta=meta)
        llm_usage = shift_usage.workflow_summary(db, workflow)
    else:
        llm_usage = shift_usage.record(db, workflow, "ask", meta)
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

    watches_view = list_watches(workflow)
    answered_run_id = (result.get("evidence") or {}).get("run_id") or (result.get("evidence") or {}).get("current_run_id")
    authoritative = shift_runs.latest_verified(db, workflow)
    return {
        "workflow_id": workflow.workflow_id,
        # Which brief the answer was computed from, and whether that is the latest verified one.
        "answered_run_id": answered_run_id,
        "latest_verified_run_id": authoritative.run_id if authoritative else None,
        "is_latest_verified": bool(answered_run_id and authoritative and answered_run_id == authoritative.run_id),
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
        "run_id": (result.get("evidence") or {}).get("run_id") or (result.get("evidence") or {}).get("current_run_id"),
        "needs_clarification": result.get("status") == "needs_clarification",
        "interpreter": "model" if meta.get("used_model") else "rules",
        "interpreter_meta": meta,
        "llm_usage": llm_usage,
        "watches": watches_view.get("watches"),
        "notifications": watches_view.get("notifications"),
    }
