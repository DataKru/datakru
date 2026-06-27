from __future__ import annotations

import logging
import os
import threading
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import pandas as pd

logger = logging.getLogger(__name__)

_REPO_ROOT = Path(__file__).resolve().parents[2]
_MODEL_CACHE: Dict[str, Any] = {}
_CACHE_LOCK = threading.Lock()


def get_tracking_uri() -> Optional[str]:
    from app.services.mlflow_config import get_tracking_uri as _uri

    return _uri()


def get_default_model_uri() -> Optional[str]:
    return os.getenv("MLFLOW_PREDICT_MODEL_URI") or None


def predict_configured() -> bool:
    return bool(get_default_model_uri())


def get_mlflow_ui_info() -> Dict[str, Optional[str]]:
    """MLflow Tracking UI is a separate process — not embedded in DataKru."""
    from app.services.mlflow_config import (
        LOCAL_UI_BASE,
        get_experiments_url,
        get_tracking_uri,
        get_ui_base,
    )

    tracking = get_tracking_uri()
    ui_url = get_ui_base()
    experiments = get_experiments_url()

    if tracking.startswith("file:"):
        mode = "file"
        start_cmd = (
            "mlflow server --backend-store-uri file:./mlruns "
            "--default-artifact-root ./mlartifacts --host 127.0.0.1 --port 5000"
        )
    else:
        mode = "server"
        start_cmd = f"# Tracking server expected at {LOCAL_UI_BASE} — bash scripts/run_mlflow_ui.sh"

    return {
        "tracking_mode": mode,
        "mlflow_ui_url": ui_url,
        "mlflow_experiments_url": experiments,
        "mlflow_ui_start_command": start_cmd,
    }


def _local_models_root() -> Path:
    custom = os.getenv("MLFLOW_MODELS_DIR")
    if custom:
        return Path(custom).resolve()
    return (_REPO_ROOT / "models").resolve()


def validate_model_uri(model_uri: str) -> str:
    uri = (model_uri or "").strip()
    if not uri:
        raise ValueError("model_uri is required")

    if uri.startswith("models:/") or uri.startswith("runs:/"):
        return uri

    if uri.startswith("file:"):
        raw = uri[5:]
        if raw.startswith("//"):
            path = Path(raw[1:]).resolve()
        else:
            path = Path(raw).resolve()
        root = _local_models_root()
        try:
            path.relative_to(root)
        except ValueError as exc:
            raise ValueError(
                f"file: model paths must live under {root} (set MLFLOW_MODELS_DIR to override)"
            ) from exc
        if not path.is_dir():
            raise ValueError(f"Model path does not exist: {path}")
        return uri

    raise ValueError(
        "model_uri must start with models:/, runs:/, or file: (under MLFLOW_MODELS_DIR or ./models)"
    )


def resolve_model_uri(request_uri: Optional[str]) -> str:
    uri = (request_uri or "").strip() or (get_default_model_uri() or "").strip()
    if not uri:
        raise ValueError(
            "No model_uri in request and MLFLOW_PREDICT_MODEL_URI is not set"
        )
    return validate_model_uri(uri)


def _load_pyfunc(model_uri: str):
    import mlflow

    tracking = get_tracking_uri()
    if tracking:
        mlflow.set_tracking_uri(tracking)

    with _CACHE_LOCK:
        cached = _MODEL_CACHE.get(model_uri)
        if cached is not None:
            return cached

    logger.info("Loading MLflow pyfunc model: %s", model_uri)
    model = mlflow.pyfunc.load_model(model_uri)
    with _CACHE_LOCK:
        _MODEL_CACHE[model_uri] = model
    return model


def _coerce_frame_for_pyfunc(model, frame: pd.DataFrame) -> pd.DataFrame:
    """Match MLflow model schema (JSON ints often become int64; sklearn expects float64)."""
    out = frame.copy()
    schema = None
    try:
        schema = model.metadata.get_input_schema()
    except Exception:
        schema = None

    inputs = list(getattr(schema, "inputs", None) or [])
    if inputs:
        ordered: List[str] = []
        for field in inputs:
            name = field.name
            if name not in out.columns:
                raise ValueError(
                    f"Missing column '{name}' for this model. Expected: {[f.name for f in inputs]}"
                )
            series = out[name]
            dtype = getattr(field, "type", None)
            type_label = str(dtype).lower() if dtype is not None else ""
            if "double" in type_label or "float" in type_label:
                out[name] = pd.to_numeric(series, errors="coerce").astype(np.float64)
            elif "long" in type_label or "integer" in type_label:
                out[name] = pd.to_numeric(series, errors="coerce").astype(np.int64)
            elif "string" in type_label:
                out[name] = series.astype(str)
            ordered.append(name)
        return out[ordered]

    for col in out.columns:
        if pd.api.types.is_integer_dtype(out[col]):
            out[col] = out[col].astype(np.float64)
    return out


def run_predict(model_uri: str, instances: List[Dict[str, Any]]) -> Tuple[List[Any], str]:
    uri = resolve_model_uri(model_uri)
    model = _load_pyfunc(uri)
    frame = _coerce_frame_for_pyfunc(model, pd.DataFrame(instances))
    raw = model.predict(frame)
    arr = np.asarray(raw)
    if arr.ndim == 0:
        preds: List[Any] = [arr.item()]
    else:
        preds = arr.tolist()
        if len(instances) == 1 and isinstance(preds, list) and len(preds) != 1:
            # single row but model returned vector — keep as-is
            pass
    return preds, uri


def clear_model_cache() -> None:
    with _CACHE_LOCK:
        _MODEL_CACHE.clear()
