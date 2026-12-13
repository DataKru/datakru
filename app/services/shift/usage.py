"""Per-workflow accounting of model use: actual tokens, latency and cost, from provider-reported usage.

Only real model interactions are costed. Cache hits and rules fallbacks add no tokens and no cost, and
a cost is recorded only when a verified or operator-supplied price exists (never guessed). The scheduler
and worker never call a model, so deterministic processing contributes nothing here by construction.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Dict, Optional

from sqlalchemy.orm import Session

from app.models.shift import ShiftWorkflow

_TOKEN_FIELDS = ("prompt_tokens", "completion_tokens", "reasoning_tokens", "cached_tokens", "total_tokens")


def _blank() -> Dict[str, Any]:
    return {
        "interactions": 0,  # questions / instructions that were eligible for a model
        "model_used": 0,  # interactions where the model's validated answer was used
        "fallbacks": 0,  # interactions answered by the rules engine
        "cache_hits": 0,
        "provider_requests": 0,  # network requests actually sent (retries count)
        "prompt_tokens": 0,
        "completion_tokens": 0,
        "reasoning_tokens": 0,
        "cached_tokens": 0,
        "total_tokens": 0,
        "latency_ms": 0,
        "cost_usd": 0.0,
        "cost_unknown_interactions": 0,
        "last_provider": None,
        "last_model": None,
        "last_fallback_reason": None,
        "last_at": None,
    }


def _apply(bucket: Dict[str, Any], meta: Dict[str, Any]) -> None:
    bucket["interactions"] += 1
    if meta.get("cache_hit"):
        # Free, except the first use after a paid preview call, which still carries that call's tokens/cost.
        bucket["cache_hits"] += 1
    elif meta.get("used_model"):
        bucket["model_used"] += 1
    else:
        bucket["fallbacks"] += 1
        bucket["last_fallback_reason"] = meta.get("fallback_reason")
    bucket["provider_requests"] += int(meta.get("attempts") or 0)
    for field in _TOKEN_FIELDS:
        bucket[field] += int(meta.get(field) or 0)
    bucket["latency_ms"] += int(meta.get("latency_ms") or 0)
    cost = meta.get("cost_usd")
    if cost is not None:
        bucket["cost_usd"] = round(bucket["cost_usd"] + float(cost), 8)
    elif meta.get("attempts") and meta.get("used_model"):
        bucket["cost_unknown_interactions"] += 1  # a billed call whose price we do not know
    if meta.get("provider"):
        bucket["last_provider"] = meta.get("provider")
        bucket["last_model"] = meta.get("model")
    bucket["last_at"] = datetime.now(timezone.utc).isoformat()


def summarize(usage: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    """Safe, frontend-ready view of a workflow's usage block."""
    usage = usage or {}
    total = {**_blank(), **(usage.get("total") or {})}
    avg_latency = round(total["latency_ms"] / total["provider_requests"]) if total["provider_requests"] else None
    return {
        "total": total,
        "by_task": usage.get("by_task") or {},
        "avg_provider_latency_ms": avg_latency,
        "cost_is_complete": total["cost_unknown_interactions"] == 0,
        "scheduled_processing_model_calls": 0,
        "note": "Costs use provider-reported token usage and the configured price; cache hits and rules answers are free.",
    }


def record(db: Session, workflow: ShiftWorkflow, task: str, meta: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    """Add one interaction to the workflow's usage totals and return the summary. Never raises."""
    if not meta:
        return summarize(None)
    try:
        from app.services.shift.ask import _watch_lock  # lazy: ask imports this module

        with _watch_lock(workflow.workflow_id):
            db.refresh(workflow)
            rules = dict(workflow.rules or {})
            usage = dict(rules.get("llm_usage") or {})
            total = {**_blank(), **(usage.get("total") or {})}
            by_task = dict(usage.get("by_task") or {})
            task_bucket = {**_blank(), **(by_task.get(task) or {})}
            _apply(total, meta)
            _apply(task_bucket, meta)
            by_task[task] = task_bucket
            usage = {"total": total, "by_task": by_task}
            rules["llm_usage"] = usage
            workflow.rules = rules
            db.commit()
            db.refresh(workflow)
        return summarize(usage)
    except Exception:  # accounting must never break an answer
        db.rollback()
        return summarize(None)
