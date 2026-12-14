"""Context-aware "Ask Shift" suggestions, built only from the selected verified brief.

Deterministic and free: no model call, nothing invented. Every product named here comes from the rows of the
brief being shown, so the suggestions change when the user opens a historical brief. Each phrase is worded so
the rules router (the always-available fallback) and the model router both map it to a supported tool.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from sqlalchemy.orm import Session

from app.models.shift import ShiftWorkflow
from app.services.shift import tools as shift_tools

MAX_SUGGESTIONS = 4
COVER_TARGET_DAYS = 14


def _q(text: str, kind: str = "question") -> Dict[str, str]:
    return {"text": text, "kind": kind}


def _watching(workflow: ShiftWorkflow, product_id: str, threshold: float) -> bool:
    for w in (workflow.rules or {}).get("watches") or []:
        if (
            str(w.get("product_id", "")).upper() == product_id.upper()
            and abs(float(w.get("threshold_days") or 0) - threshold) < 1e-9
            and w.get("status") != "deleted"
        ):
            return True
    return False


def build_suggestions(db: Session, user_id: int, workflow: ShiftWorkflow, run_id: Optional[str] = None) -> Dict[str, Any]:
    brief = shift_tools.get_brief(db, user_id, workflow, run_id=run_id)
    rows: List[Dict[str, Any]] = brief.get("rows") or []
    if not rows or brief.get("status") == "empty":
        return {"run_id": brief.get("run_id") or None, "context": "empty", "suggestions": []}

    known = {str(r.get("product_id")): r for r in rows if r.get("product_id") is not None}
    diff = brief.get("diff") or {}
    has_previous = bool(brief.get("previous_run_id")) and not brief.get("is_first_brief")
    newly = [p for p in diff.get("newly_at_risk") or [] if p in known]
    cleared = [p for p in diff.get("cleared_risk") or [] if p in known]
    at_risk = sorted((r for r in rows if r.get("at_risk")), key=lambda r: (r.get("days_remaining") is None, r.get("days_remaining") or 0))
    incomplete = [r for r in rows if r.get("incomplete")]
    risk_days = float(brief.get("risk_days") or workflow.risk_days or 7)

    out: List[Dict[str, str]] = []
    context: str

    def unassessable_group() -> List[Dict[str, str]]:
        return [
            _q("Which products cannot be assessed?"),
            _q("What information is missing?"),
            _q("How can I fix the source data?"),
        ]

    if newly:
        context = "newly_at_risk"
        p = newly[0]
        out += [_q(f"Why did {p} become a risk?"), _q(f"How many extra units does {p} need for {COVER_TARGET_DAYS} days of cover?")]
        if not _watching(workflow, p, risk_days):
            out.append(_q(f"Notify me when {p} reaches {risk_days:g} days of cover.", "watch"))
    elif cleared:
        context = "recovered"
        p = cleared[0]
        out.append(_q(f"Why did {p} recover?"))
        out.append(_q("What changed since yesterday?"))
        out.append(_q("Which products still need attention?") if at_risk else _q("Which products are closest to the threshold?"))
    elif incomplete and not at_risk:
        context = "incomplete"
        out += unassessable_group()
    elif at_risk:
        context = "at_risk"
        p = str(at_risk[0].get("product_id"))
        out += [_q(f"Why is {p} at risk?"), _q(f"How many extra units does {p} need for {COVER_TARGET_DAYS} days of cover?")]
        if not _watching(workflow, p, risk_days):
            out.append(_q(f"Notify me when {p} reaches {risk_days:g} days of cover.", "watch"))
    else:
        context = "none_at_risk"
        if has_previous:
            out.append(_q("What improved?"))
        out += [_q("Which products are closest to the threshold?"), _q("Show me the evidence.")]

    if incomplete and context != "incomplete":
        out.append(_q("Which products cannot be assessed?"))
    if len(out) < 2:
        out.append(_q("Show me the evidence."))

    seen, unique = set(), []
    for item in out:
        if item["text"] not in seen:
            seen.add(item["text"])
            unique.append(item)
    return {
        "run_id": brief.get("run_id"),
        "as_of_date": brief.get("as_of_date"),
        "context": context,
        "suggestions": unique[:MAX_SUGGESTIONS],
    }
