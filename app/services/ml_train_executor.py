"""Train sklearn models and log to MLflow."""

from __future__ import annotations

import json
import os
from typing import Any, Dict, List, Optional, Tuple

import mlflow
import mlflow.sklearn
import numpy as np
import pandas as pd
from sklearn.metrics import accuracy_score, f1_score, mean_squared_error, r2_score

from app.services.ml_data_loader import read_dataframe
from app.services.ml_preprocess import build_preprocessing_pipeline, prepare_labeled_frame
from app.services.ml_recipes import get_recipe, list_recipe_names, resolve_task_for_target
from app.services.mlflow_config import (
    activate_experiment,
    default_max_rows_for_file,
    get_experiments_url,
    get_run_url,
    get_tracking_uri,
)


def _configure_mlflow(experiment_name: Optional[str] = None) -> dict:
    return activate_experiment(experiment_name)


def _load_train_test(
    file_path: Optional[str],
    train_path: Optional[str],
    test_path: Optional[str],
    target_column: str,
    test_size: float,
    random_state: int,
    max_rows: Optional[int] = None,
) -> Tuple[pd.DataFrame, pd.DataFrame, pd.Series, pd.Series, List[str], Optional[int], Dict[str, Any]]:
    rows_used: Optional[int] = None
    prep_meta: Dict[str, Any] = {}
    if train_path and test_path:
        train_df = read_dataframe(train_path)
        test_df = read_dataframe(test_path)
    elif file_path:
        from sklearn.model_selection import train_test_split

        limit = default_max_rows_for_file(file_path, max_rows)
        df = read_dataframe(file_path, max_rows=limit)
        rows_used = len(df)
        if target_column not in df.columns:
            cols = ", ".join(df.columns.astype(str).tolist()[:20])
            suffix = "…" if len(df.columns) > 20 else ""
            raise ValueError(
                f"target_column '{target_column}' not in dataset. Columns: {cols}{suffix}"
            )
        X, y, feature_columns, prep_meta = prepare_labeled_frame(df, target_column)
        strat = y if y.nunique() > 1 and y.nunique() < len(y) else None
        try:
            X_train, X_test, y_train, y_test = train_test_split(
                X, y, test_size=test_size, random_state=random_state, stratify=strat
            )
        except ValueError:
            X_train, X_test, y_train, y_test = train_test_split(
                X, y, test_size=test_size, random_state=random_state, stratify=None
            )
        train_df = X_train.copy()
        train_df[target_column] = y_train.values
        test_df = X_test.copy()
        test_df[target_column] = y_test.values
    else:
        raise ValueError("Provide file_path or both train_path and test_path")

    if target_column not in train_df.columns:
        raise ValueError(f"target_column missing from train split")
    feature_columns = [c for c in train_df.columns if c != target_column]
    X_train = train_df[feature_columns]
    y_train = train_df[target_column]
    X_test = test_df[feature_columns]
    y_test = test_df[target_column]
    return X_train, X_test, y_train, y_test, feature_columns, rows_used, prep_meta


def _evaluate(task: str, y_true, y_pred) -> Dict[str, float]:
    metrics: Dict[str, float] = {}
    if task == "regression":
        metrics["rmse"] = float(np.sqrt(mean_squared_error(y_true, y_pred)))
        metrics["r2"] = float(r2_score(y_true, y_pred))
        metrics["primary_metric"] = metrics["r2"]
        metrics["primary_metric_name"] = "r2"
    else:
        metrics["accuracy"] = float(accuracy_score(y_true, y_pred))
        metrics["f1_weighted"] = float(f1_score(y_true, y_pred, average="weighted"))
        metrics["primary_metric"] = metrics["accuracy"]
        metrics["primary_metric_name"] = "accuracy"
    return metrics


def train_single_recipe(
    recipe_name: str,
    X_train,
    X_test,
    y_train,
    y_test,
    feature_columns: List[str],
    run_name: Optional[str] = None,
    extra_params: Optional[Dict[str, Any]] = None,
    experiment_name: Optional[str] = None,
) -> Dict[str, Any]:
    exp_info = _configure_mlflow(experiment_name)
    recipe_meta = get_recipe(recipe_name)
    task = resolve_task_for_target(y_train, recipe_meta["task"])
    if task == "regression" and recipe_meta["task"] != "regression":
        raise ValueError(
            f"Target looks like regression but recipe '{recipe_name}' is for classification"
        )

    estimator = recipe_meta["estimator_cls"](**recipe_meta["params"])
    pipeline = build_preprocessing_pipeline(estimator, X_train)

    with mlflow.start_run(run_name=run_name or recipe_name):
        mlflow.log_param("recipe", recipe_name)
        mlflow.log_param("task", task)
        mlflow.log_param("feature_count", len(feature_columns))
        mlflow.log_param("feature_columns", ",".join(feature_columns[:50]))
        mlflow.log_param("train_rows", len(X_train))
        mlflow.log_param("test_rows", len(X_test))
        mlflow.log_param("mlflow_tracking_uri", get_tracking_uri())
        mlflow.log_param("mlflow_experiment_name", exp_info.get("experiment_name"))
        if extra_params:
            skip_keys = {"feature_columns"}
            for key, val in extra_params.items():
                if key in skip_keys or val is None or val == "":
                    continue
                if isinstance(val, (list, dict)):
                    mlflow.log_param(key, json.dumps(val, default=str))
                else:
                    mlflow.log_param(key, val)

        pipeline.fit(X_train, y_train)
        preds = pipeline.predict(X_test)
        metrics = _evaluate(task, y_test, preds)
        for key, val in metrics.items():
            if key not in ("primary_metric", "primary_metric_name"):
                mlflow.log_metric(key, val)

        mlflow.sklearn.log_model(pipeline, "model", input_example=X_train.iloc[:1])
        run = mlflow.active_run()
        run_id = run.info.run_id
        model_uri = f"runs:/{run_id}/model"
        experiment_id = run.info.experiment_id

    return {
        "recipe": recipe_name,
        "task": task,
        "mlflow_run_id": run_id,
        "mlflow_experiment_id": experiment_id,
        "model_uri": model_uri,
        "mlflow_ui_run_url": get_run_url(run_id, experiment_id),
        "mlflow_ui_experiments_url": exp_info.get("experiment_ui_url") or get_experiments_url(),
        "mlflow_experiment_name": exp_info.get("experiment_name"),
        "mlflow_experiment_id": exp_info.get("experiment_id"),
        "metrics": metrics,
        "feature_columns": feature_columns,
    }


def execute_ml_train_for_user(
    user_id: int,
    target_column: str,
    recipe: str,
    file_path: Optional[str] = None,
    train_path: Optional[str] = None,
    test_path: Optional[str] = None,
    test_size: float = 0.2,
    random_state: int = 42,
    max_rows: Optional[int] = None,
    experiment_name: Optional[str] = None,
) -> Dict[str, Any]:
    X_train, X_test, y_train, y_test, feature_columns, rows_used, prep_meta = _load_train_test(
        file_path, train_path, test_path, target_column, test_size, random_state, max_rows=max_rows
    )
    extra: Dict[str, Any] = {"tracking_uri": get_tracking_uri()}
    if file_path:
        extra["source_file"] = file_path
    if rows_used is not None:
        extra["rows_loaded"] = rows_used
        if file_path:
            cap = default_max_rows_for_file(file_path, max_rows)
            if cap is not None:
                extra["max_rows_cap"] = cap
    extra.update(prep_meta)
    result = train_single_recipe(
        recipe,
        X_train,
        X_test,
        y_train,
        y_test,
        feature_columns,
        extra_params=extra,
        experiment_name=experiment_name,
    )

    out_dir = os.path.join("output", f"user_{user_id}", "ml", "metrics")
    os.makedirs(out_dir, exist_ok=True)
    metrics_path = os.path.join(out_dir, f"{result['mlflow_run_id']}_metrics.json")
    with open(metrics_path, "w", encoding="utf-8") as fh:
        json.dump(result["metrics"], fh, indent=2)

    result["metrics_file"] = metrics_path
    result["target_column"] = target_column
    result["feature_columns"] = feature_columns
    result["user_id"] = user_id
    return result


def execute_ml_experiment_for_user(
    user_id: int,
    target_column: str,
    recipes: List[str],
    file_path: Optional[str] = None,
    train_path: Optional[str] = None,
    test_path: Optional[str] = None,
    test_size: float = 0.2,
    random_state: int = 42,
    max_rows: Optional[int] = None,
    experiment_name: Optional[str] = None,
) -> Dict[str, Any]:
    X_train, X_test, y_train, y_test, feature_columns, rows_used, prep_meta = _load_train_test(
        file_path, train_path, test_path, target_column, test_size, random_state, max_rows=max_rows
    )
    extra: Dict[str, Any] = {"tracking_uri": get_tracking_uri()}
    if file_path:
        extra["source_file"] = file_path
    if rows_used is not None:
        extra["rows_loaded"] = rows_used
    extra.update(prep_meta)

    exp_info = _configure_mlflow(experiment_name)

    leaderboard: List[Dict[str, Any]] = []
    for recipe_name in recipes:
        row = train_single_recipe(
            recipe_name,
            X_train,
            X_test,
            y_train,
            y_test,
            feature_columns,
            run_name=f"exp_{recipe_name}",
            extra_params=extra,
            experiment_name=experiment_name,
        )
        leaderboard.append(row)

    primary_name = leaderboard[0]["metrics"].get("primary_metric_name", "primary_metric") if leaderboard else "accuracy"
    best = max(leaderboard, key=lambda r: r["metrics"].get("primary_metric", float("-inf")))

    out_dir = os.path.join("output", f"user_{user_id}", "ml", "experiments")
    os.makedirs(out_dir, exist_ok=True)
    board_path = os.path.join(out_dir, f"leaderboard_{best['mlflow_run_id']}.json")
    with open(board_path, "w", encoding="utf-8") as fh:
        json.dump(leaderboard, fh, indent=2, default=str)

    return {
        "leaderboard": leaderboard,
        "leaderboard_file": board_path,
        "best_recipe": best["recipe"],
        "best_model_uri": best["model_uri"],
        "best_mlflow_run_id": best["mlflow_run_id"],
        "best_metrics": best["metrics"],
        "primary_metric_name": primary_name,
        "target_column": target_column,
        "mlflow_experiment_name": exp_info.get("experiment_name"),
        "mlflow_experiment_id": exp_info.get("experiment_id"),
        "mlflow_ui_experiments_url": exp_info.get("experiment_ui_url"),
    }
