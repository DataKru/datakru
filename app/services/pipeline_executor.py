"""Run configured data pipelines on a file (shared by HTTP routes and job worker)."""

from __future__ import annotations

import json
import os
import time
from typing import Any, Dict, Optional

import numpy as np
import pandas as pd

from app.utils.config_loader import ConfigLoader
from app.utils.data_mapping import DataMapping
from app.utils.data_quality import DataQualityChecker
from app.utils.data_standardization import DataStandardizationChecker
from app.utils.data_transformation import DataTransformation
from app.utils.datakru_lineage_tracker import DataKruLineageTracker


class NumpyEncoder(json.JSONEncoder):
    def default(self, obj):
        if isinstance(obj, np.integer):
            return int(obj)
        if isinstance(obj, np.floating):
            return float(obj)
        if isinstance(obj, np.ndarray):
            return obj.tolist()
        return super().default(obj)


def _load_dataframe(file_path: str) -> tuple[pd.DataFrame, str]:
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
    return df, file_extension


def execute_pipeline_for_user(
    user_id: int,
    file_path: str,
    pipeline_config: Optional[Dict[str, Any]] = None,
    job_id: Optional[str] = None,
) -> Dict[str, Any]:
    df, file_extension = _load_dataframe(file_path)
    file_name = os.path.basename(file_path)
    lineage_tracker = DataKruLineageTracker()
    run_id: Optional[str] = None

    try:
        run_id = lineage_tracker.track_data_transformation(
            file_name=file_name,
            transformation_type="pipeline_execution",
            user_id=str(user_id),
            run_id=job_id,
        )
    except Exception:
        run_id = None

    try:
        return _execute_pipeline_body(
            user_id=user_id,
            file_path=file_path,
            file_name=file_name,
            file_extension=file_extension,
            df=df,
            pipeline_config=pipeline_config,
            job_id=job_id,
            lineage_tracker=lineage_tracker,
            run_id=run_id,
        )
    except Exception as exc:
        if run_id and not str(run_id).startswith("failed_"):
            lineage_tracker.fail_data_transformation(
                file_name=file_name,
                transformation_type="pipeline_execution",
                run_id=run_id,
                error_message=str(exc),
            )
        raise


def _execute_pipeline_body(
    user_id: int,
    file_path: str,
    file_name: str,
    file_extension: str,
    df: pd.DataFrame,
    pipeline_config: Optional[Dict[str, Any]],
    job_id: Optional[str],
    lineage_tracker: DataKruLineageTracker,
    run_id: Optional[str],
) -> Dict[str, Any]:
    if not pipeline_config:
        config_loader = ConfigLoader()
        pipeline_config = config_loader.load_config("master")

    pipeline_results: Dict[str, Any] = {
        "pipeline_start_time": time.strftime("%Y-%m-%d %H:%M:%S"),
        "input_file": file_path,
        "steps": [],
    }

    current_df = df
    pipeline_steps = pipeline_config.get("datapipeline", {}).get("pipelines", [])

    for step in pipeline_steps:
        step_type = step.get("pipelinetype")
        step_name = step.get("pipelinename", step_type)
        step_checks = step.get("checks", [])

        step_result: Dict[str, Any] = {
            "step_type": step_type,
            "step_name": step_name,
            "start_time": time.strftime("%Y-%m-%d %H:%M:%S"),
            "status": "success",
            "details": {},
        }

        try:
            config_loader = ConfigLoader()

            if step_type == "data_quality":
                quality_config = config_loader.load_config("dataquality")
                quality_checker = DataQualityChecker(current_df)
                quality_results = {}
                for check_name in step_checks:
                    check_config = next(
                        (
                            c
                            for c in quality_config.get("dataquality", {}).get("checks", [])
                            if c.get("check_name") == check_name
                        ),
                        None,
                    )
                    if not check_config:
                        continue
                    if check_name == "completeness":
                        columns = check_config.get("columns", [])
                        expressions = check_config.get("expressions", [])
                        thresholds = check_config.get("values", [0.95])
                        quality_results[check_name] = quality_checker.completeness_check(
                            check_name, columns, expressions, thresholds
                        )
                    elif check_name == "row_count":
                        quality_results[check_name] = quality_checker.row_count_check(check_config)
                    elif check_name == "uniqueness":
                        columns = check_config.get("columns", [])
                        quality_results[check_name] = quality_checker.uniqueness_check(check_name, columns)
                current_df = quality_checker.get_cleaned_dataframe()
                step_result["details"] = quality_results

            elif step_type == "data_standardization":
                standardization_config = config_loader.load_config("standardization")
                standardization_checker = DataStandardizationChecker(current_df)
                standardization_results = {}
                for check_name in step_checks:
                    check_config = next(
                        (
                            c
                            for c in standardization_config.get("datastandardization", {}).get("checks", [])
                            if c.get("check_name") == check_name
                        ),
                        None,
                    )
                    if not check_config:
                        continue
                    if check_name == "date_conversion":
                        columns = check_config.get("columns", [])
                        new_format = check_config.get("format", "%Y-%m-%d")
                        standardization_results[check_name] = standardization_checker.convert_date_formats(
                            columns, new_format
                        )
                    elif check_name == "case_conversion":
                        columns = check_config.get("columns", [])
                        case_type = check_config.get("case_type", "upper")
                        standardization_results[check_name] = standardization_checker.convert_case(columns, case_type)
                    elif check_name == "remove_special_chars":
                        columns = check_config.get("columns", [])
                        standardization_results[check_name] = standardization_checker.remove_special_characters(
                            columns
                        )
                    elif check_name == "trim_whitespace":
                        columns = check_config.get("columns", [])
                        standardization_results[check_name] = standardization_checker.trim_whitespace(columns)
                current_df = standardization_checker.get_standardized_dataframe()
                step_result["details"] = standardization_results

            elif step_type == "data_mapping":
                mapping_config = config_loader.load_config("datamapping")
                data_mapper = DataMapping(current_df)
                mapping_results = {}
                for check_name in step_checks:
                    check_config = next(
                        (
                            c
                            for c in mapping_config.get("datamapping", {}).get("checks", [])
                            if c.get("check_name") == check_name
                        ),
                        None,
                    )
                    if not check_config:
                        continue
                    if check_name == "convert_to_datatype":
                        source_columns = check_config.get("source_columns", [])
                        target_columns = check_config.get("target_columns", [])
                        target_data_types = check_config.get("target_data_types", [])
                        mapping_results[check_name] = data_mapper.convert_to_type(
                            source_columns, target_columns, target_data_types
                        )
                    elif check_name == "simple_field_mapping":
                        source_columns = check_config.get("source_columns", [])
                        target_columns = check_config.get("target_columns", [])
                        mapping_results[check_name] = data_mapper.simple_field_mapping(source_columns, target_columns)
                    elif check_name == "concatenate_columns":
                        source_columns_list = check_config.get("source_columns_list", [])
                        target_columns = check_config.get("target_columns", [])
                        separators = check_config.get("separators", [])
                        mapping_results[check_name] = data_mapper.concatenate_columns(
                            source_columns_list, target_columns, separators
                        )
                    elif check_name == "code_value_mapping":
                        source_columns = check_config.get("source_columns", [])
                        target_columns = check_config.get("target_columns", [])
                        mapping_dicts = check_config.get("mapping_dicts", [])
                        mapping_results[check_name] = data_mapper.code_value_mapping(
                            source_columns, target_columns, mapping_dicts
                        )
                current_df = data_mapper.get_mapped_dataframe()
                step_result["details"] = mapping_results

            elif step_type == "data_transformation":
                transform_config = config_loader.load_config("transform")
                data_transformer = DataTransformation(current_df)
                transform_results = {}
                for check_name in step_checks:
                    check_config = next(
                        (
                            c
                            for c in transform_config.get("datatransformation", {}).get("checks", [])
                            if c.get("check_name") == check_name
                        ),
                        None,
                    )
                    if not check_config:
                        continue
                    if check_name == "sum_column":
                        columns = check_config.get("columns", [])
                        transform_results[check_name] = data_transformer.sum_column(columns)
                    elif check_name == "column_min":
                        columns = check_config.get("columns", [])
                        transform_results[check_name] = data_transformer.column_min(columns)
                    elif check_name == "column_max":
                        columns = check_config.get("columns", [])
                        transform_results[check_name] = data_transformer.column_max(columns)
                    elif check_name == "column_stddev":
                        columns = check_config.get("columns", [])
                        transform_results[check_name] = data_transformer.column_stddev(columns)
                    elif check_name == "column_average":
                        columns = check_config.get("columns", [])
                        transform_results[check_name] = data_transformer.column_average(columns)
                    elif check_name == "expression_column":
                        expression = check_config.get("expression", "")
                        new_column = check_config.get(
                            "new_column",
                            f"expression_result_{pd.Timestamp.now().strftime('%Y%m%d%H%M%S')}",
                        )
                        if expression:
                            transform_results[check_name] = data_transformer.expression_column(expression, new_column)
                current_df = data_transformer.get_transformed_dataframe()
                step_result["details"] = transform_results

        except Exception as exc:
            step_result["status"] = "error"
            step_result["error"] = str(exc)

        step_result["end_time"] = time.strftime("%Y-%m-%d %H:%M:%S")
        pipeline_results["steps"].append(step_result)

    user_output_dir = os.path.join("output", f"user_{user_id}")
    os.makedirs(user_output_dir, exist_ok=True)
    output_file = os.path.join(
        user_output_dir,
        f"pipeline_output_{pd.Timestamp.now().strftime('%Y%m%d%H%M%S')}.{file_extension}",
    )
    if file_extension == "csv":
        current_df.to_csv(output_file, index=False)
    elif file_extension in ["xlsx", "xls"]:
        current_df.to_excel(output_file, index=False)
    elif file_extension == "parquet":
        current_df.to_parquet(output_file, index=False)
    elif file_extension == "json":
        current_df.to_json(output_file, orient="records")

    pipeline_results["output_file"] = output_file
    pipeline_results["pipeline_end_time"] = time.strftime("%Y-%m-%d %H:%M:%S")

    user_reports_dir = os.path.join("static", "reports", f"user_{user_id}")
    os.makedirs(user_reports_dir, exist_ok=True)
    results_file = os.path.join(
        user_reports_dir,
        f"pipeline_results_{pd.Timestamp.now().strftime('%Y%m%d%H%M%S')}.json",
    )

    try:
        if run_id and not str(run_id).startswith("failed_"):
            lineage_tracker.complete_data_transformation(
                file_name=file_name,
                transformation_type="pipeline_execution",
                run_id=run_id,
                input_dataset=f"processed_{file_name.replace('.', '_')}",
                output_dataset=f"transformed_pipeline_execution_{file_name.replace('.', '_')}",
            )
            pipeline_results["lineage"] = {
                "run_id": run_id,
                "tracked": True,
                "transformation_type": "pipeline_execution",
                "job_id": job_id,
            }
        else:
            pipeline_results["lineage"] = {"tracked": False, "run_id": run_id}
    except Exception as lineage_error:
        pipeline_results["lineage"] = {"tracked": False, "error": str(lineage_error)}

    with open(results_file, "w", encoding="utf-8") as handle:
        json.dump(pipeline_results, handle, indent=2, cls=NumpyEncoder)

    return {
        "pipeline_results": pipeline_results,
        "results_file": results_file,
        "output_file": output_file,
        "lineage_run_id": run_id,
    }
