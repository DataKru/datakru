"""Model-assisted interpretation of a Shift instruction, with strict validation.

The model proposes a small, typed structure (intent, schedule time, timezone, windows). Everything it
returns is validated here; anything unsupported, malformed or out of range is rejected and the caller
falls back to the deterministic rules interpreter. The model never writes user-facing text: summaries and
clarifying questions are built by the server from validated fields and fixed reason codes.
"""

from __future__ import annotations

import hashlib
import os
import re
import threading
import time
import uuid
from typing import Any, Dict, List, Optional, Tuple
from zoneinfo import ZoneInfo

from app.services.shift import llm

INTENTS = ("stockout_monitoring", "unsupported", "needs_clarification")
REASONS = ("not_stockout_related", "too_vague", "unsupported_data", "unsupported_metric")

# Bounds for values the model may propose.
RISK_DAYS_RANGE = (1, 60)
LOOKBACK_DAYS_RANGE = (1, 90)

INTERPRET_SCHEMA: Dict[str, Any] = {
    "type": "object",
    "properties": {
        "intent": {"type": "string", "enum": list(INTENTS)},
        "reason": {"type": ["string", "null"], "enum": list(REASONS) + [None]},
        "hour": {"type": ["integer", "null"]},
        "minute": {"type": ["integer", "null"]},
        "timezone": {"type": ["string", "null"]},
        "risk_days": {"type": ["integer", "null"]},
        "lookback_days": {"type": ["integer", "null"]},
        "watch_for_late_data": {"type": ["boolean", "null"]},
    },
    "required": [
        "intent",
        "reason",
        "hour",
        "minute",
        "timezone",
        "risk_days",
        "lookback_days",
        "watch_for_late_data",
    ],
    "additionalProperties": False,
}

SYSTEM_PROMPT = (
    "You classify one instruction for DataKru Shift. Shift supports exactly one outcome: a recurring check "
    "that reads the user's sales file and inventory file and flags products that could run out of stock "
    "within a number of days. "
    "intent=stockout_monitoring when the instruction asks to check, monitor or report on inventory, stock "
    "levels, running out or stockouts (with or without a schedule). "
    "intent=unsupported for anything else (forecasting revenue, pricing, other datasets, general questions); "
    "set reason to not_stockout_related, unsupported_data or unsupported_metric. "
    "A missing look-ahead window, baseline or schedule is NOT a reason to ask: Shift applies defaults and shows "
    "them for review, so 'Check my inventory every morning at 10:45' is stockout_monitoring with hour=10, minute=45. "
    "intent=needs_clarification only when the instruction is so short or unclear that it is not evident it is "
    "about stock at all; set reason=too_vague. "
    "hour (0-23) and minute (0-59) only if the instruction states a time of day, else null. "
    "timezone only if the instruction names one (IANA name), else null. "
    "risk_days only if the instruction names a number of days to look ahead; lookback_days only if it names "
    "a sales-history window; else null. watch_for_late_data true only if it asks about late, stale or missing "
    "deliveries. Never invent values that the instruction does not state."
)

CLARIFICATIONS = {
    "too_vague": (
        "I need a little more detail. Shift checks sales and inventory files and flags products that could "
        "run out of stock. Tell me how far ahead to look (for example seven days) and when to check."
    ),
}
UNSUPPORTED_MESSAGE = (
    "Shift currently supports one outcome: use your sales and inventory files to show which products could "
    "run out of stock in the next several days and why. Try, for example: \"Every morning at 8:30, tell me "
    "which products could run out in the next seven days.\""
)

# Wording that really states a time of day. Vague words such as "morning" do not, so a model-proposed
# hour is not accepted for them.
_TIME_HINT = re.compile(
    r"\b\d{1,2}:\d{2}\b|\b\d{1,2}\s*(?:am|pm|a\.m\.|p\.m\.|o'?clock)\b|\bat\s+\d{1,2}\b"
    r"|\bnoon\b|\bmidnight\b|\bhalf past\b|\bquarter (?:past|to)\b|\b(?:one|two|three|four|five|six|seven|"
    r"eight|nine|ten|eleven|twelve) (?:am|pm|o'?clock|thirty|fifteen|forty[- ]five)\b",
    re.I,
)


def _is_int(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def validate_interpretation(data: Any) -> Tuple[Optional[Dict[str, Any]], List[str], List[str]]:
    """Return (clean, errors, ignored_fields). ``clean`` is None when the answer must be rejected."""
    errors: List[str] = []
    if not isinstance(data, dict):
        return None, ["response is not an object"], []
    allowed = set(INTERPRET_SCHEMA["properties"])
    ignored = sorted(str(k) for k in data if k not in allowed)

    intent = data.get("intent")
    if intent not in INTENTS:
        errors.append("intent is not a supported value")
    reason = data.get("reason")
    if reason is not None and reason not in REASONS:
        errors.append("reason is not a supported value")

    def ranged(name: str, low: int, high: int) -> Optional[int]:
        value = data.get(name)
        if value is None:
            return None
        if not _is_int(value):
            errors.append(f"{name} must be an integer")
            return None
        if not (low <= value <= high):
            errors.append(f"{name} must be between {low} and {high}")
            return None
        return value

    hour = ranged("hour", 0, 23)
    minute = ranged("minute", 0, 59)
    risk_days = ranged("risk_days", *RISK_DAYS_RANGE)
    lookback_days = ranged("lookback_days", *LOOKBACK_DAYS_RANGE)
    if minute is not None and hour is None:
        errors.append("minute given without hour")

    tz = data.get("timezone")
    if tz is not None:
        if not isinstance(tz, str) or len(tz) > 64 or not re.fullmatch(r"[A-Za-z0-9_+\-/]+", tz):
            errors.append("timezone is not a valid IANA name")
            tz = None
        else:
            try:
                ZoneInfo(tz)
            except Exception:
                errors.append("timezone is not a known IANA zone")
                tz = None

    late = data.get("watch_for_late_data")
    if late is not None and not isinstance(late, bool):
        errors.append("watch_for_late_data must be a boolean")
        late = None

    if errors:
        return None, errors, ignored
    return (
        {
            "intent": intent,
            "reason": reason,
            "hour": hour,
            "minute": (minute if minute is not None else (0 if hour is not None else None)),
            "timezone": tz,
            "risk_days": risk_days,
            "lookback_days": lookback_days,
            "watch_for_late_data": late,
        },
        [],
        ignored,
    )


def describe_schedule(hour: int, minute: int, risk_days: int, lookback_days: int) -> str:
    """Server-built summary; contains only validated values."""
    return (
        f"Check your sales and inventory every day at {hour:02d}:{minute:02d} and flag products that could run "
        f"out within {risk_days} days, using a {lookback_days}-day sales baseline."
    )


# ---- cache so the preview and the activation do not both pay for the same instruction ------------------------

_CACHE: Dict[str, Tuple[float, Dict[str, Any]]] = {}
_CACHE_LOCK = threading.Lock()


def _cache_ttl() -> float:
    try:
        return max(0.0, min(3600.0, float(os.getenv("SHIFT_LLM_CACHE_SECONDS", "600"))))
    except ValueError:
        return 600.0


def _cache_key(text: str, cfg: llm.LLMConfig, user_id: Optional[int]) -> str:
    return hashlib.sha256(f"{user_id}|{cfg.fingerprint()}|{text.strip().lower()}".encode()).hexdigest()


def cache_get(text: str, cfg: llm.LLMConfig, user_id: Optional[int]) -> Optional[Dict[str, Any]]:
    ttl = _cache_ttl()
    if ttl <= 0:
        return None
    key = _cache_key(text, cfg, user_id)
    with _CACHE_LOCK:
        hit = _CACHE.get(key)
        if hit and time.monotonic() - hit[0] < ttl:
            return dict(hit[1])
        _CACHE.pop(key, None)
    return None


def cache_put(text: str, cfg: llm.LLMConfig, user_id: Optional[int], value: Dict[str, Any]) -> None:
    if _cache_ttl() <= 0:
        return
    with _CACHE_LOCK:
        if len(_CACHE) > 200:
            _CACHE.clear()
        _CACHE[_cache_key(text, cfg, user_id)] = (time.monotonic(), dict(value))


def clear_cache() -> None:
    with _CACHE_LOCK:
        _CACHE.clear()
    with _INFLIGHT_GUARD:
        _INFLIGHT.clear()


# One paid call per distinct instruction at a time: identical concurrent requests wait for the first and
# then read its cached answer instead of each paying for a response.
_INFLIGHT: Dict[str, threading.Lock] = {}
_INFLIGHT_GUARD = threading.Lock()


def _inflight_lock(key: str) -> threading.Lock:
    with _INFLIGHT_GUARD:
        return _INFLIGHT.setdefault(key, threading.Lock())


def _cached_result(cached: Dict[str, Any]) -> Tuple[Dict[str, Any], Dict[str, Any]]:
    """A cached model response: no provider request, no tokens, no cost of its own. It points at the paid
    call it reuses (``usage_origin_event_id``); the ledger attributes that call exactly once."""
    meta = dict(cached["meta"])
    origin = meta.get("usage_event_id")
    meta.update(
        cache_hit=True,
        usage_origin_event_id=origin,
        usage_event_id=uuid.uuid4().hex,
        attempts=0,
        retries=0,
        latency_ms=0,
        prompt_tokens=None,
        completion_tokens=None,
        total_tokens=None,
        reasoning_tokens=None,
        cached_tokens=None,
        cost_usd=0.0,
        cost_nanousd=0,
    )
    return cached["clean"], meta


def model_interpretation(
    text: str,
    *,
    user_id: Optional[int] = None,
    config: Optional[llm.LLMConfig] = None,
) -> Tuple[Optional[Dict[str, Any]], Dict[str, Any]]:
    """Ask the model. Returns (validated_fields_or_None, diagnostics). Never raises."""
    cfg = config or llm.get_config()
    if not cfg.ready:
        return _call_model(text, cfg, user_id)
    cached = cache_get(text, cfg, user_id)
    if cached:
        return _cached_result(cached)
    with _inflight_lock(_cache_key(text, cfg, user_id)):
        cached = cache_get(text, cfg, user_id)  # a concurrent identical request may have just finished
        if cached:
            return _cached_result(cached)
        return _call_model(text, cfg, user_id)


def _call_model(text: str, cfg: llm.LLMConfig, user_id: Optional[int]) -> Tuple[Optional[Dict[str, Any]], Dict[str, Any]]:
    outcome = llm.call_json("shift_interpret", SYSTEM_PROMPT, text.strip()[:1200], INTERPRET_SCHEMA, config=cfg)
    meta = outcome.meta
    meta["selected_tool"] = "interpret_instruction"
    if not outcome.ok:
        return None, meta
    clean, errors, ignored = validate_interpretation(outcome.data)
    if ignored:
        meta["ignored_fields"] = ignored
    if clean is None:
        outcome.reject("schema_invalid")
        meta["validation_errors"] = errors[:6]
        return None, meta
    meta["validation"] = "ok"
    cache_put(text, cfg, user_id, {"clean": clean, "meta": dict(meta)})
    return clean, meta
