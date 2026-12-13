"""
Create Shift workflow tables (shift_workflows, shift_runs, shift_llm_usage, shift_notifications).

Usage:
    python migrations/create_shift_tables.py
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.database import Base, engine
from app.models.shift import ShiftLLMUsage, ShiftNotification, ShiftRun, ShiftWorkflow  # noqa: F401
from app.models.user import User  # noqa: F401 — ensure users table is known to metadata


def ensure_ledger_columns():
    """Idempotent additive column upgrades (usage roll-up columns, workflow name/archive)."""
    from app.services.shift.schema import ensure_shift_schema

    return ensure_shift_schema(engine)


def create_shift_tables():
    print("Creating Shift tables...")
    ShiftWorkflow.__table__.create(bind=engine, checkfirst=True)
    ShiftRun.__table__.create(bind=engine, checkfirst=True)
    ShiftLLMUsage.__table__.create(bind=engine, checkfirst=True)  # additive; no existing data is touched
    ShiftNotification.__table__.create(bind=engine, checkfirst=True)
    added = ensure_ledger_columns()
    print("Done: shift_workflows, shift_runs, shift_llm_usage, shift_notifications", "| added columns:", added or "none")


if __name__ == "__main__":
    create_shift_tables()
