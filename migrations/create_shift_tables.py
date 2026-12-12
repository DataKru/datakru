"""
Create Shift workflow tables (shift_workflows, shift_runs).

Usage:
    python migrations/create_shift_tables.py
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.database import Base, engine
from app.models.shift import ShiftRun, ShiftWorkflow  # noqa: F401
from app.models.user import User  # noqa: F401 — ensure users table is known to metadata


def create_shift_tables():
    print("Creating Shift tables...")
    ShiftWorkflow.__table__.create(bind=engine, checkfirst=True)
    ShiftRun.__table__.create(bind=engine, checkfirst=True)
    print("Done: shift_workflows, shift_runs")


if __name__ == "__main__":
    create_shift_tables()
