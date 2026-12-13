"""Where Shift run artifacts live, how to find them, and how to recover them.

Artifact layout (relative to the process working directory, /app in containers)::

    output/user_{user_id}/shift/{workflow_id}/{run_id}/brief.csv
                                                      /brief.json
                                                      /quality.json

Everything that stores or resolves these paths goes through this module. Paths saved in the
database stay in the legacy form ``output/user_N/shift/...`` so existing workflows keep working.

In production ``output/`` must be a persistent volume shared by the API and the worker
(see k8s/base). If a file is missing anyway, :func:`recover_run_artifacts` rebuilds it from the
verified brief stored in the database. It never reads the current input files, so a historical
brief can never be recomputed with newer data.
"""

from __future__ import annotations

import json
import logging
import os
import re
import tempfile
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

import pandas as pd
from sqlalchemy.orm import Session

from app.models.shift import ShiftRun
from app.utils.user_paths import (
    UserPathError,
    ensure_user_output_subdir,
    relative_to_cwd,
    resolve_user_data_file,
    user_output_dir,
)

logger = logging.getLogger(__name__)

ARTIFACT_FILES = ("brief.csv", "brief.json", "quality.json")

_SAFE_ID = re.compile(r"^[A-Za-z0-9_-]+$")
_RUN_PATH = re.compile(r"^output/user_(\d+)/shift/([^/]+)/([^/]+)/([^/]+)$")


def run_artifact_dir(user_id: int, workflow_id: str, run_id: str, *, create: bool = False) -> str:
    """Absolute directory holding one run's artifacts (optionally created)."""
    for part in (workflow_id, run_id):
        if not part or not _SAFE_ID.match(str(part)):
            raise ValueError("Invalid workflow or run id for artifact path")
    if create:
        return ensure_user_output_subdir(user_id, "shift", str(workflow_id), str(run_id))
    return os.path.join(user_output_dir(user_id), "shift", str(workflow_id), str(run_id))


def run_artifact_paths(user_id: int, workflow_id: str, run_id: str, *, create: bool = False) -> Dict[str, str]:
    """Absolute paths of the three artifacts of a run."""
    base = run_artifact_dir(user_id, workflow_id, run_id, create=create)
    return {name: os.path.join(base, name) for name in ARTIFACT_FILES}


def missing_artifacts(user_id: int, workflow_id: str, run_id: str) -> List[str]:
    paths = run_artifact_paths(user_id, workflow_id, run_id)
    return [name for name, path in paths.items() if not os.path.isfile(path)]


def shift_run_from_path(db: Session, user_id: int, file_path: str) -> Optional[ShiftRun]:
    """The user's ShiftRun a path under output/user_N/shift/<workflow>/<run>/ belongs to, if any."""
    if not file_path or not isinstance(file_path, str):
        return None
    abs_path = os.path.abspath(os.path.normpath(file_path.strip()))
    rel = relative_to_cwd(abs_path).replace("\\", "/")
    match = _RUN_PATH.match(rel)
    if not match:
        return None
    owner, workflow_id, run_id, name = match.groups()
    if int(owner) != int(user_id) or name not in ARTIFACT_FILES:
        return None
    return (
        db.query(ShiftRun)
        .filter(ShiftRun.run_id == run_id, ShiftRun.workflow_id == workflow_id, ShiftRun.user_id == user_id)
        .first()
    )


def _atomic_write(path: str, write) -> None:
    directory = os.path.dirname(path)
    os.makedirs(directory, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=directory, prefix=".recover-", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="") as handle:
            write(handle)
        os.replace(tmp, path)
    except Exception:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


def _json_safe(value: Any) -> Any:
    return json.loads(json.dumps(value, default=str))


def recover_run_artifacts(db: Session, run: ShiftRun) -> Dict[str, Any]:
    """Recreate any missing artifact of a verified run from what the database stored.

    Returns ``{"status": "available"|"recovered"|"unavailable", "recovered": [...], "message": str}``.
    Existing files are never overwritten, and input CSVs are never read.
    """
    result: Dict[str, Any] = {"status": "available", "recovered": [], "message": ""}
    try:
        missing = missing_artifacts(run.user_id, run.workflow_id, run.run_id)
    except ValueError:
        return {"status": "unavailable", "recovered": [], "message": "This run has no valid artifact location."}
    if not missing:
        return result

    brief = run.brief_json if isinstance(run.brief_json, dict) else None
    if run.status != "succeeded" or not brief or not isinstance(brief.get("rows"), list):
        return {
            "status": "unavailable",
            "recovered": [],
            "message": (
                "This run has no verified brief stored, so its files cannot be rebuilt. "
                "Run Shift again to produce a new brief."
            ),
        }

    evidence = run.evidence if isinstance(run.evidence, dict) else {}
    paths = run_artifact_paths(run.user_id, run.workflow_id, run.run_id, create=True)
    now = datetime.now(timezone.utc).isoformat()
    window = evidence.get("sales_window") or {}
    try:
        if "brief.csv" in missing:
            frame = pd.DataFrame(_json_safe(brief["rows"]))
            _atomic_write(paths["brief.csv"], lambda fh: frame.to_csv(fh, index=False))
            result["recovered"].append("brief.csv")
        if "brief.json" in missing:
            payload = {
                "workflow_id": run.workflow_id,
                "run_id": run.run_id,
                "job_id": run.job_id,
                "sales_path": evidence.get("sales_path") or run.sales_path,
                "inventory_path": evidence.get("inventory_path") or run.inventory_path,
                "mapping": evidence.get("mapping"),
                "lookback_days": window.get("lookback_days") or brief.get("lookback_days"),
                "risk_days": brief.get("risk_days"),
                "brief": brief,
                "diff": run.diff_json,
                "quality_summary": run.quality_summary,
                "lineage_run_id": evidence.get("lineage_run_id"),
                "recovered_from_database": True,
                "recovered_at": now,
            }
            _atomic_write(paths["brief.json"], lambda fh: json.dump(_json_safe(payload), fh, indent=2))
            result["recovered"].append("brief.json")
        if "quality.json" in missing:
            if run.quality_summary is not None:
                _atomic_write(
                    paths["quality.json"],
                    lambda fh: json.dump(_json_safe(run.quality_summary), fh, indent=2),
                )
                result["recovered"].append("quality.json")
    except OSError as exc:
        logger.error("Could not recover artifacts for run %s: %s", run.run_id, exc)
        return {
            "status": "unavailable",
            "recovered": result["recovered"],
            "message": "Shift could not write its saved files (storage is not writable). Contact support.",
        }

    if result["recovered"]:
        result["status"] = "recovered"
        result["message"] = (
            "Some saved files were missing and were rebuilt from the verified brief stored with this run "
            "(" + ", ".join(result["recovered"]) + "). Your original input files were not re-read."
        )
        logger.warning("Recovered Shift artifacts for run %s: %s", run.run_id, result["recovered"])
    return result


def artifact_status(db: Session, run: Optional[ShiftRun]) -> Dict[str, Any]:
    """Make a run's artifacts available when possible and report the outcome (never raises)."""
    if run is None:
        return {"status": "unavailable", "recovered": [], "message": "This brief could not be found."}
    try:
        return recover_run_artifacts(db, run)
    except Exception:  # defensive: evidence must always render
        logger.exception("Artifact recovery failed for run %s", run.run_id)
        return {"status": "unavailable", "recovered": [], "message": "Saved files could not be checked."}


def resolve_user_data_file_or_recover(db: Session, user_id: int, file_path: str) -> str:
    """Like resolve_user_data_file, but rebuilds a missing Shift artifact from the database first.

    Ownership is enforced before anything is written; other files behave exactly as before.
    A Shift artifact that cannot be rebuilt raises UserPathError with status 410 and a readable message.
    """
    try:
        return resolve_user_data_file(user_id, file_path)
    except UserPathError as exc:
        if exc.status_code != 404:
            raise
        run = shift_run_from_path(db, user_id, file_path)
        if run is None:
            raise
        outcome = artifact_status(db, run)
        if outcome["status"] == "unavailable":
            raise UserPathError(outcome["message"] or str(exc), status_code=410) from exc
        return resolve_user_data_file(user_id, file_path)
