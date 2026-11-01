"""OpenLineage START + COMPLETE for pipeline and quality job executors."""

from __future__ import annotations

import os
import tempfile
import unittest
from unittest.mock import MagicMock, patch

import pandas as pd

from app.services.pipeline_executor import execute_pipeline_for_user
from app.services.quality_executor import execute_quality_for_user


class PipelineQualityLineageTests(unittest.TestCase):
    def setUp(self):
        self._tmpdir = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmpdir.cleanup)
        self.root = self._tmpdir.name
        self.csv_path = os.path.join(self.root, "sample.csv")
        pd.DataFrame({"id": [1, 2], "name": ["a", "b"]}).to_csv(
            self.csv_path, index=False
        )
        self._cwd = os.getcwd()
        os.chdir(self.root)
        os.makedirs("static/reports", exist_ok=True)
        os.makedirs("output", exist_ok=True)
        self.addCleanup(os.chdir, self._cwd)

    @patch("app.services.quality_executor.ConfigLoader")
    @patch("app.services.quality_executor.DataKruLineageTracker")
    def test_quality_emits_start_and_complete(self, tracker_cls, config_cls):
        tracker = MagicMock()
        tracker_cls.return_value = tracker
        tracker.track_data_quality_check.return_value = "job-quality-1"
        config_cls.return_value.load_config.return_value = {
            "dataquality": {"checks": []}
        }

        payload = execute_quality_for_user(
            user_id=1,
            file_path=self.csv_path,
            checks=None,
            job_id="job-quality-1",
        )

        tracker.track_data_quality_check.assert_called_once()
        self.assertEqual(
            tracker.track_data_quality_check.call_args.kwargs.get("run_id"),
            "job-quality-1",
        )
        tracker.complete_data_quality_check.assert_called_once()
        self.assertEqual(
            tracker.complete_data_quality_check.call_args.kwargs["run_id"],
            "job-quality-1",
        )
        tracker.fail_data_quality_check.assert_not_called()
        self.assertEqual(payload.get("lineage_run_id"), "job-quality-1")

    @patch("app.services.quality_executor.DataKruLineageTracker")
    def test_quality_emits_fail_on_error(self, tracker_cls):
        tracker = MagicMock()
        tracker_cls.return_value = tracker
        tracker.track_data_quality_check.return_value = "job-quality-fail"

        with patch(
            "app.services.quality_executor.DataQualityChecker",
            side_effect=RuntimeError("boom"),
        ):
            with self.assertRaises(RuntimeError):
                execute_quality_for_user(
                    user_id=1,
                    file_path=self.csv_path,
                    checks=[],
                    job_id="job-quality-fail",
                )

        tracker.fail_data_quality_check.assert_called_once()
        tracker.complete_data_quality_check.assert_not_called()

    @patch("app.services.pipeline_executor.DataKruLineageTracker")
    def test_pipeline_emits_start_and_complete(self, tracker_cls):
        tracker = MagicMock()
        tracker_cls.return_value = tracker
        tracker.track_data_transformation.return_value = "job-pipe-1"

        payload = execute_pipeline_for_user(
            user_id=1,
            file_path=self.csv_path,
            pipeline_config={"datapipeline": {"pipelines": []}},
            job_id="job-pipe-1",
        )

        tracker.track_data_transformation.assert_called_once()
        self.assertEqual(
            tracker.track_data_transformation.call_args.kwargs.get("run_id"),
            "job-pipe-1",
        )
        tracker.complete_data_transformation.assert_called_once()
        tracker.fail_data_transformation.assert_not_called()
        self.assertEqual(payload.get("lineage_run_id"), "job-pipe-1")


if __name__ == "__main__":
    unittest.main()
