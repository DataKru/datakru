"""Execute Shift stockout workflow: standardize, quality, join, risk brief."""

from __future__ import annotations

import json
import logging
import os
from typing import Any, Dict, List, Optional

import pandas as pd

from app.services.pipeline_executor import _load_dataframe
from app.services.shift.metrics import compute_stockout_brief, diff_briefs, json_safe
from app.utils.data_mapping import DataMapping
from app.utils.data_quality import DataQualityChecker
from app.utils.data_standardization import DataStandardizationChecker
from app.utils.datakru_lineage_tracker import DataKruLineageTracker
from app.services.shift.artifacts import run_artifact_paths
from app.utils.user_paths import relative_to_cwd, resolve_user_upload

logger = logging.getLogger(__name__)


def _apply_mapping(df: pd.DataFrame, field_map: Dict[str, str]) -> pd.DataFrame:
    """Rename source columns to canonical names; keep extras."""
    mapper = DataMapping(df.copy())
    sources = []
    targets = []
    for canonical, source in field_map.items():
        if source not in mapper.df.columns:
            raise ValueError(f"Mapped column '{source}' for '{canonical}' not found")
        sources.append(source)
        targets.append(canonical)
    # simple_field_mapping copies/renames — if source==target already ok
    # Avoid colliding when source already equals another target: copy via assign
    out = mapper.df.copy()
    for canonical, source in field_map.items():
        out[canonical] = out[source]
    return out


def _standardize_frame(df: pd.DataFrame, date_cols: List[str]) -> pd.DataFrame:
    checker = DataStandardizationChecker(df.copy())
    str_cols = [c for c in checker.df.columns if checker.df[c].dtype == object]
    if str_cols and hasattr(checker, "trim_whitespace"):
        try:
            checker.trim_whitespace(str_cols)
        except Exception:
            for c in str_cols:
                checker.df[c] = checker.df[c].astype(str).str.strip()
    elif str_cols:
        for c in str_cols:
            checker.df[c] = checker.df[c].map(lambda x: x.strip() if isinstance(x, str) else x)
    present_dates = [c for c in date_cols if c in checker.df.columns]
    if present_dates:
        try:
            checker.convert_date_formats(present_dates, "%Y-%m-%d")
        except Exception:
            for c in present_dates:
                checker.df[c] = pd.to_datetime(checker.df[c], errors="coerce")
    return checker.df


def _quality_report(df: pd.DataFrame, *, dataset: str, key_col: str, qty_col: str, date_col: str) -> Dict[str, Any]:
    """Run quality checks on a copy; report counts without mutating the calc frame."""
    report: Dict[str, Any] = {"dataset": dataset}
    work = df.copy()

    # Missing IDs / qty / dates — report only (do not fill)
    for col, label in ((key_col, "missing_ids"), (qty_col, "missing_quantities"), (date_col, "missing_dates")):
        if col not in work.columns:
            report[label] = {"error": f"column {col} missing", "count": None}
            continue
        missing = int(work[col].isna().sum()) + int((work[col].astype(str).str.strip() == "").sum())
        report[label] = {"count": missing, "total": int(len(work))}

    # Invalid quantities
    if qty_col in work.columns:
        numeric = pd.to_numeric(work[qty_col], errors="coerce")
        invalid_qty = int(work[qty_col].notna().sum() - numeric.notna().sum())
        report["invalid_quantities"] = {"count": invalid_qty}
    else:
        report["invalid_quantities"] = {"count": None}

    # Invalid dates
    if date_col in work.columns:
        parsed = pd.to_datetime(work[date_col], errors="coerce")
        invalid_dates = int(work[date_col].notna().sum() - parsed.notna().sum())
        report["invalid_dates"] = {"count": invalid_dates}
    else:
        report["invalid_dates"] = {"count": None}

    # Duplicate grain reporting via DataQualityChecker uniqueness (on a copy)
    checker = DataQualityChecker(work)
    if dataset == "inventory" and key_col in work.columns:
        # Inventory intended grain: product_id (+ as_of if present)
        grain_cols = [key_col]
        if date_col in work.columns:
            before = len(work)
            dupes = int(work.duplicated(subset=grain_cols + [date_col], keep=False).sum())
            uniq = checker.uniqueness_check(f"{dataset}_uniqueness", [key_col])
            report["duplicate_rows"] = {
                "duplicate_row_count": dupes,
                "uniqueness": uniq,
                "note": "Inventory duplicates reported; calculation keeps latest snapshot per product.",
            }
        else:
            uniq = checker.uniqueness_check(f"{dataset}_uniqueness", [key_col])
            report["duplicate_rows"] = {"uniqueness": uniq}
    elif dataset == "sales" and key_col in work.columns and date_col in work.columns:
        grain = [key_col, date_col, qty_col] if qty_col in work.columns else [key_col, date_col]
        present = [c for c in grain if c in work.columns]
        dupes = int(work.duplicated(subset=present, keep=False).sum()) if present else 0
        report["duplicate_rows"] = {
            "duplicate_row_count": dupes,
            "grain": present,
            "note": "Sales duplicates reported; rows are aggregated in the stockout calculation.",
        }
        # Still invoke completeness_check for lineage with existing engine
        try:
            checker.completeness_check(
                f"{dataset}_completeness",
                [c for c in (key_col, qty_col, date_col) if c in work.columns],
                ["isNotNull"],
                [0.0],  # threshold 0 → don't trigger fill
            )
            report["completeness_engine"] = checker.get_all_results()
        except Exception as exc:
            report["completeness_engine_error"] = str(exc)
    else:
        report["duplicate_rows"] = {"error": "insufficient columns for grain check"}

    return report


def _cross_match_report(sales: pd.DataFrame, inventory: pd.DataFrame) -> Dict[str, Any]:
    s_ids = set(sales["product_id"].dropna().astype(str).unique()) if "product_id" in sales.columns else set()
    i_ids = set(inventory["product_id"].dropna().astype(str).unique()) if "product_id" in inventory.columns else set()
    only_sales = sorted(s_ids - i_ids)
    only_inv = sorted(i_ids - s_ids)
    return {
        "sales_products": len(s_ids),
        "inventory_products": len(i_ids),
        "matched": len(s_ids & i_ids),
        "unmatched_in_sales": only_sales[:50],
        "unmatched_in_sales_count": len(only_sales),
        "unmatched_in_inventory": only_inv[:50],
        "unmatched_in_inventory_count": len(only_inv),
    }


def execute_shift_stockout_for_user(
    user_id: int,
    *,
    sales_path: str,
    inventory_path: str,
    mapping: Dict[str, Dict[str, str]],
    lookback_days: int = 7,
    risk_days: int = 7,
    as_of_date: Optional[str] = None,
    workflow_id: Optional[str] = None,
    run_id: Optional[str] = None,
    previous_brief_rows: Optional[List[Dict[str, Any]]] = None,
    job_id: Optional[str] = None,
) -> Dict[str, Any]:
    sales_abs = resolve_user_upload(user_id, sales_path)
    inv_abs = resolve_user_upload(user_id, inventory_path)

    sales_map = (mapping or {}).get("sales") or {}
    inv_map = (mapping or {}).get("inventory") or {}
    for field in ("product_id", "sale_date", "units_sold"):
        if field not in sales_map:
            raise ValueError(f"Sales mapping missing required field: {field}")
    for field in ("product_id", "stock_quantity", "inventory_as_of"):
        if field not in inv_map:
            raise ValueError(f"Inventory mapping missing required field: {field}")

    # Validate mapped columns exist before proceeding
    sales_df, _ = _load_dataframe(sales_abs)
    inv_df, _ = _load_dataframe(inv_abs)
    for canonical, source in sales_map.items():
        if source not in sales_df.columns:
            raise ValueError(f"Sales file missing required mapped column '{source}' ({canonical})")
    for canonical, source in inv_map.items():
        if source not in inv_df.columns:
            raise ValueError(f"Inventory file missing required mapped column '{source}' ({canonical})")

    lineage_tracker = DataKruLineageTracker()
    lineage_run_id: Optional[str] = None
    file_label = f"shift_stockout_{os.path.basename(sales_abs)}_{os.path.basename(inv_abs)}"
    try:
        lineage_run_id = lineage_tracker.track_data_transformation(
            file_name=file_label,
            transformation_type="shift_stockout",
            user_id=str(user_id),
            run_id=job_id,
        )
    except Exception:
        lineage_run_id = job_id

    try:
        sales_canon = _apply_mapping(sales_df, sales_map)
        inv_canon = _apply_mapping(inv_df, inv_map)

        sales_std = _standardize_frame(sales_canon, ["sale_date"])
        inv_std = _standardize_frame(inv_canon, ["inventory_as_of"])

        quality = {
            "sales": _quality_report(
                sales_std,
                dataset="sales",
                key_col="product_id",
                qty_col="units_sold",
                date_col="sale_date",
            ),
            "inventory": _quality_report(
                inv_std,
                dataset="inventory",
                key_col="product_id",
                qty_col="stock_quantity",
                date_col="inventory_as_of",
            ),
            "cross": _cross_match_report(sales_std, inv_std),
        }

        brief = compute_stockout_brief(
            sales_std,
            inv_std,
            lookback_days=lookback_days,
            risk_days=risk_days,
            as_of_date=as_of_date,
        )
        brief = json_safe(brief)

        diff = None
        if previous_brief_rows:
            diff = diff_briefs(previous_brief_rows, brief["rows"])

        artifact_paths = run_artifact_paths(
            user_id,
            workflow_id or "adhoc",
            run_id or (job_id or "run"),
            create=True,
        )
        brief_json_path = artifact_paths["brief.json"]
        brief_csv_path = artifact_paths["brief.csv"]
        quality_path = artifact_paths["quality.json"]

        payload = {
            "workflow_id": workflow_id,
            "run_id": run_id,
            "job_id": job_id,
            "sales_path": relative_to_cwd(sales_abs),
            "inventory_path": relative_to_cwd(inv_abs),
            "mapping": mapping,
            "lookback_days": lookback_days,
            "risk_days": risk_days,
            "brief": brief,
            "diff": diff,
            "quality_summary": quality,
            "lineage_run_id": lineage_run_id,
        }

        with open(brief_json_path, "w", encoding="utf-8") as f:
            json.dump(json_safe(payload), f, indent=2)
        pd.DataFrame(brief["rows"]).to_csv(brief_csv_path, index=False)
        with open(quality_path, "w", encoding="utf-8") as f:
            json.dump(json_safe(quality), f, indent=2)

        sales_name = os.path.basename(sales_abs)
        inv_name = os.path.basename(inv_abs)
        lineage_q = [f"file_name={sales_name}", f"file_name_b={inv_name}"]
        if lineage_run_id:
            lineage_q.insert(0, f"run_id={lineage_run_id}")
        evidence = {
            "sales_path": relative_to_cwd(sales_abs),
            "inventory_path": relative_to_cwd(inv_abs),
            "mapping": mapping,
            "sales_window": {
                "start": brief.get("lookback_start"),
                "end": brief.get("as_of_date"),
                "lookback_days": lookback_days,
            },
            "quality_artifact": relative_to_cwd(quality_path),
            "brief_artifact": relative_to_cwd(brief_json_path),
            "brief_csv": relative_to_cwd(brief_csv_path),
            "lineage_run_id": lineage_run_id,
            "explore_url": f"/tools/eda?file_path={relative_to_cwd(brief_csv_path)}",
            "lineage_url": "/tools/lineage?" + "&".join(lineage_q),
            "lineage_sales_url": f"/tools/lineage?file_name={sales_name}",
            "lineage_inventory_url": f"/tools/lineage?file_name={inv_name}",
            "jobs_url": f"/tools/jobs?job_id={job_id}" if job_id else "/tools/jobs",
        }

        try:
            lineage_tracker.complete_data_transformation(
                file_name=file_label,
                transformation_type="shift_stockout",
                run_id=lineage_run_id or "",
                input_datasets=[os.path.basename(sales_abs), os.path.basename(inv_abs)],
                output_dataset=os.path.basename(brief_csv_path),
            )
        except Exception:
            logger.debug("lineage complete failed", exc_info=True)

        return {
            "brief": brief,
            "diff": diff,
            "quality_summary": json_safe(quality),
            "evidence": evidence,
            "brief_json_path": relative_to_cwd(brief_json_path),
            "brief_csv_path": relative_to_cwd(brief_csv_path),
            "quality_path": relative_to_cwd(quality_path),
            "lineage_run_id": lineage_run_id,
            "sales_path": relative_to_cwd(sales_abs),
            "inventory_path": relative_to_cwd(inv_abs),
            "as_of_date": brief.get("as_of_date"),
            "lookback_days": lookback_days,
            "risk_days": risk_days,
        }
    except Exception as exc:
        try:
            lineage_tracker.fail_data_transformation(
                file_name=file_label,
                transformation_type="shift_stockout",
                run_id=lineage_run_id or "",
                error_message=str(exc),
            )
        except Exception:
            pass
        raise
