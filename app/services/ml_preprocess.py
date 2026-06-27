"""Tabular preprocessing for sklearn / MLflow (NaN + categorical columns)."""

from __future__ import annotations

from typing import Any, List, Tuple

import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder

from app.services.ml_data_loader import feature_columns_for_predict


def drop_rows_with_missing_target(df: pd.DataFrame, target_column: str) -> Tuple[pd.DataFrame, int]:
    if target_column not in df.columns:
        return df, 0
    series = df[target_column]
    keep = series.notna() & (series.astype(str).str.strip() != "")
    dropped = int((~keep).sum())
    return df.loc[keep].copy(), dropped


def select_feature_matrix(df: pd.DataFrame, target_column: str) -> Tuple[pd.DataFrame, pd.Series, List[str]]:
    feature_columns = feature_columns_for_predict(list(df.columns), target_column=target_column)
    if not feature_columns:
        raise ValueError("No feature columns after excluding target and id columns")
    X = df[feature_columns].copy()
    y = df[target_column]
    return X, y, feature_columns


def build_preprocessing_pipeline(estimator, X: pd.DataFrame) -> Pipeline:
    numeric_features = X.select_dtypes(include=[np.number]).columns.tolist()
    categorical_features = X.select_dtypes(include=["object", "category", "string"]).columns.tolist()
    # bool → treat as categorical
    for col in X.select_dtypes(include=["bool"]).columns:
        if col not in categorical_features:
            categorical_features.append(col)

    transformers = []
    if numeric_features:
        transformers.append(
            (
                "num",
                Pipeline([("imputer", SimpleImputer(strategy="median"))]),
                numeric_features,
            )
        )
    if categorical_features:
        transformers.append(
            (
                "cat",
                Pipeline(
                    [
                        ("imputer", SimpleImputer(strategy="most_frequent", fill_value="unknown")),
                        (
                            "encoder",
                            OneHotEncoder(handle_unknown="ignore", sparse_output=False),
                        ),
                    ]
                ),
                categorical_features,
            )
        )
    if not transformers:
        raise ValueError("No numeric or categorical features to train on")

    preprocessor = ColumnTransformer(transformers=transformers, remainder="drop")
    return Pipeline([("preprocess", preprocessor), ("model", estimator)])


def prepare_labeled_frame(
    df: pd.DataFrame,
    target_column: str,
) -> Tuple[pd.DataFrame, pd.Series, List[str], dict[str, Any]]:
    cleaned, dropped_target = drop_rows_with_missing_target(df, target_column)
    if cleaned.empty:
        raise ValueError(
            f"No rows left after removing missing target '{target_column}'. "
            "Pick a column with more filled values or clean the CSV first."
        )
    X, y, feature_columns = select_feature_matrix(cleaned, target_column)
    meta = {
        "rows_dropped_missing_target": dropped_target,
        "rows_used_for_training": len(cleaned),
    }
    return X, y, feature_columns, meta
