"""Shift continuous agent — interpret instruction, call real tools, record outcomes."""

from __future__ import annotations

import json
import logging
import os
import re
import threading
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from sqlalchemy.orm import Session

from app.database import SessionLocal
from app.models.shift import ShiftWorkflow
from app.schemas.shift import MappingConfirm
from app.services.shift import interpretation, llm, usage as shift_usage
from app.services.shift import tools as shift_tools
from app.services.shift.planner import build_stockout_plan, interpret_goal, match_stockout_goal

logger = logging.getLogger(__name__)

DEFAULT_INSTRUCTION = (
    "Every morning at 9, use my sales and inventory data to tell me which products "
    "could run out in the next seven days. Show me why and tell me if the data is late."
)

TIMELINE_STEPS = (
    ("inspect", "Inspect inputs"),
    ("map", "Map fields"),
    ("quality", "Check quality"),
    ("calculate", "Calculate risk"),
    ("verify", "Verify"),
    ("publish", "Publish"),
)

BOUNDED_SETUP_TOOLS = (
    "interpret_instruction",
    "create_workflow",
    "inspect_schema",
    "propose_mappings",
    "confirm_mappings",
    "run_quality_checks",
    "build_and_run_stockout",
    "get_brief",
)


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _iso(dt: Optional[datetime] = None) -> str:
    return (dt or _utcnow()).isoformat()


def _rule_schedule_from_text(text: str) -> Dict[str, Any]:
    hour, minute = 9, 0
    time_found = False
    m = re.search(r"\bat\s+(\d{1,2})(?::(\d{2}))?\s*(am|pm)?\b", text, re.I)
    if m and int(m.group(1)) <= 23 and int(m.group(2) or 0) <= 59:
        hour = int(m.group(1))
        minute = int(m.group(2) or 0)
        ampm = (m.group(3) or "").lower()
        if ampm == "pm" and hour < 12:
            hour += 12
        if ampm == "am" and hour == 12:
            hour = 0
        time_found = True
    elif re.search(r"\bmidnight\b", text, re.I):
        hour, minute, time_found = 0, 0, True
    elif re.search(r"\bnoon\b", text, re.I):
        hour, minute, time_found = 12, 0, True
    risk_days = 7
    m_risk = re.search(r"next\s+(\d+)\s+days?", text, re.I)
    if m_risk:
        risk_days = max(1, min(365, int(m_risk.group(1))))
    lookback_days = risk_days
    late = bool(re.search(r"\blate\b|\bfresh\b|\bstale\b|\bmissing\b", text, re.I))
    return {
        "hour": hour,
        "minute": minute,
        "time_found": time_found,
        "timezone": "Asia/Kolkata",
        "risk_days": risk_days,
        "lookback_days": lookback_days,
        "watch_for_late_data": late,
    }


def interpret_instruction(
    instruction: str,
    *,
    user_id: Optional[int] = None,
    config: Optional[llm.LLMConfig] = None,
    task: str = "preview",
) -> Dict[str, Any]:
    """
    Interpret a natural-language Shift instruction.

    The configured model (shared provider layer in ``llm.py``) proposes a typed structure that is validated
    strictly; if it is unavailable, rejected or disabled, the deterministic rules interpreter answers.
    The model never writes user-facing text and never runs anything. Diagnostics (provider, model, latency,
    tokens, fallback reason) are returned under ``interpreter_meta`` and contain no credentials.
    """
    text = (instruction or "").strip() or DEFAULT_INSTRUCTION
    plan = interpret_goal(text)
    sched = _rule_schedule_from_text(text)
    hour, minute = sched["hour"], sched["minute"]
    risk_days, lookback_days = sched["risk_days"], sched["lookback_days"]
    late = sched["watch_for_late_data"]
    explicit_time = bool(sched.get("time_found"))
    time_source = "instruction" if explicit_time else "default"
    timezone_name = "Asia/Kolkata"
    supported = bool(plan.supported and match_stockout_goal(text))
    clarification: Optional[str] = None
    corrections: List[str] = []

    clean, meta = interpretation.model_interpretation(text, user_id=user_id, config=config)
    meta.setdefault("selected_tool", "interpret_instruction")
    used_model = clean is not None
    if used_model:
        intent = clean["intent"]
        supported = intent == "stockout_monitoring"
        if supported != bool(plan.supported and match_stockout_goal(text)):
            meta["rules_disagree"] = True
        if (
            intent == "needs_clarification"
            and explicit_time
            and (match_stockout_goal(text) or re.search(r"\b(inventory|stock[- ]?outs?|out of stock|run(ning)? out)\b", text, re.I))
        ):
            # The text names inventory/stock-outs and an explicit time. The defaults
            # (7-day look-ahead, 7-day baseline) are shown in the preview for review before activation,
            # so asking again would only add friction. Recorded so the override is auditable.
            intent = "stockout_monitoring"
            supported = True
            corrections.append("model asked for clarification; rules matched a stock-out check with an explicit time, so defaults were used")
        if intent == "needs_clarification":
            clarification = interpretation.CLARIFICATIONS.get(clean.get("reason") or "too_vague") or interpretation.CLARIFICATIONS["too_vague"]
        if supported:
            # An explicit clock time in the text is deterministic and wins; the model fills the gaps
            # ("half past eight", "noon"), but only if the text actually contains a time expression.
            if clean.get("hour") is not None:
                if explicit_time:
                    if (clean["hour"], clean["minute"]) != (hour, minute):
                        corrections.append("time taken from the instruction text, not the model")
                elif interpretation._TIME_HINT.search(text):
                    hour, minute = clean["hour"], clean["minute"]
                    time_source = "instruction"
                else:
                    corrections.append("model proposed a time the instruction does not contain; ignored")
            if clean.get("risk_days") is not None:
                risk_days = clean["risk_days"]
            if clean.get("lookback_days") is not None:
                lookback_days = clean["lookback_days"]
            if clean.get("watch_for_late_data") is not None:
                late = clean["watch_for_late_data"]
            if clean.get("timezone"):
                timezone_name = clean["timezone"]
        plan = (
            build_stockout_plan(lookback_days=lookback_days, risk_days=risk_days)
            if supported
            else interpret_goal("")
        )
        meta["result"] = "supported" if supported else ("needs_clarification" if clarification else "unsupported")
    else:
        meta["result"] = "supported" if supported else "unsupported"
        if not supported:
            plan = interpret_goal(text)
    if corrections:
        meta["corrections"] = corrections
    # Account for the interaction now, when any provider request has just been made: an abandoned preview
    # must still show its real cost, and activation later only has to attach this record to the workflow.
    shift_usage.record_event(None, user_id=user_id, workflow_id=None, task=task, meta=meta, instruction=text)

    summary = (
        interpretation.describe_schedule(hour, minute, risk_days, lookback_days)
        if supported
        else (clarification or plan.summary)
    )
    plan_dict = plan.model_dump() if hasattr(plan, "model_dump") else plan.dict()
    return {
        "instruction": text,
        "supported": supported,
        # Only a supported instruction produces a schedule that could run; the clients show the
        # explanation for anything else and never present the default time as if it were planned.
        "executable": bool(supported),
        "matched_outcome": plan.matched_outcome if supported else None,
        "summary": summary,
        "clarification": clarification,
        "plan": plan_dict,
        "schedule": {
            "hour": hour,
            "minute": minute,
            "timezone": timezone_name,
            "risk_days": risk_days,
            "lookback_days": lookback_days,
            "watch_for_late_data": late,
            "proposed_local_time": f"{hour:02d}:{minute:02d}",
            "proposed_timezone": timezone_name,
            "time_source": time_source if supported else "none",
        },
        "interpreter": "model" if used_model else "rules",
        "interpreter_meta": meta,
        "decisions_needed": [],
        "bounded_tools": list(BOUNDED_SETUP_TOOLS),
    }


def _append_tool_call(
    trace: List[Dict[str, Any]],
    *,
    tool: str,
    status: str,
    input_payload: Optional[Dict[str, Any]] = None,
    result: Optional[Any] = None,
    explanation: str = "",
) -> None:
    trace.append(
        {
            "at": _iso(),
            "tool": tool,
            "status": status,
            "input": input_payload or {},
            "result": result,
            "explanation": explanation,
        }
    )


def _timeline_template() -> List[Dict[str, Any]]:
    return [
        {"id": sid, "label": label, "status": "waiting", "detail": "", "started_at": None, "finished_at": None}
        for sid, label in TIMELINE_STEPS
    ]


def _set_step(timeline: List[Dict[str, Any]], step_id: str, status: str, detail: str = "") -> None:
    for step in timeline:
        if step["id"] == step_id:
            step["status"] = status
            step["detail"] = detail
            if status == "running" and not step.get("started_at"):
                step["started_at"] = _iso()
            if status in ("completed", "blocked", "failed"):
                step["finished_at"] = _iso()
            break


def _persist_agent_progress(
    db: Session,
    wf: ShiftWorkflow,
    *,
    instruction: str,
    tool_calls: List[Dict[str, Any]],
    timeline: List[Dict[str, Any]],
    interpreted: Dict[str, Any],
    decisions: Optional[List[Dict[str, Any]]] = None,
    activation: Optional[Dict[str, Any]] = None,
    status_note: Optional[str] = None,
) -> None:
    rules = dict(wf.rules or {})
    rules["agent"] = {
        "instruction": instruction,
        "tool_calls": tool_calls,
        "timeline": timeline,
        "decisions_needed": decisions or [],
        "interpreted": interpreted,
        "status_note": status_note,
        "updated_at": _iso(),
    }
    if activation is not None:
        rules["schedule"] = activation
    wf.rules = rules
    db.commit()
    db.refresh(wf)


def activate_continuous_workflow(
    db: Session,
    user_id: int,
    *,
    instruction: str,
    sales_path: str,
    inventory_path: str,
    timezone_name: str = "Asia/Kolkata",
    schedule_type: str = "cron_daily",
    interval_seconds: int = 30,
    hour: Optional[int] = None,
    minute: Optional[int] = None,
    mapping_overrides: Optional[Dict[str, Dict[str, str]]] = None,
    run_now: bool = True,
    run_async: bool = False,
    interpreted: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """
    One activation: interpret → inspect → map → quality → run → save schedule.

    When run_async=True, returns promptly with status=activating and finishes
    setup in a background thread while persisting timeline stages.
    """
    # The API layer interprets off the event loop and passes the result in; direct callers get it here.
    interpreted = interpreted or interpret_instruction(instruction, user_id=user_id, task="interpret")
    if not interpreted["supported"]:
        raise ValueError(
            interpreted.get("clarification")
            or "Shift only supports seven-day sales+inventory stockout workflows in this release."
        )

    sched = interpreted["schedule"]
    hour = hour if hour is not None else sched["hour"]
    minute = minute if minute is not None else sched["minute"]
    lookback_days = int(sched["lookback_days"])
    risk_days = int(sched["risk_days"])
    if schedule_type not in ("interval", "cron_daily"):
        schedule_type = "cron_daily"

    tool_calls: List[Dict[str, Any]] = []
    timeline = _timeline_template()
    decisions: List[Dict[str, Any]] = []

    _append_tool_call(
        tool_calls,
        tool="interpret_instruction",
        status="completed",
        input_payload={"instruction": instruction},
        result={
            "interpreter": interpreted["interpreter"],
            "interpreter_meta": interpreted.get("interpreter_meta"),
            "schedule": sched,
        },
        explanation=interpreted["summary"],
    )

    wf = shift_tools.create_workflow(
        db,
        user_id,
        goal=instruction.strip() or DEFAULT_INSTRUCTION,
        sales_path=sales_path,
        inventory_path=inventory_path,
        use_samples=False,
        lookback_days=lookback_days,
        risk_days=risk_days,
    )
    from app.services.shift.status import suggested_name

    wf.name = suggested_name(instruction, {"hour": hour, "schedule_type": schedule_type})
    db.commit()
    # The paid preview call (if any) and this interpretation become the workflow's; each can be claimed once.
    shift_usage.attach_interpretation(db, user_id, wf.workflow_id, interpreted.get("interpreter_meta"), instruction)
    _append_tool_call(
        tool_calls,
        tool="create_workflow",
        status="completed",
        input_payload={"sales_path": sales_path, "inventory_path": inventory_path},
        result={"workflow_id": wf.workflow_id},
        explanation="Saved a reusable Shift workflow for this instruction.",
    )

    inbox = shift_tools.ensure_workflow_inbox(user_id, wf.workflow_id)
    activation = _build_activation(
        timezone_name=timezone_name,
        schedule_type=schedule_type,
        interval_seconds=interval_seconds,
        hour=hour,
        minute=minute,
        inbox_rel=inbox["inbox_rel"],
        watch_for_late=bool(sched.get("watch_for_late_data")),
        enabled=False,
        require_fresh_inbox=True,
    )
    _persist_agent_progress(
        db,
        wf,
        instruction=instruction,
        tool_calls=tool_calls,
        timeline=timeline,
        interpreted=interpreted,
        activation=activation,
        status_note="activating",
    )

    kwargs = {
        "instruction": instruction,
        "sales_path": sales_path,
        "inventory_path": inventory_path,
        "timezone_name": timezone_name,
        "schedule_type": schedule_type,
        "interval_seconds": interval_seconds,
        "hour": hour,
        "minute": minute,
        "mapping_overrides": mapping_overrides,
        "run_now": run_now,
        "lookback_days": lookback_days,
        "risk_days": risk_days,
        "interpreted": interpreted,
    }

    if run_async:
        workflow_id = wf.workflow_id

        def _bg() -> None:
            bg = SessionLocal()
            try:
                row = shift_tools.get_workflow_for_user(bg, workflow_id, user_id)
                if not row:
                    return
                _activate_remainder(bg, user_id, row, tool_calls=list(tool_calls), timeline=_timeline_template(), **kwargs)
            except Exception:
                logger.exception("Async Shift activation failed for %s", workflow_id)
                try:
                    row = shift_tools.get_workflow_for_user(bg, workflow_id, user_id)
                    if row:
                        rules = dict(row.rules or {})
                        agent = dict(rules.get("agent") or {})
                        agent["status_note"] = "failed"
                        agent["error"] = "Activation failed during setup"
                        rules["agent"] = agent
                        row.rules = rules
                        bg.commit()
                except Exception:
                    logger.exception("Could not persist activation failure for %s", workflow_id)
            finally:
                bg.close()

        threading.Thread(target=_bg, name=f"shift-activate-{workflow_id[:8]}", daemon=True).start()
        return {
            "workflow_id": wf.workflow_id,
            "status": "activating",
            "decisions_needed": [],
            "tool_calls": tool_calls,
            "timeline": timeline,
            "workflow": wf,
            "run": None,
            "brief": None,
            "activation": activation,
            "inbox": inbox,
            "interpreted": interpreted,
        }

    return _activate_remainder(db, user_id, wf, tool_calls=tool_calls, timeline=timeline, **kwargs)


def _activate_remainder(
    db: Session,
    user_id: int,
    wf: ShiftWorkflow,
    *,
    instruction: str,
    sales_path: str,
    inventory_path: str,
    timezone_name: str,
    schedule_type: str,
    interval_seconds: int,
    hour: int,
    minute: int,
    mapping_overrides: Optional[Dict[str, Dict[str, str]]],
    run_now: bool,
    lookback_days: int,
    risk_days: int,
    interpreted: Dict[str, Any],
    tool_calls: List[Dict[str, Any]],
    timeline: List[Dict[str, Any]],
) -> Dict[str, Any]:
    decisions: List[Dict[str, Any]] = []
    sched = interpreted["schedule"]

    _set_step(timeline, "inspect", "running", "Reading sales and inventory schemas")
    _persist_agent_progress(
        db, wf, instruction=instruction, tool_calls=tool_calls, timeline=timeline, interpreted=interpreted, status_note="inspect"
    )
    sales_schema = shift_tools.inspect_schema(user_id, sales_path)
    inv_schema = shift_tools.inspect_schema(user_id, inventory_path)
    _append_tool_call(
        tool_calls,
        tool="inspect_schema",
        status="completed",
        input_payload={"sales_path": sales_path, "inventory_path": inventory_path},
        result={
            "sales_columns": sales_schema.get("columns"),
            "inventory_columns": inv_schema.get("columns"),
        },
        explanation="Inspected both input schemas.",
    )
    _set_step(timeline, "inspect", "completed", "Schemas loaded")

    _set_step(timeline, "map", "running", "Proposing column mappings")
    _persist_agent_progress(
        db, wf, instruction=instruction, tool_calls=tool_calls, timeline=timeline, interpreted=interpreted, status_note="map"
    )
    proposals = shift_tools.propose_mappings(user_id, wf)
    _append_tool_call(
        tool_calls,
        tool="propose_mappings",
        status="completed",
        result={
            "needs_confirmation": proposals.needs_confirmation,
            "as_of": proposals.as_of,
            "coverage": proposals.coverage,
        },
        explanation="Proposed sales and inventory field mappings.",
    )

    sales_map = {p.canonical: p.source_column for p in proposals.sales if p.source_column}
    inv_map = {p.canonical: p.source_column for p in proposals.inventory if p.source_column}
    if mapping_overrides:
        sales_map.update((mapping_overrides.get("sales") or {}))
        inv_map.update((mapping_overrides.get("inventory") or {}))

    ambiguous = [
        p
        for p in list(proposals.sales) + list(proposals.inventory)
        if p.needs_confirmation or p.ambiguous or not p.source_column
    ]
    as_of_needs = bool((proposals.as_of or {}).get("needs_confirmation"))
    if ambiguous and not mapping_overrides:
        for p in ambiguous:
            decisions.append(
                {
                    "type": "mapping",
                    "canonical": p.canonical,
                    "dataset": p.dataset,
                    "label": p.label,
                    "candidates": p.candidates,
                    "proposed": p.source_column,
                }
            )
    if as_of_needs:
        decisions.append(
            {
                "type": "as_of_date",
                "proposed": (proposals.as_of or {}).get("as_of_date"),
                "reason": (proposals.as_of or {}).get("reason"),
                "candidates": (proposals.as_of or {}).get("candidate_dates") or [],
            }
        )

    if decisions and not mapping_overrides:
        _set_step(timeline, "map", "blocked", "Waiting for mapping / as-of decisions")
        _persist_agent_progress(
            db,
            wf,
            instruction=instruction,
            tool_calls=tool_calls,
            timeline=timeline,
            interpreted=interpreted,
            decisions=decisions,
            status_note="needs_decisions",
        )
        return {
            "workflow_id": wf.workflow_id,
            "status": "needs_decisions",
            "decisions_needed": decisions,
            "tool_calls": tool_calls,
            "timeline": timeline,
            "workflow": wf,
            "proposals": proposals,
            "activation": (wf.rules or {}).get("schedule"),
            "interpreted": interpreted,
        }

    as_of = (proposals.as_of or {}).get("as_of_date")
    body = MappingConfirm(
        sales=sales_map,
        inventory=inv_map,
        lookback_days=lookback_days,
        risk_days=risk_days,
        as_of_date=as_of,
    )
    wf = shift_tools.confirm_mappings(db, user_id, wf, body)
    _append_tool_call(
        tool_calls,
        tool="confirm_mappings",
        status="completed",
        input_payload=body.model_dump(),
        result={"as_of_date": wf.as_of_date, "status": wf.status},
        explanation="Confirmed mappings and as-of date.",
    )
    _set_step(timeline, "map", "completed", f"As-of {wf.as_of_date}")

    _set_step(timeline, "quality", "running")
    _persist_agent_progress(
        db, wf, instruction=instruction, tool_calls=tool_calls, timeline=timeline, interpreted=interpreted, status_note="quality"
    )
    quality = shift_tools.run_quality_checks(user_id, wf)
    q_summary = quality.get("summary") or {}
    _append_tool_call(
        tool_calls,
        tool="run_quality_checks",
        status="completed",
        result={"headline": q_summary.get("headline"), "coverage": quality.get("coverage"), "snapshot": quality.get("snapshot")},
        explanation=q_summary.get("headline") or "Quality checks finished.",
    )
    cov = (quality.get("coverage") or {}).get("status")
    snap = (quality.get("snapshot") or {}).get("status")
    inbox = shift_tools.ensure_workflow_inbox(user_id, wf.workflow_id)
    if cov != "full" or snap != "ok":
        _set_step(
            timeline,
            "quality",
            "blocked",
            (quality.get("coverage") or {}).get("message")
            or (quality.get("snapshot") or {}).get("message")
            or "Inputs not ready",
        )
        activation = _build_activation(
            timezone_name=timezone_name,
            schedule_type=schedule_type,
            interval_seconds=interval_seconds,
            hour=hour,
            minute=minute,
            inbox_rel=inbox["inbox_rel"],
            watch_for_late=bool(sched.get("watch_for_late_data")),
            enabled=False,
            require_fresh_inbox=True,
        )
        _persist_agent_progress(
            db,
            wf,
            instruction=instruction,
            tool_calls=tool_calls,
            timeline=timeline,
            interpreted=interpreted,
            activation=activation,
            status_note="blocked_quality",
        )
        return {
            "workflow_id": wf.workflow_id,
            "status": "blocked_quality",
            "decisions_needed": [],
            "tool_calls": tool_calls,
            "timeline": timeline,
            "workflow": wf,
            "quality": quality,
            "activation": activation,
            "interpreted": interpreted,
        }
    _set_step(timeline, "quality", "completed", "Coverage and snapshot verified")

    run = None
    brief = None
    if run_now:
        _set_step(timeline, "calculate", "running", "Running stockout job")
        _persist_agent_progress(
            db,
            wf,
            instruction=instruction,
            tool_calls=tool_calls,
            timeline=timeline,
            interpreted=interpreted,
            status_note="calculate",
        )
        run, _job = shift_tools.build_and_run_stockout(
            db,
            user_id,
            wf,
            run_async=False,
            triggered_by="shift_agent",
        )
        _append_tool_call(
            tool_calls,
            tool="build_and_run_stockout",
            status="completed" if run.status == "succeeded" else "failed",
            result={"run_id": run.run_id, "job_id": run.job_id, "status": run.status},
            explanation="Executed stockout calculation via DataKru Jobs.",
        )
        if run.status != "succeeded":
            _set_step(timeline, "calculate", "blocked", run.error_message or "Run failed")
            _set_step(timeline, "verify", "blocked", "No verified brief")
            _set_step(timeline, "publish", "blocked", "Not published")
        else:
            _set_step(timeline, "calculate", "completed", f"Job {run.job_id}")
            _set_step(timeline, "verify", "running")
            evidence = dict(run.evidence or {})
            evidence["timeline"] = list(timeline)
            evidence["tool_calls"] = list(tool_calls)
            run.evidence = evidence
            db.commit()
            brief = shift_tools.get_brief(db, user_id, wf, run_id=run.run_id)
            _append_tool_call(
                tool_calls,
                tool="get_brief",
                status="completed",
                result={
                    "as_of_date": brief.get("as_of_date"),
                    "at_risk": [r["product_id"] for r in brief.get("rows", []) if r.get("at_risk")],
                },
                explanation="Verified brief rows and risk flags.",
            )
            _set_step(timeline, "verify", "completed", f"As-of {brief.get('as_of_date')}")
            _set_step(timeline, "publish", "completed", "Brief published")
            evidence = dict(run.evidence or {})
            evidence["timeline"] = list(timeline)
            evidence["tool_calls"] = list(tool_calls)
            run.evidence = evidence
            db.commit()
            brief["timeline"] = list(timeline)
            brief["tool_calls"] = list(tool_calls)
            from app.services.shift import publication

            # Idempotent and never raises: records the watch outcome on the run like every other publish path.
            publication.finalize_verified(db, wf, run)

    activation = _build_activation(
        timezone_name=timezone_name,
        schedule_type=schedule_type,
        interval_seconds=interval_seconds,
        hour=hour,
        minute=minute,
        inbox_rel=inbox["inbox_rel"],
        watch_for_late=bool(sched.get("watch_for_late_data")),
        enabled=True,
        require_fresh_inbox=True,
    )
    _persist_agent_progress(
        db,
        wf,
        instruction=instruction,
        tool_calls=tool_calls,
        timeline=timeline,
        interpreted=interpreted,
        activation=activation,
        status_note="active" if (run is None or run.status == "succeeded") else "failed",
    )

    return {
        "workflow_id": wf.workflow_id,
        "status": "active" if (run is None or run.status == "succeeded") else "failed",
        "decisions_needed": [],
        "tool_calls": tool_calls,
        "timeline": timeline,
        "workflow": wf,
        "run": run,
        "brief": brief,
        "activation": activation,
        "inbox": inbox,
        "interpreted": interpreted,
    }


def _build_activation(
    *,
    timezone_name: str,
    schedule_type: str,
    interval_seconds: int,
    hour: int,
    minute: int,
    inbox_rel: str,
    watch_for_late: bool,
    enabled: bool,
    require_fresh_inbox: bool = True,
) -> Dict[str, Any]:
    from app.services.shift.scheduler import compute_next_run_at

    next_run = compute_next_run_at(
        schedule_type=schedule_type,
        interval_seconds=interval_seconds,
        hour=hour,
        minute=minute,
        timezone_name=timezone_name,
    )
    return {
        "enabled": enabled,
        "paused": not enabled,
        "schedule_type": schedule_type,
        "interval_seconds": int(interval_seconds),
        "hour": int(hour),
        "minute": int(minute),
        "timezone": timezone_name,
        "local_time": f"{int(hour):02d}:{int(minute):02d}",
        "inbox_rel": inbox_rel,
        "sales_filename": "sales.csv",
        "inventory_filename": "inventory.csv",
        "require_fresh_inbox": require_fresh_inbox,
        "watch_for_late_data": watch_for_late,
        "max_retries": 3,
        "retry_count": 0,
        "next_run_at": next_run,
        "last_run_at": None,
        "last_slot_id": None,
        "last_error": None,
    }


def set_schedule_paused(db: Session, workflow: ShiftWorkflow, paused: bool) -> ShiftWorkflow:
    rules = dict(workflow.rules or {})
    schedule = dict(rules.get("schedule") or {})
    schedule["paused"] = paused
    schedule["enabled"] = not paused
    if paused:
        # A paused schedule has no pending check; resume recomputes it.
        schedule["next_run_at"] = None
    if not paused:
        from app.services.shift.scheduler import compute_next_run_at, schedule_int

        schedule["next_run_at"] = compute_next_run_at(
            schedule_type=schedule.get("schedule_type") or "cron_daily",
            interval_seconds=int(schedule.get("interval_seconds") or 30),
            hour=schedule_int(schedule, "hour", 9),
            minute=schedule_int(schedule, "minute", 0),
            timezone_name=schedule.get("timezone") or "Asia/Kolkata",
        )
    rules["schedule"] = schedule
    workflow.rules = rules
    db.commit()
    db.refresh(workflow)
    return workflow


def enable_schedule(
    db: Session,
    workflow: ShiftWorkflow,
    *,
    timezone_name: str = "Asia/Kolkata",
    schedule_type: str = "cron_daily",
    interval_seconds: int = 30,
    hour: int = 9,
    minute: int = 0,
) -> ShiftWorkflow:
    """Turn a one-time (unscheduled) workflow into a continuous one.

    Builds the same schedule record activation creates, backed by the workflow inbox.
    The next check waits for a delivered sales+inventory batch.
    """
    if schedule_type not in ("interval", "cron_daily"):
        schedule_type = "cron_daily"
    inbox = shift_tools.ensure_workflow_inbox(workflow.user_id, workflow.workflow_id)
    activation = _build_activation(
        timezone_name=timezone_name or "Asia/Kolkata",
        schedule_type=schedule_type,
        interval_seconds=int(interval_seconds),
        hour=int(hour),
        minute=int(minute),
        inbox_rel=inbox["inbox_rel"],
        watch_for_late=False,
        enabled=True,
        require_fresh_inbox=True,
    )
    rules = dict(workflow.rules or {})
    rules["schedule"] = activation
    workflow.rules = rules
    db.commit()
    db.refresh(workflow)
    return workflow
