"""Tests for MLflow pyfunc predict service and API."""

from __future__ import annotations

import os
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np
import pandas as pd

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT))

from fastapi.testclient import TestClient  # noqa: E402

from app.database import Base, SessionLocal, engine  # noqa: E402
from app.main import app  # noqa: E402
from app.models.user import User  # noqa: E402
from app.services.auth import create_access_token, get_password_hash  # noqa: E402
from app.services import mlflow_predict  # noqa: E402


def _log_sklearn_model(tracking_root: Path) -> str:
    import mlflow
    import mlflow.sklearn
    from sklearn.linear_model import LogisticRegression

    uri = f"file:{tracking_root.resolve()}"
    os.environ["MLFLOW_TRACKING_URI"] = uri
    mlflow.set_tracking_uri(uri)
    mlflow.set_experiment("datakru_test")
    X = np.array([[0.0, 0.0], [1.0, 1.0], [2.0, 2.0]])
    y = np.array([0, 1, 1])
    frame = pd.DataFrame(X, columns=["feature_a", "feature_b"])
    with mlflow.start_run():
        clf = LogisticRegression()
        clf.fit(frame, y)
        mlflow.sklearn.log_model(clf, "model", input_example=frame.iloc[:1])
        run_id = mlflow.active_run().info.run_id
    return f"runs:/{run_id}/model"


class MLflowPredictServiceTests(unittest.TestCase):
    def setUp(self):
        mlflow_predict.clear_model_cache()
        self._tmpdir = tempfile.TemporaryDirectory()
        self.tracking_root = Path(self._tmpdir.name)
        self.model_uri = _log_sklearn_model(self.tracking_root)
        os.environ["MLFLOW_PREDICT_MODEL_URI"] = self.model_uri

    def tearDown(self):
        mlflow_predict.clear_model_cache()
        os.environ.pop("MLFLOW_TRACKING_URI", None)
        os.environ.pop("MLFLOW_PREDICT_MODEL_URI", None)
        self._tmpdir.cleanup()

    def test_run_predict_default_uri(self):
        preds, uri = mlflow_predict.run_predict(
            None,
            [{"feature_a": 1.0, "feature_b": 1.0}],
        )
        self.assertEqual(uri, self.model_uri)
        self.assertEqual(len(preds), 1)

    def test_rejects_bad_uri(self):
        with self.assertRaises(ValueError):
            mlflow_predict.validate_model_uri("/etc/passwd")


def _bootstrap_user() -> User:
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        user = db.query(User).filter(User.username == "ml_predict_test").first()
        if user:
            return user
        user = User(
            username="ml_predict_test",
            email="ml_predict@test.example",
            hashed_password=get_password_hash("testpass"),
            full_name="ML Predict Test",
            is_active=True,
            is_admin=False,
        )
        db.add(user)
        db.commit()
        db.refresh(user)
        return user
    finally:
        db.close()


class MLflowPredictAPITests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._tmpdir = tempfile.TemporaryDirectory()
        cls.tracking_root = Path(cls._tmpdir.name)
        cls.model_uri = _log_sklearn_model(cls.tracking_root)
        os.environ["MLFLOW_PREDICT_MODEL_URI"] = cls.model_uri

        cls.user = _bootstrap_user()
        cls.cookies = {"session_token": create_access_token(data={"sub": cls.user.username})}
        cls.client = TestClient(app)

    @classmethod
    def tearDownClass(cls):
        os.environ.pop("MLFLOW_TRACKING_URI", None)
        os.environ.pop("MLFLOW_PREDICT_MODEL_URI", None)
        mlflow_predict.clear_model_cache()
        cls._tmpdir.cleanup()

    def test_status_authenticated(self):
        res = self.client.get("/api/ml/status", cookies=self.cookies)
        self.assertEqual(res.status_code, 200)
        body = res.json()
        self.assertTrue(body["predict_configured"])

    def test_predict_api(self):
        res = self.client.post(
            "/api/ml/predict",
            cookies=self.cookies,
            json={
                "instances": [
                    {"feature_a": 1.0, "feature_b": 1.0},
                    {"feature_a": 0.0, "feature_b": 0.0},
                ],
            },
        )
        self.assertEqual(res.status_code, 200)
        body = res.json()
        self.assertEqual(body["row_count"], 2)
        self.assertEqual(len(body["predictions"]), 2)


if __name__ == "__main__":
    unittest.main()
