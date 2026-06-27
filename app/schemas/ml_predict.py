from __future__ import annotations

from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


class PredictRequest(BaseModel):
    """Batch predict via MLflow pyfunc."""

    instances: List[Dict[str, Any]] = Field(..., min_length=1, description="Feature rows as JSON objects")
    model_uri: Optional[str] = Field(
        None,
        description="MLflow URI (models:/name/stage, runs:/id/model, or allowed file: path). Defaults to MLFLOW_PREDICT_MODEL_URI.",
    )


class PredictResponse(BaseModel):
    predictions: List[Any]
    model_uri: str
    row_count: int


class MLStatusResponse(BaseModel):
    mlflow_tracking_uri: Optional[str]
    default_model_uri: Optional[str]
    predict_configured: bool
    tracking_mode: Optional[str] = None  # "file" | "server"
    mlflow_ui_url: Optional[str] = None
    mlflow_experiments_url: Optional[str] = None
    mlflow_ui_start_command: Optional[str] = None
    mlflow_tracking_ok: Optional[bool] = None
    mlflow_tracking_error: Optional[str] = None
    mlflow_experiment_name: Optional[str] = None
    mlflow_experiment_ui_url: Optional[str] = None
