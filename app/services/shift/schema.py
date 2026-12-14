"""Additive, idempotent Shift schema upgrades (columns that ``create_all`` cannot add to an existing table)."""

from __future__ import annotations

import logging

from sqlalchemy import inspect, text

logger = logging.getLogger(__name__)

# table -> [(column, DDL type/default)]
_ADDITIVE_COLUMNS = {
    "shift_llm_usage": [
        ("occurrences", "INTEGER NOT NULL DEFAULT 1"),
        ("blocked_attempts", "INTEGER NOT NULL DEFAULT 0"),
    ],
    "shift_workflows": [
        ("name", "VARCHAR(120) NULL"),
        ("archived_at", "DATETIME NULL"),
    ],
}


def ensure_shift_schema(engine) -> list:
    """Add missing columns. Never drops, renames or rewrites anything. Returns the columns it added."""
    added = []
    insp = inspect(engine)
    for table, columns in _ADDITIVE_COLUMNS.items():
        if not insp.has_table(table):
            continue  # create_all creates the whole table with every column
        have = {c["name"] for c in insp.get_columns(table)}
        for name, ddl in columns:
            if name in have:
                continue
            with engine.begin() as conn:
                conn.execute(text(f"ALTER TABLE {table} ADD COLUMN {name} {ddl}"))
            added.append(f"{table}.{name}")
            logger.info("Shift schema: added %s.%s", table, name)
    return added
