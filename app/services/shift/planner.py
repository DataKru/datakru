"""Shift goal planner — matches the v1 stockout outcome and emits a reviewable plan."""

from __future__ import annotations

from typing import List

from app.schemas.shift import PlanResponse, PlanStep

STOCKOUT_OUTCOME = "seven_day_stockout_risk"

_STOCKOUT_KEYWORDS = (
    "stockout",
    "stock out",
    "run out",
    "runout",
    "inventory",
    "days of stock",
    "days remaining",
    "seven days",
    "7 days",
    "next week",
    "sales and inventory",
    "units sold",
)


def match_stockout_goal(goal: str) -> bool:
    text = (goal or "").lower()
    if not text.strip():
        return False
    hits = sum(1 for kw in _STOCKOUT_KEYWORDS if kw in text)
    # Explicit product phrasing from the first-release outcome
    if "sales" in text and "inventory" in text:
        return True
    return hits >= 2


def build_stockout_plan(
    *,
    sales_path: str | None = None,
    inventory_path: str | None = None,
    lookback_days: int = 7,
    risk_days: int = 7,
) -> PlanResponse:
    supported = True
    questions: List[str] = []
    if not sales_path:
        questions.append("Which sales file should Shift use?")
    if not inventory_path:
        questions.append("Which inventory snapshot should Shift use?")

    steps = [
        PlanStep(
            step="inspect",
            description="Inspect sales and inventory schemas and propose column mappings.",
            tool="inspect_schema",
        ),
        PlanStep(
            step="confirm_mappings",
            description=(
                "Confirm product ID, sale date, units sold, stock quantity, "
                "and inventory as-of date mappings."
            ),
            tool="confirm_mappings",
        ),
        PlanStep(
            step="quality",
            description=(
                "Run quality checks for missing IDs, invalid quantities/dates, "
                "duplicate grain rows, and unmatched products."
            ),
            tool="run_quality_checks",
        ),
        PlanStep(
            step="standardize_and_join",
            description=(
                f"Standardize inputs, aggregate sales over a {lookback_days}-day baseline, "
                "join the inventory snapshot, and compute average daily units sold, "
                f"days of stock remaining, and {risk_days}-day stockout risk."
            ),
            tool="build_and_run_stockout",
        ),
        PlanStep(
            step="brief",
            description="Rank at-risk products with plain-language explanations and evidence links.",
            tool="get_brief",
        ),
    ]

    summary = (
        f"Use sales + inventory to flag products that could run out within {risk_days} days, "
        f"using a {lookback_days}-day sales-rate baseline. Distinguishes missing sales from zero sales."
    )

    return PlanResponse(
        matched_outcome=STOCKOUT_OUTCOME,
        supported=supported,
        summary=summary,
        steps=steps,
        questions=questions,
    )


def interpret_goal(goal: str) -> PlanResponse:
    if match_stockout_goal(goal):
        return build_stockout_plan()
    return PlanResponse(
        matched_outcome=None,
        supported=False,
        summary=(
            "Shift v1 supports one outcome: use sales and inventory files to show which "
            "products could run out in the next seven days and why."
        ),
        steps=[],
        questions=[
            "Try a goal like: 'Use my sales and inventory files to show which products "
            "could run out in the next seven days.'"
        ],
    )
