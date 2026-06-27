#!/usr/bin/env python3
"""One-round ML test against live app + MLflow (run with same Python as main.py)."""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT))

# Use server tracking if reachable
os.environ.setdefault("MLFLOW_TRACKING_URI", "http://127.0.0.1:5000")


def section(title: str) -> None:
    print("\n===", title, "===")


def main() -> int:
    failures: list[str] = []

    section("1) Imports & MLflow config")
    try:
        from app.services.mlflow_config import ensure_tracking_experiment, list_tracking_experiments

        health = ensure_tracking_experiment()
        print("tracking ok:", health.get("ok"), health.get("tracking_uri"))
        if not health.get("ok"):
            failures.append("MLflow tracking not reachable")
        exps = list_tracking_experiments()
        print("experiments on server:", len(exps), [e["name"] for e in exps[:5]])
    except Exception as exc:
        failures.append(f"config: {exc}")
        print("FAIL", exc)
        return 1

    section("2) Preprocess users.csv sample")
    users = REPO_ROOT / "uploads" / "user_4" / "users.csv"
    fixture = REPO_ROOT / "tests" / "fixtures" / "ml_classify.csv"
    try:
        from app.services.ml_preprocess import prepare_labeled_frame
        from app.services.ml_data_loader import read_dataframe, read_predict_sample_rows

        if users.is_file():
            df = read_dataframe(str(users), max_rows=50_000)
            X, y, feats, meta = prepare_labeled_frame(df, "USER_SEGMENT")
            print("users rows used:", meta["rows_used_for_training"], "dropped:", meta["rows_dropped_missing_target"])
            print("features:", feats)
            samples = read_predict_sample_rows(str(users), target_column="USER_SEGMENT", max_rows=2)
            print("sample_instances rows:", len(samples))
        else:
            failures.append("users.csv missing")
    except Exception as exc:
        failures.append(f"preprocess users: {exc}")
        print("FAIL", exc)

    section("3) Train fixture (file backend temp)")
    try:
        import tempfile

        from app.services.ml_train_executor import execute_ml_train_for_user
        from app.services import mlflow_predict

        td = tempfile.mkdtemp(prefix="datakru_roundtrip_")
        os.environ["MLFLOW_TRACKING_URI"] = f"file:{td}/mlruns"
        result = execute_ml_train_for_user(
            user_id=1,
            target_column="label",
            recipe="logistic_regression",
            file_path=str(fixture),
            experiment_name="roundtrip_test",
            test_size=0.34,
        )
        print("train metrics:", result["metrics"])
        print("model_uri:", result["model_uri"][:48], "...")
        mlflow_predict.clear_model_cache()
        preds, uri = mlflow_predict.run_predict(
            result["model_uri"],
            [{"feature_a": 1.0, "feature_b": 2.0}, {"feature_a": 0.1, "feature_b": 0.2}],
        )
        print("predictions:", preds)
        if len(preds) != 2:
            failures.append("predict count != 2")
    except Exception as exc:
        failures.append(f"train/predict fixture: {exc}")
        print("FAIL", exc)

    section("4) Train users.csv (HTTP MLflow, capped rows)")
    if users.is_file():
        try:
            os.environ["MLFLOW_TRACKING_URI"] = "http://127.0.0.1:5000"
            from app.services import mlflow_predict

            mlflow_predict.clear_model_cache()
            result = execute_ml_train_for_user(
                user_id=4,
                target_column="USER_SEGMENT",
                recipe="random_forest",
                file_path=str(users),
                experiment_name="Users_test_roundtrip",
                max_rows=50_000,
            )
            print("users train metrics:", result["metrics"])
            print("mlflow run:", result.get("mlflow_ui_run_url", result["mlflow_run_id"]))
            samples = read_predict_sample_rows(str(users), target_column="USER_SEGMENT", max_rows=1)
            preds, _ = mlflow_predict.run_predict(result["model_uri"], samples)
            print("users predict:", preds)
        except Exception as exc:
            failures.append(f"users roundtrip: {exc}")
            print("FAIL", exc)

    section("Summary")
    if failures:
        print("FAILED checks:")
        for f in failures:
            print(" -", f)
        return 1
    print("All roundtrip checks passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
