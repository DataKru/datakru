"""Run data quality checks on a file (shared by HTTP routes and job worker)."""

from __future__ import annotations

import json
import os
from typing import Any, Dict, List, Optional

import numpy as np
import pandas as pd

from app.services.pipeline_executor import NumpyEncoder
from app.utils.config_loader import ConfigLoader
from app.utils.data_quality import DataQualityChecker
from app.utils.datakru_lineage_tracker import DataKruLineageTracker


def execute_quality_for_user(
    user_id: int,
    file_path: str,
    checks: Optional[List[Dict[str, Any]]] = None,
    job_id: Optional[str] = None,
) -> Dict[str, Any]:
    if not os.path.exists(file_path):
        raise FileNotFoundError(f"File not found: {file_path}")

    file_extension = file_path.split(".")[-1].lower()
    if file_extension == "csv":
        df = pd.read_csv(file_path)
    elif file_extension in ["xlsx", "xls"]:
        df = pd.read_excel(file_path)
    elif file_extension == "parquet":
        df = pd.read_parquet(file_path)
    elif file_extension == "json":
        df = pd.read_json(file_path)
    else:
        raise ValueError(f"Unsupported file format: {file_extension}")

    file_name = os.path.basename(file_path)
    lineage_tracker = DataKruLineageTracker()
    run_id: Optional[str] = None
    quality_check_names = (
        [check.get("check_name", "unknown") for check in checks]
        if checks
        else ["default_quality_checks"]
    )

    try:
        run_id = lineage_tracker.track_data_quality_check(
            file_name=file_name,
            quality_checks=quality_check_names,
            user_id=str(user_id),
            run_id=job_id,
        )
    except Exception:
        run_id = None

    try:
        quality_checker = DataQualityChecker(df)

        if not checks:
            config_loader = ConfigLoader()
            config = config_loader.load_config("dataquality")
            checks = config.get("dataquality", {}).get("checks", [])
            quality_check_names = [
                check.get("check_name", "unknown") for check in checks
            ] or ["default_quality_checks"]

        results: Dict[str, Any] = {}
        for check in checks:
            check_name = check.get("check_name")
            if not check_name:
                continue
            if check_name == "completeness":
                columns = check.get("columns", [])
                expressions = check.get("expressions", [])
                thresholds = check.get("values", [0.95])
                results[check_name] = quality_checker.completeness_check(
                    check_name, columns, expressions, thresholds
                )
            elif check_name == "row_count":
                results[check_name] = quality_checker.row_count_check(check)
            elif check_name == "uniqueness":
                columns = check.get("columns", [])
                results[check_name] = quality_checker.uniqueness_check(
                    check_name, columns
                )

        user_reports_dir = os.path.join("static", "reports", f"user_{user_id}")
        os.makedirs(user_reports_dir, exist_ok=True)
        results_file = os.path.join(
            user_reports_dir,
            f"quality_results_{pd.Timestamp.now().strftime('%Y%m%d_%H%M%S')}.json",
        )

        cleaned_df = quality_checker.get_cleaned_dataframe()
        user_output_dir = os.path.join("output", f"user_{user_id}")
        os.makedirs(user_output_dir, exist_ok=True)
        cleaned_file_path = os.path.join(
            user_output_dir,
            f"quality_cleaned_{pd.Timestamp.now().strftime('%Y%m%d%H%M%S')}.{file_extension}",
        )

        if file_extension == "csv":
            cleaned_df.to_csv(cleaned_file_path, index=False)
        elif file_extension in ["xlsx", "xls"]:
            cleaned_df.to_excel(cleaned_file_path, index=False)
        elif file_extension == "parquet":
            cleaned_df.to_parquet(cleaned_file_path, index=False)
        elif file_extension == "json":
            cleaned_df.to_json(cleaned_file_path, orient="records")

        if run_id and not str(run_id).startswith("failed_"):
            lineage_tracker.complete_data_quality_check(
                file_name=file_name,
                run_id=run_id,
                input_dataset=f"processed_{file_name.replace('.', '_')}",
                output_dataset=f"quality_results_{file_name.replace('.', '_')}",
            )
            results["lineage"] = {
                "run_id": run_id,
                "tracked": True,
                "quality_checks": quality_check_names,
                "job_id": job_id,
            }
        else:
            results["lineage"] = {"tracked": False, "run_id": run_id}

        with open(results_file, "w", encoding="utf-8") as handle:
            json.dump(results, handle, indent=2, cls=NumpyEncoder)

        return {
            "results": results,
            "results_file": results_file,
            "cleaned_data_path": cleaned_file_path,
            "original_rows": int(len(df)),
            "cleaned_rows": int(len(cleaned_df)),
            "lineage_run_id": run_id,
        }
    except Exception as exc:
        if run_id and not str(run_id).startswith("failed_"):
            lineage_tracker.fail_data_quality_check(
                file_name=file_name,
                run_id=run_id,
                error_message=str(exc),
            )
        raise
