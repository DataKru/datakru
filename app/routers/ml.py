from __future__ import annotations

import os

from fastapi import APIRouter, Depends, HTTPException, status

from app.models.user import User
from app.routers.auth import get_current_user_from_cookie
from app.schemas.ml_predict import MLStatusResponse, PredictRequest, PredictResponse
from app.services import mlflow_predict
from app.services.ml_data_loader import (
    feature_columns_for_predict,
    read_column_names,
    read_predict_sample_rows,
)
from app.services.ml_recipes import list_recipe_names
from app.services.mlflow_config import (
    ensure_tracking_experiment,
    get_experiment_name,
    list_tracking_experiments,
)

router = APIRouter()


def _resolve_user_file(user_id: int, file_path: str) -> str:
    norm = os.path.normpath(file_path.strip())
    allowed = os.path.abspath(os.path.join("uploads", f"user_{user_id}"))
    abs_path = os.path.abspath(norm)
    if not abs_path.startswith(allowed + os.sep):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="File not in your uploads folder")
    if not os.path.isfile(abs_path):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"File not found: {file_path}")
    return abs_path


@router.get("/recipes")
async def list_ml_recipes(current_user: User = Depends(get_current_user_from_cookie)):
    if not current_user:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Authentication required")
    return {"recipes": list_recipe_names()}


@router.get("/dataset-columns")
async def dataset_columns(
    file_path: str,
    target_column: str | None = None,
    include_samples: bool = False,
    current_user: User = Depends(get_current_user_from_cookie),
):
    if not current_user:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Authentication required")
    path = _resolve_user_file(current_user.id, file_path)
    try:
        columns = read_column_names(path)
        payload: dict = {"file_path": path, "columns": columns}
        if target_column:
            payload["feature_columns"] = feature_columns_for_predict(columns, target_column=target_column)
        if include_samples:
            payload["sample_instances"] = read_predict_sample_rows(path, target_column=target_column or None)
            if not target_column:
                payload["feature_columns"] = feature_columns_for_predict(columns, target_column=None)
        return payload
    except (FileNotFoundError, ValueError) as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


@router.get("/experiments")
async def ml_experiments(current_user: User = Depends(get_current_user_from_cookie)):
    """MLflow experiment names from the tracking server (for ML Studio picker)."""
    if not current_user:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Authentication required")
    default_name = get_experiment_name()
    experiments = list_tracking_experiments()
    names = {e["name"] for e in experiments}
    if default_name not in names:
        experiments.insert(
            0,
            {
                "name": default_name,
                "experiment_id": None,
                "ui_url": None,
                "is_default": True,
            },
        )
    else:
        for e in experiments:
            e["is_default"] = e["name"] == default_name
    return {"default_experiment_name": default_name, "experiments": experiments}


@router.get("/tracking-health")
async def ml_tracking_health(current_user: User = Depends(get_current_user_from_cookie)):
    if not current_user:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Authentication required")
    return ensure_tracking_experiment()


@router.get("/status", response_model=MLStatusResponse)
async def ml_status(current_user: User = Depends(get_current_user_from_cookie)):
    if not current_user:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Authentication required")
    default_uri = mlflow_predict.get_default_model_uri()
    ui = mlflow_predict.get_mlflow_ui_info()
    tracking = mlflow_predict.get_tracking_uri() or "file:./mlruns"
    health = ensure_tracking_experiment()
    return MLStatusResponse(
        mlflow_tracking_uri=tracking,
        default_model_uri=default_uri,
        predict_configured=bool(default_uri),
        tracking_mode=ui.get("tracking_mode"),
        mlflow_ui_url=ui.get("mlflow_ui_url"),
        mlflow_experiments_url=ui.get("mlflow_experiments_url"),
        mlflow_ui_start_command=ui.get("mlflow_ui_start_command"),
        mlflow_tracking_ok=bool(health.get("ok")),
        mlflow_tracking_error=health.get("error") if not health.get("ok") else None,
        mlflow_experiment_name=health.get("experiment_name") or get_experiment_name(),
        mlflow_experiment_ui_url=health.get("experiment_ui_url"),
    )


@router.post("/predict", response_model=PredictResponse)
async def predict(
    body: PredictRequest,
    current_user: User = Depends(get_current_user_from_cookie),
):
    if not current_user:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Authentication required")

    try:
        predictions, model_uri = mlflow_predict.run_predict(body.model_uri, body.instances)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"MLflow predict failed: {exc}",
        ) from exc

    return PredictResponse(
        predictions=predictions,
        model_uri=model_uri,
        row_count=len(body.instances),
    )
