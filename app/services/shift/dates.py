"""As-of date inference and sales-window coverage for Shift stockout."""

from __future__ import annotations

from typing import Any, Dict, List, Optional, Sequence

import pandas as pd

SAMPLE_AS_OF_DATE = "2026-03-07"

_DATE_HINTS = (
    "inventory_as_of",
    "as_of",
    "asof",
    "as_of_date",
    "snapshot_date",
    "snapshotdate",
    "inventory_date",
    "stock_date",
    "date",
)


def _normalize(name: str) -> str:
    return "".join(ch for ch in (name or "").lower() if ch.isalnum())


def guess_inventory_date_column(columns: Sequence[str]) -> Optional[str]:
    norms = {_normalize(c): c for c in columns}
    for hint in _DATE_HINTS:
        key = _normalize(hint)
        if key in norms:
            return norms[key]
    # Fuzzy contains
    for col in columns:
        n = _normalize(col)
        if "snapshot" in n or "asof" in n or n.endswith("date"):
            return col
    return None


def infer_as_of_from_inventory(
    df: pd.DataFrame,
    *,
    date_column: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Infer a single as-of date from an inventory snapshot.

    Returns:
      as_of_date: YYYY-MM-DD or None
      needs_confirmation: bool
      reason: str
      candidate_dates: list[str]
      date_column: str | None
    """
    col = date_column or guess_inventory_date_column(list(df.columns))
    if not col or col not in df.columns:
        return {
            "as_of_date": None,
            "needs_confirmation": True,
            "reason": "No inventory snapshot date column found. Enter the as-of date before running.",
            "candidate_dates": [],
            "date_column": None,
        }

    parsed = pd.to_datetime(df[col], errors="coerce")
    valid = parsed.dropna()
    if valid.empty:
        return {
            "as_of_date": None,
            "needs_confirmation": True,
            "reason": f"Column '{col}' has no parseable dates. Enter the as-of date before running.",
            "candidate_dates": [],
            "date_column": col,
        }

    unique_days = sorted({pd.Timestamp(v).normalize().date().isoformat() for v in valid})
    if len(unique_days) == 1:
        return {
            "as_of_date": unique_days[0],
            "needs_confirmation": False,
            "reason": f"Inferred as-of date {unique_days[0]} from '{col}'.",
            "candidate_dates": unique_days,
            "date_column": col,
        }

    # Prefer the latest snapshot day when multiple are present
    latest = unique_days[-1]
    return {
        "as_of_date": latest,
        "needs_confirmation": True,
        "reason": (
            f"Inventory has {len(unique_days)} snapshot dates in '{col}'. "
            f"Using the latest ({latest}); confirm or change before running."
        ),
        "candidate_dates": unique_days[-10:],
        "date_column": col,
    }


def lookback_bounds(as_of_date: str, lookback_days: int) -> Dict[str, str]:
    end = pd.Timestamp(as_of_date).normalize()
    start = end - pd.Timedelta(days=int(lookback_days) - 1)
    return {"start": str(start.date()), "end": str(end.date())}


def validate_sales_coverage(
    sales_df: pd.DataFrame,
    *,
    date_column: str,
    as_of_date: str,
    lookback_days: int,
) -> Dict[str, Any]:
    """Assess whether sales cover the intended lookback window. Unknown stays unknown."""
    bounds = lookback_bounds(as_of_date, lookback_days)
    if date_column not in sales_df.columns:
        return {
            "status": "unknown",
            "message": f"Sales date column '{date_column}' is missing; coverage cannot be verified.",
            "lookback_start": bounds["start"],
            "lookback_end": bounds["end"],
            "sales_min_date": None,
            "sales_max_date": None,
            "rows_in_window": None,
        }

    parsed = pd.to_datetime(sales_df[date_column], errors="coerce")
    valid = parsed.dropna()
    if valid.empty:
        return {
            "status": "unknown",
            "message": "Sales dates could not be parsed; coverage is unknown.",
            "lookback_start": bounds["start"],
            "lookback_end": bounds["end"],
            "sales_min_date": None,
            "sales_max_date": None,
            "rows_in_window": 0,
        }

    start = pd.Timestamp(bounds["start"])
    end = pd.Timestamp(bounds["end"])
    in_window = valid[(valid >= start) & (valid <= end)]
    # Whole-file first/last dates alone do NOT prove window coverage — only in-window dates.
    file_min = str(pd.Timestamp(valid.min()).date())
    file_max = str(pd.Timestamp(valid.max()).date())
    rows_in_window = int(len(in_window))
    window_min = str(pd.Timestamp(in_window.min()).date()) if rows_in_window else None
    window_max = str(pd.Timestamp(in_window.max()).date()) if rows_in_window else None

    if rows_in_window == 0:
        status = "empty"
        message = (
            f"No sales rows fall in the lookback window {bounds['start']} → {bounds['end']}. "
            f"The export spans {file_min} → {file_max}, which does not prove coverage. "
            "Refresh sales or confirm the as-of date."
        )
    elif window_min == bounds["start"] and window_max == bounds["end"]:
        status = "full"
        message = (
            f"Sales include rows on both ends of the lookback window "
            f"{bounds['start']} → {bounds['end']} ({rows_in_window} rows in window)."
        )
    else:
        status = "partial"
        message = (
            f"Sales have {rows_in_window} row(s) in {bounds['start']} → {bounds['end']}, "
            f"but in-window dates only reach {window_min} → {window_max}. "
            "First/last dates of the whole export do not prove full coverage."
        )

    return {
        "status": status,
        "message": message,
        "lookback_start": bounds["start"],
        "lookback_end": bounds["end"],
        "sales_min_date": window_min or file_min,
        "sales_max_date": window_max or file_max,
        "file_min_date": file_min,
        "file_max_date": file_max,
        "rows_in_window": rows_in_window,
    }


def validate_inventory_snapshot_date(
    inventory_df: pd.DataFrame,
    *,
    date_column: str,
    as_of_date: str,
) -> Dict[str, Any]:
    if date_column not in inventory_df.columns:
        return {
            "status": "unknown",
            "message": f"Inventory date column '{date_column}' is missing; snapshot freshness is unknown.",
            "as_of_date": as_of_date,
        }
    parsed = pd.to_datetime(inventory_df[date_column], errors="coerce").dropna()
    if parsed.empty:
        return {
            "status": "unknown",
            "message": "Inventory snapshot dates could not be parsed.",
            "as_of_date": as_of_date,
        }
    days = {pd.Timestamp(v).normalize().date().isoformat() for v in parsed}
    if as_of_date in days:
        return {
            "status": "ok",
            "message": f"Inventory includes the selected as-of date {as_of_date}.",
            "as_of_date": as_of_date,
        }
    latest = max(days)
    return {
        "status": "mismatch",
        "message": (
            f"Selected as-of {as_of_date} is not present in the inventory snapshot "
            f"(latest observed {latest}). Confirm the date or replace the file."
        ),
        "as_of_date": as_of_date,
        "observed_dates": sorted(days)[-10:],
    }
