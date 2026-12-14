"""Unified job execution for pipeline, quality, and ML job types."""

from __future__ import annotations

import logging
import os
from typing import Any, Dict

from app.database import SessionLocal

# The worker process never imports the web app. Register every ORM model so relationships and
# foreign keys (jobs/shift -> users -> ...) resolve before the first query.
import app.models.consulting_inquiry  # noqa: F401
import app.models.job  # noqa: F401
import app.models.password_reset  # noqa: F401
import app.models.shift  # noqa: F401
import app.models.testing  # noqa: F401
import app.models.user  # noqa: F401
from app.services.job_service import JobService
from app.services.mlflow_config import get_experiments_url, get_tracking_uri, normalize_experiment_name
from app.services.ml_recipes import get_recipe, list_recipe_names
from app.services.ml_split_executor import execute_ml_split_for_user
from app.services.ml_train_executor import execute_ml_experiment_for_user, execute_ml_train_for_user
from app.services.dbt_executor import execute_dbt_run_for_user
from app.atlas.executor import execute_atlas_refresh_for_user
from app.services.pipeline_executor import execute_pipeline_for_user
from app.services.quality_executor import execute_quality_for_user
from app.services.shift.stockout_executor import execute_shift_stockout_for_user

logger = logging.getLogger(__name__)

SUPPORTED_JOB_TYPES = frozenset(
    {
        "pipeline",
        "quality",
        "ml_split",
        "ml_train",
        "ml_experiment",
        "dbt_run",
        "atlas_refresh",
        "shift_stockout",
    }
)


def _optional_experiment_name(parameters: Dict[str, Any]) -> None:
    raw = parameters.get("experiment_name")
    if raw is None or raw == "":
        return
    if not isinstance(raw, str):
        raise ValueError("parameters.experiment_name must be a string")
    parameters["experiment_name"] = normalize_experiment_name(raw)


def _require_file_path(parameters: Dict[str, Any]) -> str:
    file_path = parameters.get("file_path")
    if not file_path or not isinstance(file_path, str):
        raise ValueError("parameters.file_path is required")
    return file_path


def validate_job_parameters(job_type: str, parameters: Dict[str, Any]) -> None:
    if job_type not in SUPPORTED_JOB_TYPES:
        raise ValueError(f"Unsupported job_type: {job_type}")

    if job_type in ("pipeline", "quality"):
        _require_file_path(parameters)
        return

    if job_type == "dbt_run":
        project_path = parameters.get("project_path")
        if not project_path or not isinstance(project_path, str):
            raise ValueError("parameters.project_path is required")
        if not os.path.isdir(project_path):
            raise ValueError(f"Project not found: {project_path}")
        if not os.path.isfile(os.path.join(project_path, "dbt_project.yml")):
            raise ValueError("parameters.project_path must contain dbt_project.yml")
        return

    if job_type == "atlas_refresh":
        pack_id = parameters.get("pack_id", "auto_v0")
        if not isinstance(pack_id, str) or not pack_id:
            raise ValueError("parameters.pack_id must be a non-empty string")
        source_dir = parameters.get("source_dir")
        use_synthetic = parameters.get("use_synthetic", True)
        if source_dir is not None:
            if not isinstance(source_dir, str) or not source_dir:
                raise ValueError("parameters.source_dir must be a path string")
            if not os.path.isdir(source_dir):
                raise ValueError(f"source_dir not found: {source_dir}")
        elif not use_synthetic:
            raise ValueError("atlas_refresh requires use_synthetic=true or source_dir")
        return

    if job_type == "shift_stockout":
        sales_path = parameters.get("sales_path")
        inventory_path = parameters.get("inventory_path")
        mapping = parameters.get("mapping")
        if not sales_path or not isinstance(sales_path, str):
            raise ValueError("parameters.sales_path is required")
        if not inventory_path or not isinstance(inventory_path, str):
            raise ValueError("parameters.inventory_path is required")
        if not isinstance(mapping, dict) or not mapping.get("sales") or not mapping.get("inventory"):
            raise ValueError("parameters.mapping.sales and parameters.mapping.inventory are required")
        return

    target = parameters.get("target_column")
    if not target or not isinstance(target, str):
        raise ValueError("parameters.target_column is required")

    if job_type == "ml_split":
        path = _require_file_path(parameters)
        if not os.path.exists(path):
            raise ValueError(f"File not found: {path}")
        return

    if job_type == "ml_train":
        recipe = parameters.get("recipe")
        if not recipe or not isinstance(recipe, str):
            raise ValueError("parameters.recipe is required")
        get_recipe(recipe)
        train_path = parameters.get("train_path")
        test_path = parameters.get("test_path")
        file_path = parameters.get("file_path")
        if train_path and test_path:
            if not os.path.exists(train_path) or not os.path.exists(test_path):
                raise ValueError("train_path or test_path not found")
        elif file_path:
            if not os.path.exists(file_path):
                raise ValueError(f"File not found: {file_path}")
        else:
            raise ValueError("Provide file_path or both train_path and test_path")
        _optional_experiment_name(parameters)
        return

    if job_type == "ml_experiment":
        recipes = parameters.get("recipes")
        if recipes is None:
            recipes = list_recipe_names()
        if not isinstance(recipes, list) or not recipes:
            raise ValueError("parameters.recipes must be a non-empty list")
        for name in recipes:
            get_recipe(name)
        train_path = parameters.get("train_path")
        test_path = parameters.get("test_path")
        file_path = parameters.get("file_path")
        if train_path and test_path:
            if not os.path.exists(train_path) or not os.path.exists(test_path):
                raise ValueError("train_path or test_path not found")
        elif file_path:
            if not os.path.exists(file_path):
                raise ValueError(f"File not found: {file_path}")
        else:
            raise ValueError("Provide file_path or both train_path and test_path")
        _optional_experiment_name(parameters)


def run_job_by_id(job_id: str) -> None:
    db = SessionLocal()
    service = JobService(db)
    try:
        from app.models.job import Job

        job = db.query(Job).filter(Job.job_id == job_id).first()
        if not job:
            logger.error("Job not found: %s", job_id)
            return
        if job.status not in ("pending",):
            logger.info("Skipping job %s in status %s", job_id, job.status)
            return

        validate_job_parameters(job.job_type, job.parameters or {})
        service.mark_running(job_id)

        params = job.parameters or {}
        file_path = params.get("file_path")

        if job.job_type == "pipeline":
            service.set_progress(job_id, "Running pipeline")
            payload = execute_pipeline_for_user(
                job.user_id,
                file_path,
                pipeline_config=params.get("pipeline_config"),
                job_id=job_id,
            )
            service.add_artifact(
                job_id,
                name="pipeline_results",
                kind="results_json",
                uri=payload["results_file"],
                media_type="application/json",
            )
            service.add_artifact(
                job_id,
                name="pipeline_output",
                kind="output_file",
                uri=payload["output_file"],
            )
            summary = {
                "output_file": payload["output_file"],
                "results_file": payload["results_file"],
                "step_count": len(payload["pipeline_results"].get("steps", [])),
                "lineage_run_id": payload.get("lineage_run_id"),
            }
            service.mark_succeeded(job_id, summary)

        elif job.job_type == "quality":
            service.set_progress(job_id, "Running quality checks")
            payload = execute_quality_for_user(
                job.user_id,
                file_path,
                checks=params.get("checks"),
                job_id=job_id,
            )
            service.add_artifact(
                job_id,
                name="quality_results",
                kind="results_json",
                uri=payload["results_file"],
                media_type="application/json",
            )
            service.add_artifact(
                job_id,
                name="quality_cleaned",
                kind="output_file",
                uri=payload["cleaned_data_path"],
            )
            summary = {
                "results_file": payload["results_file"],
                "cleaned_data_path": payload["cleaned_data_path"],
                "original_rows": payload["original_rows"],
                "cleaned_rows": payload["cleaned_rows"],
                "lineage_run_id": payload.get("lineage_run_id"),
            }
            service.mark_succeeded(job_id, summary)

        elif job.job_type == "ml_split":
            service.set_progress(job_id, "Splitting train/test")
            payload = execute_ml_split_for_user(
                job.user_id,
                file_path,
                target_column=params["target_column"],
                test_size=float(params.get("test_size", 0.2)),
                random_state=int(params.get("random_state", 42)),
                stratify=bool(params.get("stratify", True)),
                job_id=job_id,
            )
            service.add_artifact(job_id, name="train_split", kind="output_file", uri=payload["train_path"])
            service.add_artifact(job_id, name="test_split", kind="output_file", uri=payload["test_path"])
            service.mark_succeeded(job_id, payload)

        elif job.job_type == "ml_train":
            service.set_progress(job_id, "Training model")
            max_rows = params.get("max_rows")
            if max_rows is not None:
                max_rows = int(max_rows)
            logger.info(
                "ml_train job %s tracking_uri=%s file=%s target=%s",
                job_id,
                get_tracking_uri(),
                params.get("file_path"),
                params.get("target_column"),
            )
            payload = execute_ml_train_for_user(
                job.user_id,
                target_column=params["target_column"],
                recipe=params["recipe"],
                file_path=params.get("file_path"),
                train_path=params.get("train_path"),
                test_path=params.get("test_path"),
                test_size=float(params.get("test_size", 0.2)),
                random_state=int(params.get("random_state", 42)),
                max_rows=max_rows,
                experiment_name=params.get("experiment_name"),
            )
            service.add_artifact(
                job_id,
                name="metrics",
                kind="results_json",
                uri=payload["metrics_file"],
                media_type="application/json",
            )
            service.add_artifact(
                job_id,
                name="mlflow_model",
                kind="mlflow_model_uri",
                uri=payload["model_uri"],
            )
            summary = {
                "recipe": payload["recipe"],
                "mlflow_run_id": payload["mlflow_run_id"],
                "mlflow_experiment_id": payload.get("mlflow_experiment_id"),
                "model_uri": payload["model_uri"],
                "mlflow_ui_run_url": payload.get("mlflow_ui_run_url"),
                "mlflow_ui_experiments_url": payload.get("mlflow_ui_experiments_url"),
                "metrics": payload["metrics"],
                "target_column": payload["target_column"],
                "feature_columns": payload.get("feature_columns"),
                "mlflow_experiment_name": payload.get("mlflow_experiment_name"),
                "mlflow_experiment_id": payload.get("mlflow_experiment_id"),
            }
            service.mark_succeeded(job_id, summary)

        elif job.job_type == "ml_experiment":
            service.set_progress(job_id, "Running experiment")
            recipes = params.get("recipes") or list_recipe_names()
            max_rows = params.get("max_rows")
            if max_rows is not None:
                max_rows = int(max_rows)
            payload = execute_ml_experiment_for_user(
                job.user_id,
                target_column=params["target_column"],
                recipes=recipes,
                file_path=params.get("file_path"),
                train_path=params.get("train_path"),
                test_path=params.get("test_path"),
                test_size=float(params.get("test_size", 0.2)),
                random_state=int(params.get("random_state", 42)),
                max_rows=max_rows,
                experiment_name=params.get("experiment_name"),
            )
            service.add_artifact(
                job_id,
                name="leaderboard",
                kind="results_json",
                uri=payload["leaderboard_file"],
                media_type="application/json",
            )
            service.add_artifact(
                job_id,
                name="best_model",
                kind="mlflow_model_uri",
                uri=payload["best_model_uri"],
            )
            best_row = next(
                (r for r in payload.get("leaderboard", []) if r.get("mlflow_run_id") == payload["best_mlflow_run_id"]),
                {},
            )
            summary = {
                "best_recipe": payload["best_recipe"],
                "best_mlflow_run_id": payload["best_mlflow_run_id"],
                "best_model_uri": payload["best_model_uri"],
                "model_uri": payload["best_model_uri"],
                "mlflow_ui_run_url": best_row.get("mlflow_ui_run_url"),
                "mlflow_ui_experiments_url": payload.get("mlflow_ui_experiments_url") or get_experiments_url(),
                "mlflow_experiment_name": payload.get("mlflow_experiment_name"),
                "mlflow_experiment_id": payload.get("mlflow_experiment_id"),
                "best_metrics": payload["best_metrics"],
                "recipe_count": len(recipes),
                "leaderboard_preview": [
                    {
                        "recipe": row.get("recipe"),
                        "metrics": row.get("metrics"),
                        "mlflow_run_id": row.get("mlflow_run_id"),
                        "mlflow_ui_run_url": row.get("mlflow_ui_run_url"),
                    }
                    for row in payload.get("leaderboard", [])
                ],
            }
            service.mark_succeeded(job_id, summary)

        elif job.job_type == "dbt_run":
            service.set_progress(job_id, "Running dbt models")
            payload = execute_dbt_run_for_user(
                job.user_id,
                params["project_path"],
                select=params.get("select"),
                full_refresh=bool(params.get("full_refresh", False)),
                run_tests=bool(params.get("run_tests", True)),
                job_id=job_id,
                job_service=service,
            )
            service.add_artifact(
                job_id,
                name="dbt_results",
                kind="results_json",
                uri=payload["results_file"],
                media_type="application/json",
            )
            duckdb_path = payload.get("duckdb_path")
            if duckdb_path and os.path.isfile(duckdb_path):
                service.add_artifact(
                    job_id,
                    name="duckdb",
                    kind="output_file",
                    uri=duckdb_path,
                )
            summary = {
                "project_path": payload["project_path"],
                "project_name": payload["project_name"],
                "results_file": payload["results_file"],
                "duckdb_path": duckdb_path,
                "lineage_run_id": payload.get("lineage_run_id"),
                "seed_copies": len(payload.get("seed_copies") or []),
            }
            service.mark_succeeded(job_id, summary)

        elif job.job_type == "atlas_refresh":
            service.set_progress(job_id, "Refreshing Atlas graph")
            payload = execute_atlas_refresh_for_user(
                job.user_id,
                pack_id=str(params.get("pack_id") or "auto_v0"),
                use_synthetic=bool(params.get("use_synthetic", True)),
                source_dir=params.get("source_dir"),
                job_id=job_id,
                job_service=service,
            )
            service.add_artifact(
                job_id,
                name="atlas_results",
                kind="results_json",
                uri=payload["results_file"],
                media_type="application/json",
            )
            atlas_db = payload.get("duckdb_path")
            if atlas_db and os.path.isfile(atlas_db):
                service.add_artifact(
                    job_id,
                    name="atlas_duckdb",
                    kind="output_file",
                    uri=atlas_db,
                )
            summary = {
                "pack_id": payload["pack_id"],
                "duckdb_path": payload.get("duckdb_path"),
                "node_count": payload.get("node_count"),
                "edge_count": payload.get("edge_count"),
                "lead_count": payload.get("lead_count"),
                "results_file": payload["results_file"],
                "lineage_run_id": payload.get("lineage_run_id"),
            }
            service.mark_succeeded(job_id, summary)

        elif job.job_type == "shift_stockout":
            service.set_progress(job_id, "Running Shift stockout pipeline")
            payload = execute_shift_stockout_for_user(
                job.user_id,
                sales_path=params["sales_path"],
                inventory_path=params["inventory_path"],
                mapping=params["mapping"],
                lookback_days=int(params.get("lookback_days") or 7),
                risk_days=int(params.get("risk_days") or 7),
                as_of_date=params.get("as_of_date"),
                workflow_id=params.get("workflow_id"),
                run_id=params.get("run_id"),
                previous_brief_rows=params.get("previous_brief_rows"),
                job_id=job_id,
            )
            service.add_artifact(
                job_id,
                name="shift_brief",
                kind="results_json",
                uri=payload["brief_json_path"],
                media_type="application/json",
            )
            service.add_artifact(
                job_id,
                name="shift_brief_csv",
                kind="output_file",
                uri=payload["brief_csv_path"],
            )
            service.add_artifact(
                job_id,
                name="shift_quality",
                kind="results_json",
                uri=payload["quality_path"],
                media_type="application/json",
            )
            summary = {
                "brief": payload["brief"],
                "diff": payload.get("diff"),
                "quality_summary": payload.get("quality_summary"),
                "evidence": payload.get("evidence"),
                "brief_json_path": payload["brief_json_path"],
                "brief_csv_path": payload["brief_csv_path"],
                "quality_path": payload["quality_path"],
                "lineage_run_id": payload.get("lineage_run_id"),
                "as_of_date": payload.get("as_of_date"),
                "lookback_days": payload.get("lookback_days"),
                "risk_days": payload.get("risk_days"),
                "at_risk_count": (payload.get("brief") or {}).get("at_risk_count"),
            }
            service.mark_succeeded(job_id, summary)
            _sync_shift_run_after_job(db, job_id, succeeded=True, summary=summary)

    except Exception as exc:
        logger.exception("Job %s failed", job_id)
        try:
            service.mark_failed(job_id, str(exc))
        except Exception:
            logger.exception("Could not mark job %s as failed", job_id)
        try:
            _sync_shift_run_after_job(db, job_id, succeeded=False, error=str(exc))
        except Exception:
            logger.exception("Could not sync Shift run for failed job %s", job_id)
    finally:
        db.close()


def _sync_shift_run_after_job(
    db,
    job_id: str,
    *,
    succeeded: bool,
    summary: Dict[str, Any] | None = None,
    error: str | None = None,
) -> None:
    """Update ShiftRun / ShiftWorkflow when a shift_stockout job finishes."""
    from datetime import datetime, timezone

    from app.models.shift import ShiftRun, ShiftWorkflow

    run = db.query(ShiftRun).filter(ShiftRun.job_id == job_id).first()
    if not run:
        return
    workflow = (
        db.query(ShiftWorkflow)
        .filter(ShiftWorkflow.workflow_id == run.workflow_id, ShiftWorkflow.user_id == run.user_id)
        .first()
    )
    now = datetime.now(timezone.utc)
    if succeeded and summary:
        run.status = "succeeded"
        run.brief_json = summary.get("brief")
        run.diff_json = summary.get("diff")
        run.quality_summary = summary.get("quality_summary")
        evidence = dict(summary.get("evidence") or {})
        if workflow and workflow.last_verified_run_id and workflow.last_verified_run_id != run.run_id:
            evidence.setdefault("previous_verified_run_id", workflow.last_verified_run_id)
        elif workflow and "previous_verified_run_id" not in evidence:
            evidence["previous_verified_run_id"] = workflow.last_verified_run_id
        # Preserve Shift timeline/tool metadata if the job summary omitted them.
        existing = dict(run.evidence or {})
        for key in ("timeline", "tool_calls", "schedule_slot_id", "triggered_by", "batch_id", "previous_verified_run_id", "downstream"):
            if key in existing and existing.get(key) is not None and key not in evidence:
                evidence[key] = existing[key]
        run.evidence = evidence
        run.error_message = None
        run.verified_at = now
        run.completed_at = now
        from app.services.shift import runs as shift_runs

        if workflow and shift_runs.may_advance_verified(db, workflow, run):
            workflow.last_verified_run_id = run.run_id
            workflow.status = "confirmed"
            if summary.get("as_of_date"):
                workflow.as_of_date = summary["as_of_date"]
    else:
        run.status = "failed"
        run.error_message = error
        run.completed_at = now
        if workflow:
            workflow.status = "stale"
    db.commit()
    if succeeded and summary and workflow is not None:
        # Whatever started the job (agent, scheduler, refresh, API), a newly verified brief is followed by the
        # same idempotent downstream work. Failures there are recorded on the run and never undo it.
        from app.services.shift import publication

        publication.finalize_verified(db, workflow, run)
