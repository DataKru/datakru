"""Persistent, idempotent accounting of Shift model use.

Every model interaction is one row in the ``shift_llm_usage`` ledger, written at the moment the provider
call happens (not when a client later asks for it). That gives exact answers to "what did we actually
pay for?" regardless of caches, restarts, abandoned previews or retried requests:

* A live provider request carries the provider-reported tokens and the cost computed from them (exact
  integer nano-USD; NULL when the price or usage is unknown - never guessed).
* A cached model response is a separate, zero-cost row pointing at the paid call it reuses.
* A rules answer, an explicit approval and a scheduled deterministic run are zero-cost rows of their own kind.
* ``event_id`` is unique, so recording the same call twice cannot double count it. A preview's paid call has
  no workflow until the preview is activated; attributing it is a single conditional UPDATE, so a repeated or
  concurrent activation can attach a response to at most one workflow. An abandoned preview keeps its real
  cost at user level.

Totals are always aggregated from the ledger (no read-modify-write counters), so concurrent requests cannot
lose or duplicate usage. The scheduler and worker never call a model: scheduled runs execute inside
``llm.no_model_calls`` and record a ``scheduled`` row, which is how "zero model calls" is *measured*.
"""

from __future__ import annotations

import hashlib
import logging
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, Iterable, List, Optional

from sqlalchemy import and_, case, func, or_
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.shift import ShiftLLMUsage as E
from app.models.shift import ShiftWorkflow

logger = logging.getLogger(__name__)

TASKS = ("preview", "interpret", "ask", "approval", "scheduled")
SOURCES = ("provider", "cached", "rules", "failed", "approval", "scheduled")

SOURCE_LABELS = {
    "provider": "Live model response",
    "cached": "Cached model response",
    "rules": "Rules fallback",
    "failed": "Provider failure",
    "approval": "Explicit approval",
    "scheduled": "Scheduled run (no model)",
}

# Failures the provider rejected before generating anything: never billed. A timeout or dropped connection
# may or may not have been billed, so those stay "unknown" instead of being assumed free.
_UNBILLED_REASONS = {
    "auth_failed",
    "model_not_found",
    "bad_request",
    "rate_limited",
    "quota_exceeded",
    "reasoning_effort_unsupported",
    "structured_output_unsupported",
}

_TOKEN_FIELDS = ("prompt_tokens", "completion_tokens", "reasoning_tokens", "cached_tokens", "total_tokens")
_PROVIDER_TASKS = ("preview", "interpret", "ask")


def instruction_hash(text: str) -> str:
    return hashlib.sha256((text or "").strip().lower().encode()).hexdigest()


# ---- classification -------------------------------------------------------------------------------------


def classify(meta: Dict[str, Any], task: str) -> str:
    if task == "scheduled":
        return "scheduled"
    if task == "approval":
        return "approval"
    if meta.get("cache_hit"):
        return "cached"
    if int(meta.get("attempts") or 0) > 0:
        answered = (
            meta.get("total_tokens") is not None
            or meta.get("prompt_tokens") is not None
            or bool(meta.get("response_id"))
        )
        return "provider" if answered else "failed"
    return "rules"


def _cost_nano(meta: Dict[str, Any], source: str) -> Optional[int]:
    """Exact cost in 1e-9 USD; 0 when nothing was billed; None when a billed call's cost is unknown."""
    if source not in ("provider", "failed"):
        return 0
    nano = meta.get("cost_nanousd")
    if nano is None and meta.get("cost_usd") is not None:
        nano = round(float(meta["cost_usd"]) * 1e9)
    if nano is not None:
        return int(nano)
    if source == "failed":
        status = meta.get("http_status")
        if meta.get("fallback_reason") in _UNBILLED_REASONS or (isinstance(status, int) and 400 <= status < 500):
            return 0
    return None


def _int_or_none(value: Any) -> Optional[int]:
    try:
        return None if value is None else int(value)
    except (TypeError, ValueError):
        return None


# ---- writing ---------------------------------------------------------------------------------------------


def record_event(
    db: Optional[Session],
    *,
    user_id: Optional[int],
    workflow_id: Optional[str],
    task: str,
    meta: Optional[Dict[str, Any]],
    instruction: Optional[str] = None,
    origin_event_id: Optional[str] = None,
) -> Optional[str]:
    """Record one interaction exactly once. Never raises; returns the event id (None if nothing to record).

    Idempotent on ``meta['usage_event_id']``: a second call with the same id records nothing new, and only
    attaches the event to ``workflow_id`` if it had none yet.
    """
    if meta is None:
        return None
    event_id = str(meta.get("usage_event_id") or "") or uuid.uuid4().hex
    meta["usage_event_id"] = event_id
    owns_session = db is None
    session = db
    try:
        if owns_session:
            from app.database import SessionLocal

            session = SessionLocal()
        existing = session.query(E).filter(E.event_id == event_id).first()
        if existing is not None:
            meta["execution_source"] = existing.source
            meta["execution_label"] = SOURCE_LABELS.get(existing.source, existing.source)
            if workflow_id and not existing.workflow_id:
                existing.workflow_id = workflow_id
                session.commit()
            return event_id
        source = classify(meta, task)
        # Surfaced in Run activity: a cached or rules answer is never presented as a live model call.
        meta["execution_source"] = source
        meta["execution_label"] = SOURCE_LABELS.get(source, source)
        origin = origin_event_id or meta.get("usage_origin_event_id")
        row = E(
            event_id=event_id,
            user_id=int(user_id or 0),
            workflow_id=workflow_id,
            task=task,
            source=source,
            used_model=1 if (meta.get("used_model") and source in ("provider", "cached")) else 0,
            origin_event_id=origin,
            instruction_hash=instruction_hash(instruction) if instruction else None,
            provider=(meta.get("provider") or None),
            model=(meta.get("model") or None),
            reasoning_effort=(meta.get("reasoning_effort") or None),
            response_id=(meta.get("response_id") or None),
            response_model=(meta.get("response_model") or None),
            selected_tool=(meta.get("selected_tool") or None),
            fallback_reason=(meta.get("fallback_reason") or None),
            attempts=int(meta.get("attempts") or 0) if source in ("provider", "failed") else 0,
            retries=int(meta.get("retries") or 0) if source in ("provider", "failed") else 0,
            latency_ms=_int_or_none(meta.get("latency_ms")) if source in ("provider", "failed") else None,
            cost_nanousd=_cost_nano(meta, source),
        )
        if source in ("provider", "failed"):
            for name in _TOKEN_FIELDS:
                setattr(row, name, _int_or_none(meta.get(name)))
        session.add(row)
        session.commit()
        return event_id
    except IntegrityError:
        # A concurrent writer recorded the same call first: that is the single record we want.
        try:
            session.rollback()
            existing = session.query(E).filter(E.event_id == event_id).first()
            if existing is not None and workflow_id and not existing.workflow_id:
                existing.workflow_id = workflow_id
                session.commit()
        except Exception:
            logger.exception("Shift usage ledger: could not reconcile a concurrent write")
        return event_id
    except Exception:  # accounting must never break an answer
        logger.exception("Shift usage ledger write failed")
        try:
            session.rollback()
        except Exception:
            pass
        return None
    finally:
        if owns_session and session is not None:
            session.close()


def attribute(db: Session, user_id: int, workflow_id: str, event_ids: Iterable[Optional[str]]) -> int:
    """Attach still-unattributed events of this user to a workflow. Idempotent and race-safe: the WHERE
    clause means an event can be claimed by at most one workflow, however often this is called."""
    ids = [e for e in event_ids if e]
    if not ids:
        return 0
    try:
        # The named events, plus any still-unattached cached responses that reused one of them (repeat previews
        # of the same instruction): they belong to the same lifecycle and carry no cost of their own.
        changed = (
            db.query(E)
            .filter(
                or_(E.event_id.in_(ids), and_(E.source == "cached", E.origin_event_id.in_(ids))),
                E.user_id == int(user_id),
                E.workflow_id.is_(None),
            )
            .update({E.workflow_id: workflow_id}, synchronize_session=False)
        )
        db.commit()
        return int(changed or 0)
    except Exception:
        logger.exception("Shift usage ledger attribution failed")
        db.rollback()
        return 0


def attach_interpretation(db: Session, user_id: int, workflow_id: str, meta: Optional[Dict[str, Any]], instruction: str = "") -> None:
    """Activation: the interpretation's own event and the paid call it reused both belong to the new workflow."""
    if not meta:
        return
    if not meta.get("usage_event_id"):
        record_event(db, user_id=user_id, workflow_id=workflow_id, task="interpret", meta=meta, instruction=instruction)
    attribute(db, user_id, workflow_id, [meta.get("usage_event_id"), meta.get("usage_origin_event_id")])


def record_scheduled(db: Session, workflow: ShiftWorkflow, guard: Optional[Dict[str, Any]], status: str) -> None:
    """Measure one scheduled execution: the guard around it counts every provider request it refused, and no
    request is ever sent. Executions are rolled into one row per workflow per UTC day with an atomic
    ``occurrences = occurrences + 1`` so a frequent schedule stays a single, cheap row."""
    blocked = int((guard or {}).get("blocked") or 0)
    event_id = f"scheduled:{workflow.workflow_id}:{datetime.now(timezone.utc).strftime('%Y-%m-%d')}"
    try:
        for _ in range(2):
            changed = (
                db.query(E)
                .filter(E.event_id == event_id)
                .update(
                    {E.occurrences: E.occurrences + 1, E.blocked_attempts: E.blocked_attempts + blocked},
                    synchronize_session=False,
                )
            )
            if changed:
                db.commit()
                return
            try:
                db.add(
                    E(
                        event_id=event_id,
                        user_id=int(workflow.user_id or 0),
                        workflow_id=workflow.workflow_id,
                        task="scheduled",
                        source="scheduled",
                        used_model=0,
                        occurrences=1,
                        blocked_attempts=blocked,
                        selected_tool=f"scheduled_{status}"[:64],
                        attempts=0,
                        retries=0,
                        cost_nanousd=0,
                    )
                )
                db.commit()
                return
            except IntegrityError:
                db.rollback()  # a concurrent run created today's row first: update it on the next pass
    except Exception:  # accounting must never break a scheduled run
        logger.exception("Shift usage ledger: scheduled measurement failed")
        db.rollback()


# ---- reading ---------------------------------------------------------------------------------------------


def _blank() -> Dict[str, Any]:
    return {
        "interactions": 0,  # questions / instructions that were eligible for a model
        "model_used": 0,  # live model answers that were used
        "fallbacks": 0,  # answered by the rules engine (disabled, failed, or output rejected)
        "cache_hits": 0,  # cached model responses (free)
        "rules_answers": 0,
        "provider_failures": 0,
        "live_responses": 0,  # provider responses actually received (billed)
        "approvals": 0,
        "scheduled_runs": 0,
        "provider_requests": 0,  # requests sent to the provider, retries included
        "retries": 0,
        "prompt_tokens": 0,
        "completion_tokens": 0,
        "reasoning_tokens": 0,
        "cached_tokens": 0,
        "total_tokens": 0,
        "latency_ms": 0,
        "cost_nanousd": 0,
        "cost_usd": 0.0,
        "cost_unknown_interactions": 0,
        "last_provider": None,
        "last_model": None,
        "last_fallback_reason": None,
        "last_at": None,
    }


def _fold(bucket: Dict[str, Any], row: Any) -> None:
    task, source, used, n, attempts, retries, p, c, r, cached, total, latency, nano, unknown = row
    n = int(n or 0)
    if source in ("provider", "cached", "rules", "failed"):
        bucket["interactions"] += n
        if source == "provider" and used:
            bucket["model_used"] += n
        elif source != "cached":
            bucket["fallbacks"] += n
    if source == "cached":
        bucket["cache_hits"] += n
    elif source == "rules":
        bucket["rules_answers"] += n
    elif source == "failed":
        bucket["provider_failures"] += n
    elif source == "provider":
        bucket["live_responses"] += n
    elif source == "approval":
        bucket["approvals"] += n
    elif source == "scheduled":
        bucket["scheduled_runs"] += n
    bucket["provider_requests"] += int(attempts or 0)
    bucket["retries"] += int(retries or 0)
    bucket["prompt_tokens"] += int(p or 0)
    bucket["completion_tokens"] += int(c or 0)
    bucket["reasoning_tokens"] += int(r or 0)
    bucket["cached_tokens"] += int(cached or 0)
    bucket["total_tokens"] += int(total or 0)
    bucket["latency_ms"] += int(latency or 0)
    bucket["cost_nanousd"] += int(nano or 0)
    bucket["cost_unknown_interactions"] += int(unknown or 0)


def _finish(bucket: Dict[str, Any]) -> Dict[str, Any]:
    bucket["cost_usd"] = bucket["cost_nanousd"] / 1e9  # exact integer internally; floats only here
    return bucket


def _aggregate(db: Session, *filters: Any) -> Dict[str, Any]:
    unknown = case((and_(E.cost_nanousd.is_(None), E.attempts > 0), 1), else_=0)
    rows = (
        db.query(
            E.task, E.source, E.used_model,
            func.coalesce(func.sum(E.occurrences), 0),
            func.coalesce(func.sum(E.attempts), 0),
            func.coalesce(func.sum(E.retries), 0),
            func.coalesce(func.sum(E.prompt_tokens), 0),
            func.coalesce(func.sum(E.completion_tokens), 0),
            func.coalesce(func.sum(E.reasoning_tokens), 0),
            func.coalesce(func.sum(E.cached_tokens), 0),
            func.coalesce(func.sum(E.total_tokens), 0),
            func.coalesce(func.sum(E.latency_ms), 0),
            func.coalesce(func.sum(E.cost_nanousd), 0),
            func.coalesce(func.sum(unknown), 0),
        )
        .filter(*filters)
        .group_by(E.task, E.source, E.used_model)
        .all()
    )
    total = _blank()
    by_task: Dict[str, Dict[str, Any]] = {}
    for row in rows:
        _fold(total, row)
        _fold(by_task.setdefault(row[0], _blank()), row)
    last = db.query(E).filter(*filters).order_by(E.id.desc()).first()
    if last is not None:
        total["last_at"] = last.created_at.isoformat() if last.created_at else None
    recent_call = db.query(E).filter(*filters, E.source == "provider").order_by(E.id.desc()).first()
    if recent_call is not None:
        total["last_provider"], total["last_model"] = recent_call.provider, recent_call.model
    reasoned = (
        db.query(E)
        .filter(*filters, E.fallback_reason.isnot(None), E.source.in_(("rules", "failed", "provider")))
        .order_by(E.id.desc())
        .first()
    )
    if reasoned is not None:
        total["last_fallback_reason"] = reasoned.fallback_reason
    for bucket in by_task.values():
        _finish(bucket)
    return {"total": _finish(total), "by_task": by_task}


def _merge_legacy(agg: Dict[str, Any], legacy: Optional[Dict[str, Any]]) -> None:
    """Workflows saved before the ledger existed kept simple counters in ``rules['llm_usage']``. Add them
    (they cannot overlap with ledger rows, which only exist for calls made after the ledger shipped)."""
    if not isinstance(legacy, dict) or not legacy.get("total"):
        return
    numeric = [k for k, v in _blank().items() if isinstance(v, (int, float)) and k not in ("cost_nanousd", "cost_usd")]
    for scope, target in [("total", agg["total"])] + [(t, agg["by_task"].setdefault(t, _finish(_blank()))) for t in (legacy.get("by_task") or {})]:
        source = legacy["total"] if scope == "total" else (legacy.get("by_task") or {}).get(scope) or {}
        for key in numeric:
            target[key] += int(source.get(key) or 0)
        legacy_usd = float(source.get("cost_usd") or 0.0)
        target["cost_nanousd"] += int(round(legacy_usd * 1e9))
        target["cost_usd"] = target["cost_nanousd"] / 1e9


def _present(agg: Dict[str, Any], *, scope: str, recent: Optional[List[Dict[str, Any]]] = None) -> Dict[str, Any]:
    total = agg["total"]
    requests = total["provider_requests"]
    scheduled = {
        "runs_recorded": total["scheduled_runs"],
        "model_calls": agg.get("scheduled_model_calls", 0),
        "blocked_attempts": agg.get("scheduled_blocked", 0),
        "measured": True,
    }
    out = {
        "scope": scope,
        "total": total,
        "by_task": agg["by_task"],
        "avg_provider_latency_ms": round(total["latency_ms"] / requests) if requests else None,
        "cost_is_complete": total["cost_unknown_interactions"] == 0,
        # Measured from the ledger: scheduled executions record every provider request made inside them.
        "scheduled_processing": scheduled,
        "scheduled_processing_model_calls": scheduled["model_calls"],
        "note": "Costs use provider-reported token usage and the configured price; cached, rules and scheduled results are free.",
    }
    if recent is not None:
        out["recent"] = recent
    return out


def summarize(usage: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    """Frontend-ready view of a legacy ``rules['llm_usage']`` block (kept for old saved workflows)."""
    agg = {"total": _finish(_blank()), "by_task": {}}
    _merge_legacy(agg, usage)
    return _present(agg, scope="legacy")


def _scheduled_measurements(db: Session, *filters: Any) -> Dict[str, int]:
    row = (
        db.query(
            func.coalesce(func.sum(E.attempts), 0),
            func.coalesce(func.sum(E.blocked_attempts), 0),
        )
        .filter(*filters, E.source == "scheduled")
        .first()
    )
    return {"scheduled_model_calls": int(row[0] or 0), "scheduled_blocked": int(row[1] or 0)} if row else {}


def event_view(row: Any) -> Dict[str, Any]:
    cost_known = row.cost_nanousd is not None
    return {
        "event_id": row.event_id,
        "at": row.created_at.isoformat() if row.created_at else None,
        "task": row.task,
        "source": row.source,
        "label": SOURCE_LABELS.get(row.source, row.source),
        "provider": row.provider,
        "model": row.model,
        "reasoning_effort": row.reasoning_effort,
        "selected_tool": row.selected_tool,
        "fallback_reason": row.fallback_reason,
        "cache_hit": row.source == "cached",
        "origin_event_id": row.origin_event_id,
        "response_id": row.response_id,
        "provider_requests": row.attempts or 0,
        "latency_ms": row.latency_ms,
        "prompt_tokens": row.prompt_tokens,
        "completion_tokens": row.completion_tokens,
        "total_tokens": row.total_tokens,
        "cost_usd": (row.cost_nanousd / 1e9) if cost_known else None,
        "cost_known": cost_known,
    }


def recent_events(db: Session, workflow_id: str, limit: int = 12) -> List[Dict[str, Any]]:
    # Scheduled rows are many and always zero-model; they are reported as a measured aggregate instead.
    rows = (
        db.query(E)
        .filter(E.workflow_id == workflow_id, E.source != "scheduled")
        .order_by(E.id.desc())
        .limit(limit)
        .all()
    )
    return [event_view(r) for r in rows]


def workflow_summary(db: Session, workflow: ShiftWorkflow, *, with_recent: bool = False) -> Dict[str, Any]:
    flt = (E.workflow_id == workflow.workflow_id, E.user_id == workflow.user_id)
    agg = _aggregate(db, *flt)
    agg.update(_scheduled_measurements(db, *flt))
    _merge_legacy(agg, (workflow.rules or {}).get("llm_usage"))
    return _present(agg, scope="workflow", recent=recent_events(db, workflow.workflow_id) if with_recent else None)


def user_summary(db: Session, user_id: int) -> Dict[str, Any]:
    """Everything this user's Shift used, including previews that were never activated."""
    mine = (E.user_id == int(user_id),)
    agg = _aggregate(db, *mine)
    agg.update(_scheduled_measurements(db, *mine))
    out = _present(agg, scope="user")
    attributed = _aggregate(db, *mine, E.workflow_id.isnot(None))["total"]
    unattributed = _aggregate(db, *mine, E.workflow_id.is_(None))["total"]
    out["attributed_to_workflows"] = attributed
    out["not_attached_to_a_workflow"] = unattributed  # abandoned previews etc.: real cost, no workflow
    return out


def record(db: Session, workflow: ShiftWorkflow, task: str, meta: Optional[Dict[str, Any]], instruction: Optional[str] = None) -> Dict[str, Any]:
    """Record one interaction for a workflow and return that workflow's summary. Never raises."""
    if meta:
        record_event(db, user_id=workflow.user_id, workflow_id=workflow.workflow_id, task=task, meta=meta, instruction=instruction)
    try:
        return workflow_summary(db, workflow)
    except Exception:
        logger.exception("Shift usage summary failed")
        db.rollback()
        return summarize(None)


def today_spend_usd() -> Optional[float]:
    """Provider spend recorded so far today (UTC), for the shared daily budget guard."""
    from app.database import SessionLocal

    session = SessionLocal()
    try:
        midnight = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0, tzinfo=None)
        total = session.query(func.coalesce(func.sum(E.cost_nanousd), 0)).filter(E.created_at >= midnight).scalar()
        return float(total or 0) / 1e9
    except Exception:
        return None
    finally:
        session.close()


def _register_budget_loader() -> None:
    try:
        from app.services.shift import llm

        llm.set_spend_loader(today_spend_usd)
    except Exception:  # pragma: no cover - the guard then simply uses the process counter
        logger.exception("Shift usage: could not register the shared spend loader")


_register_budget_loader()
