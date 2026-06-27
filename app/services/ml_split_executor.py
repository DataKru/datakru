"""Train/test split job — writes CSV artifacts under output/user_{id}/ml/."""

from __future__ import annotations

import os
from typing import Any, Dict, Optional

import pandas as pd
from sklearn.model_selection import train_test_split

from app.services.ml_data_loader import read_dataframe


def _ml_output_dir(user_id: int, job_id: Optional[str] = None) -> str:
    base = os.path.join("output", f"user_{user_id}", "ml")
    if job_id:
        base = os.path.join(base, job_id)
    os.makedirs(base, exist_ok=True)
    return base


def execute_ml_split_for_user(
    user_id: int,
    file_path: str,
    target_column: str,
    test_size: float = 0.2,
    random_state: int = 42,
    stratify: bool = True,
    job_id: Optional[str] = None,
) -> Dict[str, Any]:
    df = read_dataframe(file_path)
    if target_column not in df.columns:
        raise ValueError(f"target_column '{target_column}' not in dataset columns")

    y = df[target_column]
    X = df.drop(columns=[target_column])
    strat = y if stratify and y.nunique() > 1 and y.nunique() < len(y) else None
    if strat is not None and y.value_counts().min() < 2:
        strat = None

    X_train, X_test, y_train, y_test = train_test_split(
        X,
        y,
        test_size=test_size,
        random_state=random_state,
        stratify=strat,
    )

    out_dir = _ml_output_dir(user_id, job_id)
    train_path = os.path.join(out_dir, "train.csv")
    test_path = os.path.join(out_dir, "test.csv")

    train_df = X_train.copy()
    train_df[target_column] = y_train.values
    test_df = X_test.copy()
    test_df[target_column] = y_test.values

    train_df.to_csv(train_path, index=False)
    test_df.to_csv(test_path, index=False)

    return {
        "train_path": train_path,
        "test_path": test_path,
        "train_rows": len(train_df),
        "test_rows": len(test_df),
        "feature_columns": list(X.columns),
        "target_column": target_column,
    }
