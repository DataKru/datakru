"""Stockout risk metrics — pure pandas calculations for Shift."""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import pandas as pd


def parse_as_of(as_of_date: Optional[str]) -> pd.Timestamp:
    if as_of_date:
        ts = pd.to_datetime(as_of_date, errors="coerce")
        if pd.isna(ts):
            raise ValueError(f"Invalid as_of_date: {as_of_date}")
        return pd.Timestamp(ts).normalize()
    return pd.Timestamp(datetime.utcnow().date())


def lookback_window(as_of: pd.Timestamp, lookback_days: int) -> Tuple[pd.Timestamp, pd.Timestamp]:
    end = as_of.normalize()
    start = end - pd.Timedelta(days=lookback_days - 1)
    return start, end


def compute_stockout_brief(
    sales: pd.DataFrame,
    inventory: pd.DataFrame,
    *,
    lookback_days: int = 7,
    risk_days: int = 7,
    as_of_date: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Expects canonical columns already applied:
      sales: product_id, sale_date, units_sold
      inventory: product_id, stock_quantity, inventory_as_of
    """
    required_sales = {"product_id", "sale_date", "units_sold"}
    required_inv = {"product_id", "stock_quantity", "inventory_as_of"}
    missing_s = required_sales - set(sales.columns)
    missing_i = required_inv - set(inventory.columns)
    if missing_s:
        raise ValueError(f"Sales missing required columns: {sorted(missing_s)}")
    if missing_i:
        raise ValueError(f"Inventory missing required columns: {sorted(missing_i)}")
    if inventory.empty:
        raise ValueError("Inventory file has no rows")

    as_of = parse_as_of(as_of_date)
    # Prefer inventory snapshot date when as_of not explicitly set
    if not as_of_date:
        inv_dates = pd.to_datetime(inventory["inventory_as_of"], errors="coerce")
        if inv_dates.notna().any():
            as_of = pd.Timestamp(inv_dates.max()).normalize()

    start, end = lookback_window(as_of, lookback_days)
    as_of_day = str(as_of.date())

    sales_work = sales.copy()
    sales_work["product_id"] = sales_work["product_id"].astype(str)
    sales_work["sale_date"] = pd.to_datetime(sales_work["sale_date"], errors="coerce")
    sales_work["units_sold"] = pd.to_numeric(sales_work["units_sold"], errors="coerce")

    inv_work = inventory.copy()
    inv_work["product_id"] = inv_work["product_id"].astype(str)
    inv_work["stock_quantity"] = pd.to_numeric(inv_work["stock_quantity"], errors="coerce")
    inv_work["inventory_as_of"] = pd.to_datetime(inv_work["inventory_as_of"], errors="coerce")

    # Use ONLY rows for the selected as-of snapshot — never a newer/older day.
    inv_for_as_of = inv_work[inv_work["inventory_as_of"].notna() & (inv_work["inventory_as_of"] == as_of)]
    if inv_for_as_of.empty:
        observed = sorted(
            {
                pd.Timestamp(v).normalize().date().isoformat()
                for v in inv_work["inventory_as_of"].dropna()
            }
        )
        observed_note = f" Observed snapshot dates: {', '.join(observed[-10:])}." if observed else ""
        raise ValueError(
            f"No inventory snapshot rows for as-of {as_of_day}.{observed_note} "
            "Replace the inventory file or confirm the as-of date."
        )
    # If duplicate product rows exist on the same snapshot day, keep the last row.
    inv_latest = inv_for_as_of.drop_duplicates(subset=["product_id"], keep="last")

    in_window = sales_work[
        sales_work["sale_date"].notna()
        & (sales_work["sale_date"] >= start)
        & (sales_work["sale_date"] <= end)
    ]
    # Products that appear in the window (even with null/zero units)
    products_with_sales_rows = set(in_window["product_id"].unique())

    agg = (
        in_window.groupby("product_id", as_index=False)["units_sold"]
        .sum(min_count=1)  # all-null → NaN, not 0
        .rename(columns={"units_sold": "units_in_window"})
    )

    merged = inv_latest.merge(agg, on="product_id", how="left")
    # Indicator: had any sales rows in window
    merged["had_sales_rows"] = merged["product_id"].isin(products_with_sales_rows)

    rows: List[Dict[str, Any]] = []
    for _, r in merged.iterrows():
        product_id = str(r["product_id"])
        stock = r["stock_quantity"]
        stock_val = float(stock) if pd.notna(stock) else None
        units = r["units_in_window"]
        had_rows = bool(r["had_sales_rows"])

        incomplete = False
        sales_rate: Optional[float] = None
        days_remaining: Optional[float] = None
        at_risk = False

        sales_status = "ok"
        if stock_val is None:
            incomplete = True
            sales_status = "invalid"
            explanation = (
                f"{product_id}: stock on hand is missing, so Shift cannot make a confident recommendation."
            )
        elif not had_rows:
            # Missing sales (no rows) — distinct from zero sales
            incomplete = True
            sales_status = "missing"
            explanation = (
                f"{product_id}: no sales in the {lookback_days}-day window ending {end.date()}; "
                f"stock on hand is {stock_val:g}. Missing sales data is not treated as zero demand."
            )
        elif pd.isna(units):
            incomplete = True
            sales_status = "invalid"
            explanation = (
                f"{product_id}: sales rows exist in the lookback window but units sold are invalid; "
                f"stock on hand is {stock_val:g}."
            )
        else:
            units_f = float(units)
            sales_rate = units_f / float(lookback_days)
            if sales_rate <= 0:
                incomplete = True
                sales_status = "zero"
                explanation = (
                    f"{product_id}: recorded zero units sold over {lookback_days} days "
                    f"(not missing data); stock on hand is {stock_val:g}. "
                    "Zero demand cannot produce a confident stockout estimate."
                )
            else:
                days_remaining = stock_val / sales_rate
                at_risk = days_remaining < float(risk_days)
                if at_risk:
                    explanation = (
                        f"{product_id}: stock {stock_val:g} at {sales_rate:.2f} units/day "
                        f"leaves about {days_remaining:.1f} days of cover "
                        f"(below the {risk_days}-day threshold)."
                    )
                else:
                    explanation = (
                        f"{product_id}: stock {stock_val:g} at {sales_rate:.2f} units/day "
                        f"leaves about {days_remaining:.1f} days of cover."
                    )

        row_out: Dict[str, Any] = {
            "product_id": product_id,
            "stock_on_hand": stock_val,
            "sales_rate": None if sales_rate is None else round(sales_rate, 4),
            "days_remaining": None if days_remaining is None else round(float(days_remaining), 2),
            "at_risk": bool(at_risk),
            "incomplete": bool(incomplete),
            "sales_status": sales_status,
            "explanation": explanation,
        }
        # Preserve the original window total for exact restock math (Ask Shift).
        if sales_status in ("ok", "zero") and not pd.isna(units):
            row_out["units_sold_in_window"] = float(units)
        rows.append(row_out)

    # Rank: at-risk first by days_remaining asc, then incomplete, then the rest
    def sort_key(row: Dict[str, Any]):
        if row["at_risk"]:
            return (0, row["days_remaining"] if row["days_remaining"] is not None else 1e9, row["product_id"])
        if row["incomplete"]:
            return (1, 1e9, row["product_id"])
        return (2, row["days_remaining"] if row["days_remaining"] is not None else 1e9, row["product_id"])

    rows.sort(key=sort_key)

    return {
        "as_of_date": str(end.date()),
        "lookback_start": str(start.date()),
        "lookback_days": lookback_days,
        "risk_days": risk_days,
        "rows": rows,
        "at_risk_count": sum(1 for r in rows if r["at_risk"]),
        "incomplete_count": sum(1 for r in rows if r["incomplete"]),
        "product_count": len(rows),
    }


def diff_briefs(
    previous_rows: List[Dict[str, Any]],
    current_rows: List[Dict[str, Any]],
) -> Dict[str, Any]:
    prev_risk = {r["product_id"] for r in previous_rows if r.get("at_risk")}
    curr_risk = {r["product_id"] for r in current_rows if r.get("at_risk")}
    return {
        "newly_at_risk": sorted(curr_risk - prev_risk),
        "cleared_risk": sorted(prev_risk - curr_risk),
        "still_at_risk": sorted(prev_risk & curr_risk),
    }


def json_safe(obj: Any) -> Any:
    if isinstance(obj, dict):
        return {k: json_safe(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [json_safe(v) for v in obj]
    if isinstance(obj, (np.integer,)):
        return int(obj)
    if isinstance(obj, (np.floating,)):
        if np.isnan(obj):
            return None
        return float(obj)
    if isinstance(obj, float) and (np.isnan(obj) or np.isinf(obj)):
        return None
    if isinstance(obj, (pd.Timestamp, datetime)):
        return str(obj)
    if pd.isna(obj):
        return None
    return obj
