"""Release regression tests: Shift artifacts must survive container replacement.

Production keeps /app/output on the container filesystem unless it is mounted on the PVC. These tests
simulate a replaced container (database and uploads kept, output/ gone) and check that nothing a user
could open disappears, that recovery only uses verified stored data, and that missing files never
produce an unhandled HTTP 500.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT))

_TEST_DB = REPO_ROOT / "tests" / "_shift_artifact_persistence.sqlite"
os.environ["DATABASE_URL"] = f"sqlite:///{_TEST_DB}"
os.environ["SHIFT_SCHEDULER_DISABLED"] = "1"
os.environ["SHIFT_LLM_NO_LOCAL_ENV"] = "1"  # tests never read the developer's .openaienv
os.environ["SHIFT_LLM_BUDGET_SHARED"] = "0"  # unit tests use the per-process spend counter only
os.environ["SHIFT_LLM_DISABLED"] = "1"
if _TEST_DB.exists():
    _TEST_DB.unlink()

import pandas as pd  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.database import Base, SessionLocal, engine  # noqa: E402
from app.main import app  # noqa: E402
from app.models.job import Job  # noqa: E402
from app.models.shift import ShiftRun  # noqa: E402
from app.models.user import User  # noqa: E402
from app.services.auth import create_access_token, get_password_hash  # noqa: E402
from app.services.shift import tools as shift_tools  # noqa: E402
from app.services.shift.artifacts import (  # noqa: E402
    recover_run_artifacts,
    run_artifact_dir,
    run_artifact_paths,
    shift_run_from_path,
)
from app.services.shift.scheduler import claim_due_workflows, execute_scheduled_workflow  # noqa: E402


def _notifications(db, wf):
    """Persisted in-app notifications for a workflow (table-backed)."""
    from app.services.shift import watches as _watches

    return _watches.list_notifications(db, wf)


FIXTURE_DIR = REPO_ROOT / "tests" / "fixtures" / "shift"
GOAL = "Every morning, use my sales and inventory data to tell me which products could run out in the next seven days."


def _make_user(username: str) -> User:
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        user = db.query(User).filter(User.username == username).first()
        if not user:
            user = User(
                username=username,
                email=f"{username}@example.com",
                hashed_password=get_password_hash("testpass"),
                full_name=username,
                is_active=True,
                is_admin=False,
            )
            db.add(user)
            db.commit()
            db.refresh(user)
        db.expunge(user)
        return user
    finally:
        db.close()


def _copy(user_id: int, fixture: str, prefix: str) -> tuple[str, str]:
    upload = REPO_ROOT / "uploads" / f"user_{user_id}"
    upload.mkdir(parents=True, exist_ok=True)
    src = FIXTURE_DIR / f"fixture_{fixture.lower()}"
    sales = upload / f"{prefix}_sales.csv"
    inv = upload / f"{prefix}_inventory.csv"
    shutil.copy2(src / "sales.csv", sales)
    shutil.copy2(src / "inventory.csv", inv)
    return (
        str(sales.relative_to(REPO_ROOT)).replace("\\", "/"),
        str(inv.relative_to(REPO_ROOT)).replace("\\", "/"),
    )


class _RecordingBackgroundTasks:
    """Stands in for the API handing a job to the queue: records it, runs nothing."""

    def __init__(self):
        self.jobs = []

    def add_task(self, fn, *args, **kwargs):
        self.jobs.append((fn, args, kwargs))


class ShiftArtifactPersistenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        os.chdir(REPO_ROOT)
        cls.user = _make_user("shift_persist")
        cls.other = _make_user("shift_persist_other")
        cls.cookies = {"session_token": create_access_token(data={"sub": cls.user.username})}
        cls.other_cookies = {"session_token": create_access_token(data={"sub": cls.other.username})}
        cls.client = TestClient(app)
        cls.workflows: set[str] = set()

    # -- helpers ---------------------------------------------------------------------------
    def _activate(self, prefix: str, **overrides) -> dict:
        sales, inv = _copy(self.user.id, "A", prefix)
        payload = {
            "instruction": GOAL,
            "sales_path": sales,
            "inventory_path": inv,
            "schedule_type": "interval",
            "interval_seconds": 12,
            "run_now": True,
            "run_async": False,
        }
        payload.update(overrides)
        resp = self.client.post("/api/shift/agent/activate", json=payload, cookies=self.cookies)
        self.assertEqual(resp.status_code, 200, resp.text)
        self.workflows.add(resp.json()["workflow_id"])
        return resp.json()

    def _deliver_and_run(self, wid: str, fixture: str) -> dict:
        resp = self.client.post(f"/api/shift/workflows/{wid}/deliver-sample?fixture={fixture}", cookies=self.cookies)
        self.assertEqual(resp.status_code, 200, resp.text)
        db = SessionLocal()
        try:
            wf = shift_tools.get_workflow_for_user(db, wid, self.user.id)
            rules = dict(wf.rules or {})
            schedule = dict(rules["schedule"])
            schedule["next_run_at"] = (datetime.now(timezone.utc) - timedelta(seconds=1)).isoformat()
            for key in ("claim_status", "claimed_slot_id", "claimed_batch_id", "last_slot_id"):
                schedule[key] = None
            rules["schedule"] = schedule
            wf.rules = rules
            db.commit()
            claim_due_workflows(db)
            wf = shift_tools.get_workflow_for_user(db, wid, self.user.id)
            result = execute_scheduled_workflow(db, wf, (wf.rules or {})["schedule"])
            self.assertEqual(result["status"], "succeeded", result)
            return result
        finally:
            db.close()

    def _evidence(self, wid: str, run_id: str | None = None, cookies=None):
        suffix = f"?run_id={run_id}" if run_id else ""
        return self.client.get(
            f"/api/shift/workflows/{wid}/evidence{suffix}", cookies=cookies or self.cookies
        )

    def _wipe_output(self) -> None:
        """A replaced container: database and uploads survive, the generated output does not.

        Only this test class's own workflows are removed, so local developer data is never touched.
        """
        for wid in self.workflows:
            shutil.rmtree(REPO_ROOT / "output" / f"user_{self.user.id}" / "shift" / wid, ignore_errors=True)

    def _read_csv(self, rel: str) -> pd.DataFrame:
        return pd.read_csv(REPO_ROOT / rel)

    def _explore(self, brief_csv: str, kind: str = "basic"):
        return self.client.post(
            "/api/eda/run-eda",
            json={"file_path": brief_csv, "analysis_types": [kind]},
            cookies=self.cookies,
        )

    # -- path resolution -------------------------------------------------------------------
    def test_artifact_paths_are_central_user_scoped_and_validated(self):
        paths = run_artifact_paths(self.user.id, "wf_1", "run_1")
        self.assertEqual(set(paths), {"brief.csv", "brief.json", "quality.json"})
        for path in paths.values():
            self.assertIn(f"user_{self.user.id}", path)
            self.assertIn(os.path.join("shift", "wf_1", "run_1"), path)
        for bad in ("../x", "a/b", "", "a b"):
            with self.assertRaises(ValueError):
                run_artifact_dir(self.user.id, bad, "run_1")
            with self.assertRaises(ValueError):
                run_artifact_dir(self.user.id, "wf_1", bad)

    def test_path_to_run_lookup_enforces_the_owner(self):
        body = self._activate("persist_owner")
        brief_csv = self._evidence(body["workflow_id"]).json()["brief_csv"]
        db = SessionLocal()
        try:
            run = shift_run_from_path(db, self.user.id, brief_csv)
            self.assertIsNotNone(run)
            self.assertEqual(run.run_id, body["brief"]["run_id"])
            # Another user's id with the same path never resolves a run.
            self.assertIsNone(shift_run_from_path(db, self.other.id, brief_csv))
            # Only known artifact names are recoverable.
            self.assertIsNone(shift_run_from_path(db, self.user.id, brief_csv.rsplit("/", 1)[0] + "/secrets.txt"))
        finally:
            db.close()

    # -- the reported failure --------------------------------------------------------------
    def test_container_replacement_keeps_brief_evidence_and_explore_working(self):
        body = self._activate("persist_main")
        wid = body["workflow_id"]
        run_id = body["brief"]["run_id"]
        ev = self._evidence(wid).json()
        brief_csv = ev["brief_csv"]
        self.assertEqual(ev["artifact_status"], "available")
        self.assertEqual(self._explore(brief_csv).status_code, 200)
        original = self._read_csv(brief_csv)

        self._wipe_output()
        self.assertFalse((REPO_ROOT / brief_csv).exists())

        # Reopening the saved workflow and the verified brief still works.
        resume = self.client.get(f"/api/shift/workflows/{wid}/resume", cookies=self.cookies)
        self.assertEqual(resume.status_code, 200, resume.text)
        brief = self.client.get(f"/api/shift/workflows/{wid}/brief?run_id={run_id}", cookies=self.cookies)
        self.assertEqual(brief.status_code, 200, brief.text)
        self.assertTrue(brief.json()["rows"])

        # Opening the workflow already rebuilt the files from the stored verified brief.
        ev2 = self._evidence(wid, run_id).json()
        self.assertIn(ev2["artifact_status"], ("recovered", "available"), ev2)
        self.assertEqual(ev2["brief_csv"], brief_csv)
        for name in ("brief.csv", "brief.json", "quality.json"):
            self.assertTrue((REPO_ROOT / brief_csv).parent.joinpath(name).exists(), name)
        recovered = self._read_csv(brief_csv)
        pd.testing.assert_frame_equal(original, recovered)
        meta = json.loads((REPO_ROOT / brief_csv).parent.joinpath("brief.json").read_text())
        self.assertTrue(meta["recovered_from_database"])
        self.assertEqual(meta["run_id"], run_id)

        # Explore works again, and the saved workflow keeps its state.
        self.assertEqual(self._explore(brief_csv).status_code, 200)
        self.assertEqual(self._evidence(wid, run_id).json()["artifact_status"], "available")

    def test_explore_rebuilds_a_missing_brief_without_opening_evidence_first(self):
        body = self._activate("persist_explore")
        brief_csv = self._evidence(body["workflow_id"]).json()["brief_csv"]
        original = self._read_csv(brief_csv)
        self._wipe_output()
        for url, payload in (
            ("/api/eda/run-eda", {"file_path": brief_csv, "analysis_types": ["basic"]}),
            ("/api/eda/run-auto-eda", {"file_path": brief_csv}),
            ("/api/ingestion/files/preview", {"file_path": brief_csv}),
            ("/api/ingestion/files/columns", {"file_path": brief_csv}),
        ):
            self._wipe_output()
            resp = self.client.post(url, json=payload, cookies=self.cookies)
            self.assertEqual(resp.status_code, 200, f"{url}: {resp.status_code} {resp.text[:200]}")
        pd.testing.assert_frame_equal(original, self._read_csv(brief_csv))

    def test_recent_files_still_lists_shift_briefs_after_replacement(self):
        body = self._activate("persist_recent")
        brief_csv = self._evidence(body["workflow_id"]).json()["brief_csv"]
        self._wipe_output()
        resp = self.client.get("/api/ingestion/recent-files?include_outputs=true", cookies=self.cookies)
        self.assertEqual(resp.status_code, 200, resp.text)
        paths = [f["path"] for f in resp.json()["files"]]
        self.assertIn(brief_csv, paths)

    # -- recovery never uses newer data ----------------------------------------------------
    def test_recovery_uses_the_verified_brief_not_newer_input_files(self):
        body = self._activate("persist_history")
        wid = body["workflow_id"]
        first_run = body["brief"]["run_id"]
        first_csv = self._evidence(wid, first_run).json()["brief_csv"]
        first_original = self._read_csv(first_csv)

        self._deliver_and_run(wid, "D")  # newer data replaces the workflow inputs
        latest = self.client.get(f"/api/shift/workflows/{wid}/brief", cookies=self.cookies).json()
        self.assertNotEqual(latest["run_id"], first_run)

        self._wipe_output()
        ev = self._evidence(wid, first_run).json()
        self.assertEqual(ev["artifact_status"], "recovered")
        self.assertEqual(ev["run_id"], first_run)
        pd.testing.assert_frame_equal(first_original, self._read_csv(first_csv))
        self.assertEqual(self._explore(first_csv).status_code, 200)

        # Overwrite the input CSVs with different data; a rebuild must not read them.
        sales = REPO_ROOT / body["activation"].get("sales_path", "")
        db = SessionLocal()
        try:
            wf = shift_tools.get_workflow_for_user(db, wid, self.user.id)
            sales = REPO_ROOT / wf.sales_path
        finally:
            db.close()
        sales.write_text("order_date,product_id,quantity\n2030-01-01,ZZZ,99999\n")
        self._wipe_output()
        self.assertEqual(self._evidence(wid, first_run).json()["artifact_status"], "recovered")
        pd.testing.assert_frame_equal(first_original, self._read_csv(first_csv))

    def test_recovery_never_overwrites_existing_files(self):
        body = self._activate("persist_noover")
        wid = body["workflow_id"]
        run_id = body["brief"]["run_id"]
        brief_csv = self._evidence(wid).json()["brief_csv"]
        path = REPO_ROOT / brief_csv
        path.write_text("marker\n1\n")
        db = SessionLocal()
        try:
            run = db.query(ShiftRun).filter(ShiftRun.run_id == run_id).one()
            result = recover_run_artifacts(db, run)
        finally:
            db.close()
        self.assertEqual(result["status"], "available")
        self.assertEqual(path.read_text(), "marker\n1\n")

    # -- errors are clear, never an unhandled 500 ------------------------------------------
    def test_unrecoverable_artifact_returns_a_clear_410_not_500(self):
        body = self._activate("persist_gone")
        wid = body["workflow_id"]
        run_id = body["brief"]["run_id"]
        brief_csv = self._evidence(wid).json()["brief_csv"]
        db = SessionLocal()
        try:
            run = db.query(ShiftRun).filter(ShiftRun.run_id == run_id).one()
            run.brief_json = None  # nothing verified is stored for this run
            job = db.query(Job).filter(Job.job_id == run.job_id).one()
            job.result_summary = None
            db.commit()
        finally:
            db.close()
        self._wipe_output()

        ev = self._evidence(wid, run_id)
        self.assertEqual(ev.status_code, 200, ev.text)
        self.assertEqual(ev.json()["artifact_status"], "unavailable")
        self.assertTrue(ev.json()["artifact_message"])

        for url, payload in (
            ("/api/eda/run-eda", {"file_path": brief_csv, "analysis_types": ["basic"]}),
            ("/api/eda/run-auto-eda", {"file_path": brief_csv}),
            ("/api/ingestion/files/preview", {"file_path": brief_csv}),
            ("/api/ingestion/files/columns", {"file_path": brief_csv}),
        ):
            resp = self.client.post(url, json=payload, cookies=self.cookies)
            self.assertEqual(resp.status_code, 410, f"{url}: {resp.status_code} {resp.text[:200]}")
            self.assertIn("detail", resp.json())
            self.assertGreater(len(resp.json()["detail"]), 20)
        # Approval and schedule state are untouched.
        resume = self.client.get(f"/api/shift/workflows/{wid}/resume", cookies=self.cookies)
        self.assertEqual(resume.status_code, 200)
        self.assertTrue(resume.json().get("schedule"))

    def test_unknown_or_foreign_paths_return_4xx(self):
        body = self._activate("persist_foreign")
        brief_csv = self._evidence(body["workflow_id"]).json()["brief_csv"]
        self._wipe_output()
        missing = self._explore("output/user_%d/shift/nope/nope/brief.csv" % self.user.id)
        self.assertEqual(missing.status_code, 404, missing.text)
        notes = self.client.post(
            "/api/eda/run-eda",
            json={"file_path": f"output/user_{self.user.id}/not_a_file.csv", "analysis_types": ["basic"]},
            cookies=self.cookies,
        )
        self.assertEqual(notes.status_code, 404, notes.text)
        # Another user can neither read nor trigger a rebuild of this user's artifact.
        foreign = self.client.post(
            "/api/eda/run-eda",
            json={"file_path": brief_csv, "analysis_types": ["basic"]},
            cookies=self.other_cookies,
        )
        self.assertIn(foreign.status_code, (403, 404), foreign.text)
        self.assertFalse((REPO_ROOT / brief_csv).exists(), "a foreign request must not rebuild the file")
        foreign_ev = self._evidence(body["workflow_id"], cookies=self.other_cookies)
        self.assertEqual(foreign_ev.status_code, 404)

    # -- worker and API share artifacts ----------------------------------------------------
    def test_worker_generated_artifacts_are_readable_by_the_api(self):
        sales, inv = _copy(self.user.id, "A", "persist_worker")
        db = SessionLocal()
        try:
            body = self._activate("persist_worker_seed", run_now=False)
            wf = shift_tools.get_workflow_for_user(db, body["workflow_id"], self.user.id)
            wf.sales_path, wf.inventory_path = sales, inv
            db.commit()
            tasks = _RecordingBackgroundTasks()
            run, job = shift_tools.build_and_run_stockout(
                db, self.user.id, wf, background_tasks=tasks, run_async=True
            )
            self.assertEqual(len(tasks.jobs), 1)
            run_id, job_id, wid = run.run_id, job.job_id, wf.workflow_id
        finally:
            db.close()

        # A separate process plays the worker: same database and volume, no API objects.
        env = dict(os.environ)
        # Under `unittest discover` the engine belongs to whichever test module imported first.
        env["DATABASE_URL"] = engine.url.render_as_string(hide_password=False)
        code = (
            "from app.services.job_runner import run_job_by_id; "
            f"run_job_by_id({job_id!r})"
        )
        proc = subprocess.run(
            [sys.executable, "-c", code], cwd=REPO_ROOT, env=env, capture_output=True, text=True, timeout=180
        )
        self.assertEqual(proc.returncode, 0, proc.stderr[-1500:])

        # The UI polls the live state, which picks up the finished job.
        live = self.client.get(f"/api/shift/workflows/{wid}/live", cookies=self.cookies)
        self.assertEqual(live.status_code, 200, live.text)
        ev = self._evidence(wid, run_id)
        self.assertEqual(ev.status_code, 200, ev.text)
        data = ev.json()
        self.assertEqual(data["artifact_status"], "available", data)
        self.assertTrue((REPO_ROOT / data["brief_csv"]).exists())
        self.assertEqual(self._explore(data["brief_csv"]).status_code, 200)

    # -- continuing after a replacement ----------------------------------------------------
    def test_delivery_scheduled_run_and_watch_evaluation_work_after_replacement(self):
        body = self._activate("persist_flow")
        wid = body["workflow_id"]
        first_run = body["brief"]["run_id"]
        self._deliver_and_run(wid, "D")
        proposed = self.client.post(f"/api/shift/workflows/{wid}/ask", cookies=self.cookies, json={"question": "Tell me when P2 gets back to seven days of cover."}).json()
        approve = {
            "question": "Tell me when P2 gets back to seven days of cover.",
            "approve_watch": True,
            "proposal_id": proposed["proposal"]["proposal_id"],
            "watch_product_id": "P2",
            "watch_threshold_days": 7,
        }
        resp = self.client.post(f"/api/shift/workflows/{wid}/ask", json=approve, cookies=self.cookies)
        self.assertEqual(resp.status_code, 200, resp.text)

        self._wipe_output()

        # Saved workflow and the historical brief still open; Explore still works on it.
        old_ev = self._evidence(wid, first_run).json()
        self.assertIn(old_ev["artifact_status"], ("recovered", "available"))
        self.assertEqual(self._explore(old_ev["brief_csv"]).status_code, 200)

        # New data arrives; the scheduler processes it into a new verified brief with new artifacts.
        self._deliver_and_run(wid, "E")
        latest = self.client.get(f"/api/shift/workflows/{wid}/brief", cookies=self.cookies).json()
        self.assertNotEqual(latest["run_id"], first_run)
        new_ev = self._evidence(wid).json()
        self.assertEqual(new_ev["artifact_status"], "available")
        self.assertTrue((REPO_ROOT / new_ev["brief_csv"]).exists())
        self.assertEqual(self._explore(new_ev["brief_csv"]).status_code, 200)

        # The watch was evaluated against the new brief.
        db = SessionLocal()
        try:
            wf = shift_tools.get_workflow_for_user(db, wid, self.user.id)
            notes = [n for n in _notifications(db, wf) if n.get("product_id") == "P2"]
            self.assertEqual(len(notes), 1, notes)
            self.assertEqual(wf.last_verified_run_id, latest["run_id"])
        finally:
            db.close()


if __name__ == "__main__":
    unittest.main()
