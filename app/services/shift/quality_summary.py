"""Human-readable quality summaries for Shift."""

from __future__ import annotations

from typing import Any, Dict, List


FIELD_LABELS = {
    "product_id": "Product ID",
    "sale_date": "Sale date",
    "units_sold": "Units sold",
    "stock_quantity": "Stock on hand",
    "inventory_as_of": "Inventory snapshot date",
}


def label_for(canonical: str) -> str:
    return FIELD_LABELS.get(canonical, canonical.replace("_", " ").title())


def summarize_quality(raw: Dict[str, Any]) -> Dict[str, Any]:
    """Turn raw quality reports into a plain-language summary."""
    passed: List[str] = []
    attention: List[Dict[str, Any]] = []
    fixes: List[str] = []

    def _count(block: Dict[str, Any], key: str) -> int:
        node = (block or {}).get(key) or {}
        val = node.get("count")
        return int(val) if isinstance(val, (int, float)) else 0

    for dataset in ("sales", "inventory"):
        block = raw.get(dataset) or {}
        pretty = "Sales" if dataset == "sales" else "Inventory"
        missing_ids = _count(block, "missing_ids")
        missing_qty = _count(block, "missing_quantities")
        missing_dates = _count(block, "missing_dates")
        invalid_qty = _count(block, "invalid_quantities")
        invalid_dates = _count(block, "invalid_dates")
        dupes = ((block.get("duplicate_rows") or {}).get("duplicate_row_count")) or 0

        if missing_ids == 0 and missing_qty == 0 and missing_dates == 0 and invalid_qty == 0 and invalid_dates == 0:
            passed.append(f"{pretty}: required fields look complete")
        if missing_ids:
            attention.append(
                {"dataset": dataset, "issue": f"{missing_ids} rows missing product ID", "severity": missing_ids}
            )
            fixes.append(f"Fill or remove {pretty.lower()} rows without a product ID")
        if missing_qty:
            attention.append(
                {"dataset": dataset, "issue": f"{missing_qty} rows missing quantity", "severity": missing_qty}
            )
            fixes.append(f"Fix missing quantities in the {pretty.lower()} file")
        if missing_dates:
            attention.append(
                {"dataset": dataset, "issue": f"{missing_dates} rows missing dates", "severity": missing_dates}
            )
            fixes.append(f"Fix missing dates in the {pretty.lower()} file")
        if invalid_qty:
            attention.append(
                {"dataset": dataset, "issue": f"{invalid_qty} invalid quantity values", "severity": invalid_qty}
            )
            fixes.append(f"Replace non-numeric quantities in the {pretty.lower()} file")
        if invalid_dates:
            attention.append(
                {"dataset": dataset, "issue": f"{invalid_dates} invalid dates", "severity": invalid_dates}
            )
            fixes.append(f"Use YYYY-MM-DD (or another parseable) dates in the {pretty.lower()} file")
        if isinstance(dupes, int) and dupes > 0:
            attention.append(
                {"dataset": dataset, "issue": f"{dupes} duplicate grain rows", "severity": dupes}
            )
            fixes.append(f"Review duplicate rows in the {pretty.lower()} file (Shift still aggregates sales)")

    cross = raw.get("cross") or {}
    unmatched_sales = int(cross.get("unmatched_in_sales_count") or 0)
    unmatched_inv = int(cross.get("unmatched_in_inventory_count") or 0)
    matched = int(cross.get("matched") or 0)
    if matched:
        passed.append(f"{matched} products match across sales and inventory")
    if unmatched_sales:
        attention.append(
            {
                "dataset": "cross",
                "issue": f"{unmatched_sales} sales products have no inventory row",
                "severity": unmatched_sales,
            }
        )
        fixes.append("Add missing products to inventory or accept that they will not appear in the brief")
    if unmatched_inv:
        attention.append(
            {
                "dataset": "cross",
                "issue": f"{unmatched_inv} inventory products have no sales in the window",
                "severity": unmatched_inv,
            }
        )

    headline = (
        "All core checks passed"
        if not attention
        else f"{len(attention)} item(s) need attention before you trust the brief"
    )
    return {
        "headline": headline,
        "passed": passed,
        "attention": attention,
        "fixes": fixes,
        "ok": len(attention) == 0,
        "raw": raw,
    }
