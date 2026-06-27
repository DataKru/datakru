"""Single place for local/prod MLflow URLs (keep app + UI in sync)."""

from __future__ import annotations

import os
from typing import Optional
from urllib.parse import quote

LOCAL_UI_BASE = "http://127.0.0.1:5000"
DEFAULT_EXPERIMENT = "datakru_tabular"


def apply_local_defaults() -> None:
    """After load_dotenv: dev app logs to the same MLflow server as the UI."""
    if os.getenv("MLFLOW_TRACKING_URI"):
        return
    env = (os.getenv("ENVIRONMENT") or "development").lower()
    if env in ("production", "prod"):
        return
    os.environ.setdefault("MLFLOW_TRACKING_URI", LOCAL_UI_BASE)
    os.environ.setdefault("MLFLOW_UI_URL", LOCAL_UI_BASE)
    os.environ.setdefault("MLFLOW_UI_EXPERIMENTS_URL", f"{LOCAL_UI_BASE}/#/experiments")
    os.environ.setdefault("MLFLOW_EXPERIMENT_NAME", DEFAULT_EXPERIMENT)


def get_tracking_uri() -> str:
    apply_local_defaults()
    return (os.getenv("MLFLOW_TRACKING_URI") or f"file:./mlruns").strip()


def get_ui_base() -> str:
    apply_local_defaults()
    explicit = (os.getenv("MLFLOW_UI_URL") or "").strip().rstrip("/")
    if explicit:
        return explicit
    tracking = get_tracking_uri()
    if tracking.startswith("http"):
        return tracking.rstrip("/")
    return LOCAL_UI_BASE


def get_experiments_url() -> str:
    apply_local_defaults()
    custom = (os.getenv("MLFLOW_UI_EXPERIMENTS_URL") or "").strip()
    if custom:
        return custom
    return f"{get_ui_base()}/#/experiments"


def get_run_url(run_id: str, experiment_id: Optional[str] = None) -> str:
    """Deep link into MLflow Tracking UI (MLflow 2/3)."""
    base = get_ui_base()
    rid = quote(run_id, safe="")
    if experiment_id:
        eid = quote(str(experiment_id), safe="")
        return f"{base}/#/experiments/{eid}/runs/{rid}"
    return f"{base}/#/runs/{rid}"


def get_experiment_name() -> str:
    return os.getenv("MLFLOW_EXPERIMENT_NAME", DEFAULT_EXPERIMENT)


def normalize_experiment_name(name: str) -> str:
    cleaned = (name or "").strip()
    if not cleaned:
        raise ValueError("experiment_name cannot be empty")
    if len(cleaned) > 256:
        raise ValueError("experiment_name must be at most 256 characters")
    if cleaned.startswith("/") or cleaned.endswith("/"):
        raise ValueError("experiment_name cannot start or end with /")
    return cleaned


def resolve_experiment_name(override: Optional[str] = None) -> str:
    if override is not None and str(override).strip():
        return normalize_experiment_name(str(override))
    return get_experiment_name()


def get_experiment_ui_url(experiment_id: str) -> str:
    eid = quote(str(experiment_id), safe="")
    return f"{get_ui_base()}/#/experiments/{eid}"


def list_tracking_experiments(max_results: int = 100) -> list[dict]:
    """Names/ids from the configured MLflow tracking server (creates none)."""
    apply_local_defaults()
    tracking = get_tracking_uri()
    try:
        from mlflow.tracking import MlflowClient

        client = MlflowClient(tracking_uri=tracking)
        rows = []
        for exp in client.search_experiments(max_results=max_results):
            if exp.lifecycle_stage == "deleted":
                continue
            rows.append(
                {
                    "name": exp.name,
                    "experiment_id": exp.experiment_id,
                    "ui_url": get_experiment_ui_url(exp.experiment_id),
                }
            )
        rows.sort(key=lambda r: (r["name"] or "").lower())
        return rows
    except Exception:
        return []


def activate_experiment(experiment_name: Optional[str] = None) -> dict:
    """Set tracking URI and create experiment in MLflow if missing."""
    import mlflow
    from mlflow.tracking import MlflowClient

    name = resolve_experiment_name(experiment_name)
    tracking = get_tracking_uri()
    mlflow.set_tracking_uri(tracking)
    mlflow.set_experiment(name)
    client = MlflowClient(tracking_uri=tracking)
    exp = client.get_experiment_by_name(name)
    experiment_id = exp.experiment_id if exp else None
    return {
        "experiment_name": name,
        "experiment_id": experiment_id,
        "experiments_url": get_experiments_url(),
        "experiment_ui_url": get_experiment_ui_url(experiment_id) if experiment_id else get_experiments_url(),
    }


def probe_tracking_health(timeout_s: float = 3.0) -> bool:
    """Cheap HTTP check — avoids MLflow client retry storms during app startup."""
    import urllib.error
    import urllib.request

    tracking = get_tracking_uri().rstrip("/")
    if not tracking.startswith("http"):
        return True
    try:
        with urllib.request.urlopen(f"{tracking}/health", timeout=max(0.5, timeout_s)) as resp:
            return resp.status == 200
    except (urllib.error.URLError, OSError, ValueError):
        return False


def ensure_tracking_experiment() -> dict:
    """Verify MLflow is reachable at startup (does not block on experiment API if down)."""
    import concurrent.futures

    apply_local_defaults()
    tracking = get_tracking_uri()
    if os.getenv("MLFLOW_SKIP_STARTUP_CHECK", "").lower() in ("1", "true", "yes"):
        return {
            "ok": False,
            "tracking_uri": tracking,
            "experiment_name": get_experiment_name(),
            "error": "startup check skipped (MLFLOW_SKIP_STARTUP_CHECK)",
            "experiments_url": get_experiments_url(),
        }

    timeout_s = float(os.getenv("MLFLOW_STARTUP_TIMEOUT_SECONDS", "5"))
    probe_s = min(3.0, timeout_s)
    if not probe_tracking_health(probe_s):
        return {
            "ok": False,
            "tracking_uri": tracking,
            "experiment_name": get_experiment_name(),
            "error": f"MLflow health check failed within {probe_s}s (app will still start)",
            "experiments_url": get_experiments_url(),
        }

    ensure_exp = os.getenv("MLFLOW_ENSURE_EXPERIMENT_ON_STARTUP", "").lower() in (
        "1",
        "true",
        "yes",
    )
    if not ensure_exp:
        return {
            "ok": True,
            "tracking_uri": tracking,
            "experiment_name": get_experiment_name(),
            "experiments_url": get_experiments_url(),
            "experiment_ui_url": get_experiments_url(),
        }

    try:
        with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
            fut = pool.submit(activate_experiment, None)
            info = fut.result(timeout=timeout_s)
        return {
            "ok": True,
            "tracking_uri": tracking,
            "experiment_name": info["experiment_name"],
            "experiment_id": info.get("experiment_id"),
            "experiments_url": get_experiments_url(),
            "experiment_ui_url": info.get("experiment_ui_url"),
        }
    except concurrent.futures.TimeoutError:
        return {
            "ok": False,
            "tracking_uri": tracking,
            "experiment_name": get_experiment_name(),
            "error": f"MLflow experiment setup timed out after {timeout_s}s (app will still start)",
            "experiments_url": get_experiments_url(),
        }
    except Exception as exc:
        return {
            "ok": False,
            "tracking_uri": tracking,
            "experiment_name": get_experiment_name(),
            "error": str(exc),
            "experiments_url": get_experiments_url(),
        }


# Auto-sample large tabular files unless the job sets max_rows explicitly.
_LARGE_FILE_BYTES = 10 * 1024 * 1024
_DEFAULT_MAX_ROWS_LARGE = 50_000


def default_max_rows_for_file(file_path: str, explicit: int | None) -> int | None:
    if explicit is not None:
        return int(explicit) if explicit > 0 else None
    try:
        if os.path.getsize(file_path) > _LARGE_FILE_BYTES:
            return _DEFAULT_MAX_ROWS_LARGE
    except OSError:
        pass
    return None
