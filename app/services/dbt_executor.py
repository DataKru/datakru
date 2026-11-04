"""Run dbt Core against a user project on DuckDB (shared by Jobs worker)."""

from __future__ import annotations

import json
import logging
import os
import shutil
import subprocess
import sys
from datetime import datetime
from typing import Any, Dict, List, Optional

from app.services.models_projects import ensure_profiles_yml, resolve_project_path
from app.utils.datakru_lineage_tracker import DataKruLineageTracker

logger = logging.getLogger(__name__)


def _append_log(service, job_id: Optional[str], message: str, level: str = "info") -> None:
    if service is None or not job_id:
        return
    try:
        service.append_log(job_id, level, message[:4000])
    except Exception:
        logger.debug("Could not append job log", exc_info=True)


def _dbt_executable() -> List[str]:
    """Resolve dbt Core next to this interpreter — never PATH (avoids dbt Cloud CLI)."""
    sibling = os.path.join(os.path.dirname(sys.executable), "dbt")
    if os.path.isfile(sibling) and os.access(sibling, os.X_OK):
        return [sibling]
    return [sys.executable, "-m", "dbt"]


def _run_dbt(
    args: List[str],
    *,
    project_path: str,
    env: Optional[Dict[str, str]] = None,
) -> subprocess.CompletedProcess:
    command = [*_dbt_executable(), *args, "--project-dir", project_path, "--profiles-dir", project_path]
    return subprocess.run(
        command,
        cwd=project_path,
        capture_output=True,
        text=True,
        env=env,
        timeout=600,
        check=False,
    )


def _sync_upload_csvs_as_seeds(user_id: int, project_path: str) -> List[str]:
    """Copy a few recent user CSVs into seeds/uploads for optional models."""
    uploads_dir = os.path.join("uploads", f"user_{user_id}")
    seeds_dir = os.path.join(project_path, "seeds", "uploads")
    copied: List[str] = []
    if not os.path.isdir(uploads_dir):
        return copied

    csvs = []
    for root, _dirs, files in os.walk(uploads_dir):
        if os.path.abspath(root).startswith(os.path.abspath(os.path.join(uploads_dir, "models"))):
            continue
        for name in files:
            if name.lower().endswith(".csv"):
                csvs.append(os.path.join(root, name))
    csvs.sort(key=os.path.getmtime, reverse=True)
    if not csvs:
        return copied

    os.makedirs(seeds_dir, exist_ok=True)
    for src in csvs[:5]:
        dest_name = re_slug(os.path.basename(src))
        dest = os.path.join(seeds_dir, dest_name)
        try:
            shutil.copy2(src, dest)
            copied.append(dest)
        except OSError:
            logger.warning("Could not copy seed %s", src, exc_info=True)
    return copied


def re_slug(name: str) -> str:
    base, ext = os.path.splitext(name)
    cleaned = "".join(ch if ch.isalnum() or ch in "-_" else "_" for ch in base).strip("_")
    return f"{cleaned or 'seed'}{ext.lower() or '.csv'}"


def execute_dbt_run_for_user(
    user_id: int,
    project_path: str,
    *,
    select: Optional[str] = None,
    full_refresh: bool = False,
    run_tests: bool = True,
    job_id: Optional[str] = None,
    job_service=None,
) -> Dict[str, Any]:
    abs_project = resolve_project_path(user_id, project_path)
    ensure_profiles_yml(abs_project)
    os.makedirs(os.path.join(abs_project, "target"), exist_ok=True)

    project_name = os.path.basename(abs_project.rstrip(os.sep))
    lineage_tracker = DataKruLineageTracker()
    run_id: Optional[str] = None
    try:
        run_id = lineage_tracker.track_data_transformation(
            file_name=f"dbt_{project_name}",
            transformation_type="dbt_run",
            user_id=str(user_id),
            run_id=job_id,
        )
    except Exception:
        run_id = None

    env = os.environ.copy()
    env["DBT_PROFILES_DIR"] = abs_project

    logs: List[str] = []
    copied = _sync_upload_csvs_as_seeds(user_id, abs_project)
    if copied:
        msg = f"Synced {len(copied)} CSV seed(s) from uploads"
        logs.append(msg)
        _append_log(job_service, job_id, msg)

    steps = [
        (["deps"], "Installing packages"),
        (["seed"], "Loading seeds"),
    ]
    run_args = ["run"]
    if select:
        run_args.extend(["--select", select])
    if full_refresh:
        run_args.append("--full-refresh")
    steps.append((run_args, "Running models"))
    if run_tests:
        test_args = ["test"]
        if select:
            test_args.extend(["--select", select])
        steps.append((test_args, "Running tests"))

    try:
        for args, label in steps:
            _append_log(job_service, job_id, label)
            if job_service and job_id:
                try:
                    job_service.set_progress(job_id, label)
                except Exception:
                    pass
            # deps may no-op if no packages.yml
            if args == ["deps"] and not os.path.isfile(os.path.join(abs_project, "packages.yml")):
                logs.append("deps skipped (no packages.yml)")
                continue
            result = _run_dbt(args, project_path=abs_project, env=env)
            combined = ((result.stdout or "") + "\n" + (result.stderr or "")).strip()
            if combined:
                logs.append(f"$ dbt {' '.join(args)}\n{combined}")
                _append_log(job_service, job_id, combined[-3500:])
            if result.returncode != 0:
                raise RuntimeError(f"dbt {' '.join(args)} failed with exit {result.returncode}")

        timestamp = datetime.utcnow().strftime("%Y%m%d_%H%M%S")
        out_dir = os.path.join("output", f"user_{user_id}", "models")
        os.makedirs(out_dir, exist_ok=True)
        results_file = os.path.join(out_dir, f"dbt_run_{timestamp}.json")
        run_results_src = os.path.join(abs_project, "target", "run_results.json")
        payload: Dict[str, Any] = {
            "project_path": abs_project,
            "project_name": project_name,
            "select": select,
            "full_refresh": full_refresh,
            "run_tests": run_tests,
            "seed_copies": copied,
            "duckdb_path": os.path.join(abs_project, "target", "datakru.duckdb"),
            "lineage_run_id": run_id,
            "log_tail": "\n\n".join(logs)[-8000:],
        }
        if os.path.isfile(run_results_src):
            try:
                with open(run_results_src, encoding="utf-8") as handle:
                    payload["run_results"] = json.load(handle)
            except (OSError, json.JSONDecodeError):
                payload["run_results"] = None
            shutil.copy2(run_results_src, results_file)
        else:
            with open(results_file, "w", encoding="utf-8") as handle:
                json.dump(payload, handle, indent=2)

        if run_id:
            try:
                lineage_tracker.complete_data_transformation(
                    file_name=f"dbt_{project_name}",
                    transformation_type="dbt_run",
                    run_id=run_id,
                )
            except Exception:
                logger.warning("dbt lineage complete failed", exc_info=True)

        payload["results_file"] = results_file
        return payload
    except Exception as exc:
        if run_id:
            try:
                lineage_tracker.fail_data_transformation(
                    file_name=f"dbt_{project_name}",
                    transformation_type="dbt_run",
                    run_id=run_id,
                    error_message=str(exc),
                )
            except Exception:
                logger.warning("dbt lineage fail emit failed", exc_info=True)
        raise
