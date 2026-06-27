import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.services.job_runner import validate_job_parameters


class JobParameterValidationTests(unittest.TestCase):
    def test_pipeline_requires_file_path(self):
        with self.assertRaises(ValueError):
            validate_job_parameters("pipeline", {})

    def test_unknown_job_type(self):
        with self.assertRaises(ValueError):
            validate_job_parameters("eda", {"file_path": "uploads/x.csv"})

    def test_ml_split_requires_target(self):
        with self.assertRaises(ValueError):
            validate_job_parameters("ml_split", {"file_path": "uploads/x.csv"})

    def test_ml_train_requires_recipe(self):
        with self.assertRaises(ValueError):
            validate_job_parameters(
                "ml_train",
                {"file_path": "uploads/x.csv", "target_column": "y"},
            )


if __name__ == "__main__":
    unittest.main()
