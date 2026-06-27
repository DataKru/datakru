#!/usr/bin/env python3
"""End-to-end local ML smoke: train + predict without K8s or browser."""

from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT))

FIXTURE = REPO_ROOT / "tests" / "fixtures" / "ml_classify.csv"


def main() -> int:
    if not FIXTURE.is_file():
        FIXTURE.parent.mkdir(parents=True, exist_ok=True)
        FIXTURE.write_text(
            "feature_a,feature_b,label\n"
            "0.1,0.2,0\n0.9,0.8,1\n0.2,0.1,0\n0.8,0.9,1\n0.3,0.4,0\n0.7,0.6,1\n",
            encoding="utf-8",
        )

    td = tempfile.mkdtemp(prefix="datakru_ml_smoke_")
    os.environ["MLFLOW_TRACKING_URI"] = f"file:{td}/mlruns"
    os.environ.setdefault("MLFLOW_EXPERIMENT_NAME", "datakru_tabular_smoke")

    from app.services.ml_train_executor import execute_ml_train_for_user
    from app.services import mlflow_predict

    print("1) Training logistic_regression on", FIXTURE)
    result = execute_ml_train_for_user(
        user_id=1,
        target_column="label",
        recipe="logistic_regression",
        file_path=str(FIXTURE),
        test_size=0.34,
    )
    model_uri = result["model_uri"]
    print("   run_id:", result["mlflow_run_id"])
    print("   model_uri:", model_uri)
    print("   metrics:", result["metrics"])

    os.environ["MLFLOW_PREDICT_MODEL_URI"] = model_uri
    mlflow_predict.clear_model_cache()

    print("2) Predict batch")
    preds, used_uri = mlflow_predict.run_predict(
        None,
        [
            {"feature_a": 1.0, "feature_b": 1.0},
            {"feature_a": 0.0, "feature_b": 0.0},
        ],
    )
    print("   uri:", used_uri)
    print("   predictions:", preds)

    if len(preds) != 2:
        print("FAIL: expected 2 predictions", file=sys.stderr)
        return 1
    print("OK — local ML v1 smoke passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
