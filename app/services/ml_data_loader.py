"""Load tabular datasets for ML jobs (shared with quality/pipeline file formats)."""

from __future__ import annotations

import os
from typing import Any

import pandas as pd

ID_COLUMN_NAMES = frozenset({"id", "user_id", "USER_ID", "User_Id"})


def read_column_names(file_path: str) -> list[str]:
    if not os.path.exists(file_path):
        raise FileNotFoundError(f"File not found: {file_path}")

    ext = file_path.split(".")[-1].lower()
    if ext == "csv":
        return list(pd.read_csv(file_path, nrows=0).columns)
    if ext in ("xlsx", "xls"):
        return list(pd.read_excel(file_path, nrows=0).columns)
    if ext == "parquet":
        import pyarrow.parquet as pq

        return list(pq.ParquetFile(file_path).schema.names)
    if ext == "json":
        df = pd.read_json(file_path, nrows=1)
        return list(df.columns)
    raise ValueError(f"Unsupported file format: {ext}")


def read_dataframe(file_path: str, max_rows: int | None = None) -> pd.DataFrame:
    if not os.path.exists(file_path):
        raise FileNotFoundError(f"File not found: {file_path}")

    ext = file_path.split(".")[-1].lower()
    if ext == "csv":
        return pd.read_csv(file_path, nrows=max_rows)
    if ext in ("xlsx", "xls"):
        return pd.read_excel(file_path, nrows=max_rows)
    if ext == "parquet":
        df = pd.read_parquet(file_path)
        if max_rows is not None:
            return df.head(max_rows)
        return df
    if ext == "json":
        return pd.read_json(file_path, nrows=max_rows)
    raise ValueError(f"Unsupported file format: {ext}")


def feature_columns_for_predict(
    columns: list[str],
    target_column: str | None = None,
    exclude_ids: bool = True,
) -> list[str]:
    skip = set()
    if target_column:
        skip.add(target_column)
    if exclude_ids:
        skip.update(ID_COLUMN_NAMES)
        skip.update(c for c in columns if c.lower() in {x.lower() for x in ID_COLUMN_NAMES})
    return [c for c in columns if c not in skip]


def read_predict_sample_rows(
    file_path: str,
    target_column: str | None = None,
    max_rows: int = 2,
    scan_rows: int = 200,
) -> list[dict[str, Any]]:
    """First few rows as feature dicts for ML Studio predict (excludes target + id columns)."""
    df = read_dataframe(file_path, max_rows=scan_rows)
    columns = list(df.columns)
    features = feature_columns_for_predict(columns, target_column=target_column)
    if not features:
        raise ValueError("No feature columns left after excluding target and id columns")

    work = df
    if target_column and target_column in work.columns:
        series = work[target_column]
        work = work[series.notna() & (series.astype(str).str.strip() != "")]

    if work.empty:
        work = df

    sample = work.head(max_rows)
    out: list[dict[str, Any]] = []
    for _, row in sample.iterrows():
        item: dict[str, Any] = {}
        for col in features:
            val = row[col]
            if pd.isna(val):
                item[col] = None
            elif isinstance(val, (int, float, bool)):
                item[col] = val
            else:
                item[col] = str(val)
        out.append(item)
    return out
