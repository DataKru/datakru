"""Shift continuous agent — interpret instruction, call real tools, record outcomes."""

from __future__ import annotations

import json
import logging
import os
import re
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

from sqlalchemy.orm import Session

from app.models.shift import ShiftWorkflow
from app.schemas.shift import MappingConfirm
from app.services.shift import tools as shift_tools
from app.services.shift.planner import interpret_goal, match_stockout_goal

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


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _iso(dt: Optional[datetime] = None) -> str:
    return (dt or _utcnow()).isoformat()


def interpret_instruction(instruction: str) -> Dict[str, Any]:
    """
    Interpret a natural-language Shift instruction.

    Uses an LLM when OPENAI_API_KEY / SHIFT_LLM_API_KEY is set; otherwise a
    deterministic stockout interpreter. Always returns structured decisions.
    """
    text = (instruction or "").strip() or DEFAULT_INSTRUCTION
    plan = interpret_goal(text)
    hour, minute = 9, 0
    m = re.search(r"\bat\s+(\d{1,2})(?::(\d{2}))?\s*(am|pm)?\b", text, re.I)
    if m:
        hour = int(m.group(1))
        minute = int(m.group(2) or 0)
        ampm = (m.group(3) or "").lower()
        if ampm == "pm" and hour < 12:
            hour += 12
        if ampm == "am" and hour == 12:
            hour = 0
    risk_days = 7
    m_risk = re.search(r"next\s+(\d+)\s+days?", text, re.I)
    if m_risk:
        risk_days = max(1, min(365, int(m_risk.group(1))))
    lookback_days = risk_days
    late = bool(re.search(r"\blate\b|\bfresh\b|\bstale\b|\bmissing\b", text, re.I))

    llm_note = None
    api_key = os.getenv("SHIFT_LLM_API_KEY") or os.getenv("OPENAI_API_KEY") or os.getenv("ATLAS_LLM_API_KEY")
    if api_key:
        try:
            from openai import OpenAI

            client = OpenAI(api_key=api_key, base_url=os.getenv("SHIFT_LLM_BASE_URL") or None)
            model = os.getenv("SHIFT_LLM_MODEL", os.getenv("ATLAS_LLM_MODEL", "gpt-4o-mini"))
            prompt = (
                "Extract JSON with keys supported(bool), hour(int 0-23), minute(int), "
                "risk_days(int), lookback_days(int), watch_for_late_data(bool), summary(str) "
                f"from this Shift instruction:\n{text}"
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
            hour = int(parsed.get("hour", hour))
            minute = int(parsed.get("minute", minute))
            risk_days = int(parsed.get("risk_days", risk_days))
            lookback_days = int(parsed.get("lookback_days", lookback_days))
            late = bool(parsed.get("watch_for_late_data", late))
            llm_note = parsed.get("summary")
            plan = interpret_goal(text)
            if parsed.get("supported") is False:
                plan.supported = False
        except Exception as exc:
            logger.info("Shift LLM interpret fallback to rules: %s", exc)
            llm_note = f"LLM unavailable ({exc}); used rule-based interpreter."

    return {
        "instruction": text,
        "supported": bool(plan.supported and match_stockout_goal(text)),
        "matched_outcome": plan.matched_outcome,
        "summary": llm_note or plan.summary,
        "plan": plan.model_dump() if hasattr(plan, "model_dump") else plan.dict(),
        "schedule": {
            "hour": hour,
            "minute": minute,
            "timezone": "Asia/Kolkata",
            "risk_days": risk_days,
            "lookback_days": lookback_days,
            "watch_for_late_data": late,
        },
        "interpreter": "llm" if llm_note and not str(llm_note).startswith("LLM unavailable") else "rules",
        "decisions_needed": [],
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


def activate_continuous_workflow(
    db: Session,
    user_id: int,
    *,
    instruction: str,
    sales_path: str,
    inventory_path: str,
    timezone_name: str = "Asia/Kolkata",
    schedule_type: str = "interval",
    interval_seconds: int = 30,
    hour: Optional[int] = None,
    minute: Optional[int] = None,
    mapping_overrides: Optional[Dict[str, Dict[str, str]]] = None,
    run_now: bool = True,
    run_async: bool = False,
) -> Dict[str, Any]:
    """
    One activation: interpret → inspect → map → quality → run → save schedule.

    Returns workflow, tool_calls, timeline, and any decisions still needed.
    """
    interpreted = interpret_instruction(instruction)
    if not interpreted["supported"]:
        raise ValueError("Shift only supports seven-day sales+inventory stockout workflows in this release.")

    sched = interpreted["schedule"]
    hour = hour if hour is not None else sched["hour"]
    minute = minute if minute is not None else sched["minute"]
    lookback_days = int(sched["lookback_days"])
    risk_days = int(sched["risk_days"])

    tool_calls: List[Dict[str, Any]] = []
    timeline = _timeline_template()
    decisions: List[Dict[str, Any]] = []

    _append_tool_call(
        tool_calls,
        tool="interpret_instruction",
        status="completed",
        input_payload={"instruction": instruction},
        result={"interpreter": interpreted["interpreter"], "schedule": sched},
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
    _append_tool_call(
        tool_calls,
        tool="create_workflow",
        status="completed",
        input_payload={"sales_path": sales_path, "inventory_path": inventory_path},
        result={"workflow_id": wf.workflow_id},
        explanation="Saved a reusable Shift workflow for this instruction.",
    )

    _set_step(timeline, "inspect", "running", "Reading sales and inventory schemas")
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
        rules = dict(wf.rules or {})
        rules["agent"] = {
            "instruction": instruction,
            "tool_calls": tool_calls,
            "timeline": timeline,
            "decisions_needed": decisions,
            "interpreted": interpreted,
        }
        wf.rules = rules
        db.commit()
        db.refresh(wf)
        return {
            "workflow_id": wf.workflow_id,
            "status": "needs_decisions",
            "decisions_needed": decisions,
            "tool_calls": tool_calls,
            "timeline": timeline,
            "workflow": wf,
            "proposals": proposals,
            "activation": None,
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
    quality = shift_tools.run_quality_checks(user_id, wf)
    q_summary = (quality.get("summary") or {})
    _append_tool_call(
        tool_calls,
        tool="run_quality_checks",
        status="completed",
        result={"headline": q_summary.get("headline"), "coverage": quality.get("coverage"), "snapshot": quality.get("snapshot")},
        explanation=q_summary.get("headline") or "Quality checks finished.",
    )
    cov = (quality.get("coverage") or {}).get("status")
    snap = (quality.get("snapshot") or {}).get("status")
    if cov != "full" or snap != "ok":
        _set_step(
            timeline,
            "quality",
            "blocked",
            (quality.get("coverage") or {}).get("message")
            or (quality.get("snapshot") or {}).get("message")
            or "Inputs not ready",
        )
        rules = dict(wf.rules or {})
        rules["agent"] = {
            "instruction": instruction,
            "tool_calls": tool_calls,
            "timeline": timeline,
            "decisions_needed": [],
            "interpreted": interpreted,
        }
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
        rules["schedule"] = activation
        wf.rules = rules
        db.commit()
        db.refresh(wf)
        return {
            "workflow_id": wf.workflow_id,
            "status": "blocked_quality",
            "decisions_needed": [],
            "tool_calls": tool_calls,
            "timeline": timeline,
            "workflow": wf,
            "quality": quality,
            "activation": activation,
        }
    _set_step(timeline, "quality", "completed", "Coverage and snapshot verified")

    run = None
    brief = None
    if run_now:
        _set_step(timeline, "calculate", "running", "Running stockout job")
        run, _job = shift_tools.build_and_run_stockout(
            db,
            user_id,
            wf,
            run_async=run_async,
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
            if run.evidence is None:
                run.evidence = {}
            evidence = dict(run.evidence or {})
            evidence["timeline"] = timeline
            evidence["tool_calls"] = tool_calls
            run.evidence = evidence
            db.commit()

    inbox = shift_tools.ensure_workflow_inbox(user_id, wf.workflow_id)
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
    rules = dict(wf.rules or {})
    rules["agent"] = {
        "instruction": instruction,
        "tool_calls": tool_calls,
        "timeline": timeline,
        "decisions_needed": [],
        "interpreted": interpreted,
    }
    rules["schedule"] = activation
    wf.rules = rules
    db.commit()
    db.refresh(wf)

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
    if not paused:
        from app.services.shift.scheduler import compute_next_run_at

        schedule["next_run_at"] = compute_next_run_at(
            schedule_type=schedule.get("schedule_type") or "interval",
            interval_seconds=int(schedule.get("interval_seconds") or 30),
            hour=int(schedule.get("hour") or 9),
            minute=int(schedule.get("minute") or 0),
            timezone_name=schedule.get("timezone") or "Asia/Kolkata",
        )
    rules["schedule"] = schedule
    workflow.rules = rules
    db.commit()
    db.refresh(workflow)
    return workflow
