"""Heuristic column mapping proposals for Shift stockout fields."""

from __future__ import annotations

import re
from difflib import SequenceMatcher
from typing import Dict, List, Optional, Sequence, Tuple

from app.schemas.shift import (
    REQUIRED_INVENTORY_FIELDS,
    REQUIRED_SALES_FIELDS,
    FieldMappingProposal,
)
from app.services.shift.quality_summary import label_for

_SYNONYMS: Dict[str, Tuple[str, ...]] = {
    "product_id": (
        "product_id",
        "productid",
        "product",
        "sku",
        "item_id",
        "itemid",
        "item",
        "product_code",
        "productcode",
        "style_id",
    ),
    "sale_date": (
        "sale_date",
        "saledate",
        "order_date",
        "orderdate",
        "txn_date",
        "txndate",
        "transaction_date",
        "date",
        "sold_on",
        "sales_date",
    ),
    "units_sold": (
        "units_sold",
        "unitssold",
        "units",
        "qty_sold",
        "quantity_sold",
        "sold_qty",
        "sold_quantity",
        "sales_qty",
        "quantity",
        "qty",
    ),
    "stock_quantity": (
        "stock_quantity",
        "stockquantity",
        "stock",
        "on_hand",
        "onhand",
        "qty_on_hand",
        "quantity_on_hand",
        "inventory_qty",
        "inventory_quantity",
        "stock_on_hand",
        "soh",
        "available_qty",
    ),
    "inventory_as_of": (
        "inventory_as_of",
        "inventoryasof",
        "as_of",
        "asof",
        "as_of_date",
        "snapshot_date",
        "snapshotdate",
        "inventory_date",
        "stock_date",
        "as_of_dt",
    ),
}


def _normalize(name: str) -> str:
    return re.sub(r"[^a-z0-9]", "", (name or "").lower())


def _score_column(canonical: str, column: str) -> float:
    norm_col = _normalize(column)
    best = 0.0
    for syn in _SYNONYMS.get(canonical, (canonical,)):
        syn_n = _normalize(syn)
        if norm_col == syn_n:
            return 1.0
        if syn_n in norm_col or norm_col in syn_n:
            best = max(best, 0.85)
        best = max(best, SequenceMatcher(None, norm_col, syn_n).ratio())
    return best


def propose_dataset_mappings(
    columns: Sequence[str],
    canonical_fields: Sequence[str],
    dataset: str,
    *,
    confidence_threshold: float = 0.72,
) -> List[FieldMappingProposal]:
    used: set[str] = set()
    proposals: List[FieldMappingProposal] = []

    for canonical in canonical_fields:
        scored: List[Tuple[float, str]] = []
        for col in columns:
            scored.append((_score_column(canonical, col), col))
        scored.sort(key=lambda x: (-x[0], x[1]))

        # Prefer unused columns
        available = [(s, c) for s, c in scored if c not in used]
        if not available:
            available = scored

        top_score, top_col = available[0] if available else (0.0, None)
        second = available[1][0] if len(available) > 1 else 0.0
        ambiguous = bool(top_col) and top_score >= confidence_threshold and (top_score - second) < 0.08
        confident = bool(top_col) and top_score >= confidence_threshold and not ambiguous

        source = top_col if confident or (top_col and top_score >= 0.55) else None
        if source and confident:
            used.add(source)

        needs = (not confident) or ambiguous or source is None
        chosen = source if top_score >= 0.55 else None
        label = label_for(canonical)
        if chosen:
            plain = f"Use “{chosen}” as {label.lower()}"
        else:
            plain = f"Choose which column is the {label.lower()}"
        if ambiguous:
            plain += " (several columns look similar — please confirm)"
        proposals.append(
            FieldMappingProposal(
                canonical=canonical,
                label=label,
                source_column=chosen,
                dataset=dataset,  # type: ignore[arg-type]
                confidence=round(float(top_score), 3) if top_col else 0.0,
                ambiguous=ambiguous,
                candidates=[c for _, c in scored[:5]],
                needs_confirmation=needs,
                plain_language=plain,
            )
        )
    return proposals


def propose_sales_and_inventory_mappings(
    sales_columns: Sequence[str],
    inventory_columns: Sequence[str],
) -> Tuple[List[FieldMappingProposal], List[FieldMappingProposal], bool]:
    sales = propose_dataset_mappings(sales_columns, REQUIRED_SALES_FIELDS, "sales")
    inventory = propose_dataset_mappings(inventory_columns, REQUIRED_INVENTORY_FIELDS, "inventory")
    needs = any(p.needs_confirmation for p in sales + inventory)
    return sales, inventory, needs


def mapping_dict_from_proposals(
    proposals: Sequence[FieldMappingProposal],
) -> Dict[str, str]:
    out: Dict[str, str] = {}
    for p in proposals:
        if p.source_column:
            out[p.canonical] = p.source_column
    return out


def validate_confirmed_mapping(
    mapping: Dict[str, Dict[str, str]],
    sales_columns: Sequence[str],
    inventory_columns: Sequence[str],
) -> Optional[str]:
    sales = mapping.get("sales") or {}
    inventory = mapping.get("inventory") or {}
    for field in REQUIRED_SALES_FIELDS:
        col = sales.get(field)
        if not col:
            return f"Sales mapping missing required field: {field}"
        if col not in sales_columns:
            return f"Sales column '{col}' for {field} not found in file"
    for field in REQUIRED_INVENTORY_FIELDS:
        col = inventory.get(field)
        if not col:
            return f"Inventory mapping missing required field: {field}"
        if col not in inventory_columns:
            return f"Inventory column '{col}' for {field} not found in file"
    return None
