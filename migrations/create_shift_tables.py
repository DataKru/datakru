"""
Create Shift workflow tables (shift_workflows, shift_runs, shift_llm_usage).

Usage:
    python migrations/create_shift_tables.py
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.database import Base, engine
from app.models.shift import ShiftLLMUsage, ShiftRun, ShiftWorkflow  # noqa: F401
from app.models.user import User  # noqa: F401 — ensure users table is known to metadata


def ensure_ledger_columns():
    """Idempotent: add the roll-up columns to a ledger table created by an earlier build of this change."""
    from sqlalchemy import inspect, text

    names = {c["name"] for c in inspect(engine).get_columns("shift_llm_usage")}
    with engine.begin() as conn:
        if "occurrences" not in names:
            conn.execute(text("ALTER TABLE shift_llm_usage ADD COLUMN occurrences INTEGER NOT NULL DEFAULT 1"))
        if "blocked_attempts" not in names:
            conn.execute(text("ALTER TABLE shift_llm_usage ADD COLUMN blocked_attempts INTEGER NOT NULL DEFAULT 0"))


def create_shift_tables():
    print("Creating Shift tables...")
    ShiftWorkflow.__table__.create(bind=engine, checkfirst=True)
    ShiftRun.__table__.create(bind=engine, checkfirst=True)
    ShiftLLMUsage.__table__.create(bind=engine, checkfirst=True)  # additive; no existing data is touched
    ensure_ledger_columns()
    print("Done: shift_workflows, shift_runs, shift_llm_usage")


if __name__ == "__main__":
    create_shift_tables()
