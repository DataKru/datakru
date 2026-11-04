"""Models (dbt) project storage and job wiring."""

from __future__ import annotations

import os
import tempfile
import unittest
import zipfile
from unittest.mock import MagicMock, patch

from app.services import models_projects
from app.services.job_runner import SUPPORTED_JOB_TYPES, validate_job_parameters


class ModelsProjectTests(unittest.TestCase):
    def setUp(self):
        self._tmpdir = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmpdir.cleanup)
        self._cwd = os.getcwd()
        os.chdir(self._tmpdir.name)
        self.addCleanup(os.chdir, self._cwd)

    def test_sample_project_writes_dbt_layout(self):
        project = models_projects.write_sample_project(7, slug="sample")
        self.assertTrue(os.path.isfile(os.path.join(project["path"], "dbt_project.yml")))
        self.assertTrue(os.path.isfile(os.path.join(project["path"], "profiles.yml")))
        self.assertTrue(os.path.isfile(os.path.join(project["path"], "seeds", "orders.csv")))
        listed = models_projects.list_projects(7)
        self.assertEqual(len(listed), 1)
        self.assertEqual(listed[0]["slug"], "sample")

    def test_unpack_zip_finds_nested_dbt_project(self):
        staging = os.path.join(self._tmpdir.name, "pack")
        nested = os.path.join(staging, "my_proj")
        os.makedirs(os.path.join(nested, "models"))
        with open(os.path.join(nested, "dbt_project.yml"), "w", encoding="utf-8") as handle:
            handle.write("name: nested\nversion: 1.0.0\nconfig-version: 2\nprofile: datakru\n")
        zip_path = os.path.join(self._tmpdir.name, "proj.zip")
        with zipfile.ZipFile(zip_path, "w") as archive:
            archive.write(
                os.path.join(nested, "dbt_project.yml"),
                arcname="my_proj/dbt_project.yml",
            )
        os.makedirs("uploads/user_3/models", exist_ok=True)
        project = models_projects.unpack_project_zip(3, zip_path, slug="from-zip")
        self.assertTrue(project["has_dbt_project"])
        self.assertTrue(os.path.isfile(os.path.join(project["path"], "profiles.yml")))

    def test_resolve_blocks_path_escape(self):
        models_projects.write_sample_project(1, slug="ok")
        with self.assertRaises(PermissionError):
            models_projects.resolve_project_path(1, "/tmp")


class DbtJobValidationTests(unittest.TestCase):
    def test_dbt_run_is_supported(self):
        self.assertIn("dbt_run", SUPPORTED_JOB_TYPES)

    def test_dbt_run_requires_project_path(self):
        with self.assertRaises(ValueError):
            validate_job_parameters("dbt_run", {})

    def test_dbt_run_accepts_project_with_yml(self):
        with tempfile.TemporaryDirectory() as tmp:
            with open(os.path.join(tmp, "dbt_project.yml"), "w", encoding="utf-8") as handle:
                handle.write("name: t\nversion: 1.0.0\nconfig-version: 2\nprofile: datakru\n")
            validate_job_parameters("dbt_run", {"project_path": tmp})


class DbtExecutorTests(unittest.TestCase):
    def test_dbt_executable_prefers_venv_sibling(self):
        from app.services.dbt_executor import _dbt_executable
        import sys

        cmd = _dbt_executable()
        self.assertTrue(cmd)
        # Must not be bare "dbt" from PATH (Homebrew Cloud CLI conflict).
        self.assertNotEqual(cmd[0], "dbt")
        sibling = os.path.join(os.path.dirname(sys.executable), "dbt")
        if os.path.isfile(sibling):
            self.assertEqual(cmd, [sibling])
        else:
            self.assertEqual(cmd[:2], [sys.executable, "-m"])

    def test_executor_invokes_dbt_and_completes_lineage(self):
        from app.services.dbt_executor import execute_dbt_run_for_user

        with tempfile.TemporaryDirectory() as tmp:
            cwd = os.getcwd()
            os.chdir(tmp)
            try:
                project = models_projects.write_sample_project(9, slug="exec")
                results_path = os.path.join(project["path"], "target", "run_results.json")
                os.makedirs(os.path.dirname(results_path), exist_ok=True)
                with open(results_path, "w", encoding="utf-8") as handle:
                    handle.write('{"results": []}')

                def fake_run(args, *, project_path, env=None):
                    return MagicMock(returncode=0, stdout="ok", stderr="")

                with patch("app.services.dbt_executor._run_dbt", side_effect=fake_run):
                    with patch("app.services.dbt_executor.DataKruLineageTracker") as tracker_cls:
                        tracker = MagicMock()
                        tracker_cls.return_value = tracker
                        tracker.track_data_transformation.return_value = "lin-1"
                        payload = execute_dbt_run_for_user(
                            9,
                            project["path"],
                            run_tests=True,
                            job_id="job-1",
                        )
                self.assertTrue(os.path.isfile(payload["results_file"]))
                tracker.complete_data_transformation.assert_called_once()
            finally:
                os.chdir(cwd)


if __name__ == "__main__":
    unittest.main()
