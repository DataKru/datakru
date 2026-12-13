"""Deterministic brief selection: the authoritative latest verified brief vs. the latest execution attempt.

Regression for the QA defect where two runs created in the same second made the workspace (and Ask Shift)
show 7 March while the picker, the database pointer and the default brief endpoint said 8 March.

Fixtures: A = 7 March (P2 20 days), D = 8 March (P2 5 days, 9 extra units for 14 days), E = 9 March (P2 8.75).
"""

from __future__ import annotations

import os
import shutil
import sys
import threading
import unittest
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT))
sys.path.insert(0, str(REPO_ROOT / "tests"))

_TEST_DB = REPO_ROOT / "tests" / "_shift_run_selection.sqlite"
os.environ["DATABASE_URL"] = f"sqlite:///{_TEST_DB}"
os.environ["SHIFT_SCHEDULER_DISABLED"] = "1"
os.environ["SHIFT_LLM_NO_LOCAL_ENV"] = "1"
os.environ["SHIFT_LLM_BUDGET_SHARED"] = "0"  # unit tests use the per-process spend counter only
os.environ["SHIFT_LLM_DISABLED"] = "1"
if _TEST_DB.exists():
    _TEST_DB.unlink()

from fastapi.testclient import TestClient  # noqa: E402

from app.database import Base, SessionLocal, engine  # noqa: E402
from app.main import app  # noqa: E402
from app.models.shift import ShiftRun, ShiftWorkflow  # noqa: E402
from app.models.user import User  # noqa: E402
from app.services.auth import create_access_token, get_password_hash  # noqa: E402
from app.services.shift import runs as shift_runs  # noqa: E402
from app.services.shift import tools as shift_tools  # noqa: E402
from app.services.shift.scheduler import claim_due_workflows, execute_scheduled_workflow  # noqa: E402

FIXTURE_DIR = REPO_ROOT / "tests" / "fixtures" / "shift"
GOAL = "Every morning at 8:30, check my sales and inventory and tell me which products could run out in the next seven days."
MAR7, MAR8, MAR9 = "2026-03-07", "2026-03-08", "2026-03-09"
SAME_INSTANT = datetime(2026, 3, 10, 9, 0, 0)


def _user(name: str) -> User:
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        u = db.query(User).filter(User.username == name).first()
        if not u:
            u = User(username=name, email=f"{name}@example.com", hashed_password=get_password_hash("x"), full_name=name, is_active=True, is_admin=False)
            db.add(u)
            db.commit()
            db.refresh(u)
        db.expunge(u)
        return u
    finally:
        db.close()


def _copy(user_id: int, fixture: str, prefix: str):
    upload = REPO_ROOT / "uploads" / f"user_{user_id}"
    upload.mkdir(parents=True, exist_ok=True)
    src = FIXTURE_DIR / f"fixture_{fixture.lower()}"
    sales, inv = upload / f"{prefix}_sales.csv", upload / f"{prefix}_inventory.csv"
    shutil.copy2(src / "sales.csv", sales)
    shutil.copy2(src / "inventory.csv", inv)
    return str(sales.relative_to(REPO_ROOT)).replace("\\", "/"), str(inv.relative_to(REPO_ROOT)).replace("\\", "/")


class RunSelectionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        os.chdir(REPO_ROOT)
        cls.user = _user("shift_runsel_a")
        cls.other = _user("shift_runsel_b")
        cls.cookies = {"session_token": create_access_token(data={"sub": cls.user.username})}
        cls.other_cookies = {"session_token": create_access_token(data={"sub": cls.other.username})}
        cls.client = TestClient(app)
        cls.shared = cls.flow("runsel_shared", ("D", "E"))

    # ---- helpers -------------------------------------------------------------------------------
    @classmethod
    def flow(cls, prefix: str, deliveries=("D",)) -> str:
        sales, inv = _copy(cls.user.id, "A", prefix)
        r = cls.client.post(
            "/api/shift/agent/activate",
            json={
                "instruction": GOAL,
                "sales_path": sales,
                "inventory_path": inv,
                "schedule_type": "interval",
                "interval_seconds": 12,
                "run_now": True,
                "run_async": False,
            },
            cookies=cls.cookies,
        )
        assert r.status_code == 200, r.text
        wid = r.json()["workflow_id"]
        for fixture in deliveries:
            cls.deliver_and_run(wid, fixture)
        return wid

    @classmethod
    def deliver_and_run(cls, wid: str, fixture: str) -> dict:
        r = cls.client.post(f"/api/shift/workflows/{wid}/deliver-sample?fixture={fixture}", cookies=cls.cookies)
        assert r.status_code == 200, r.text
        db = SessionLocal()
        try:
            wf = shift_tools.get_workflow_for_user(db, wid, cls.user.id)
            rules = dict(wf.rules or {})
            schedule = dict(rules["schedule"])
            schedule["next_run_at"] = (datetime.now(timezone.utc) - timedelta(seconds=1)).isoformat()
            for key in ("claim_status", "claimed_slot_id", "claimed_batch_id", "last_slot_id"):
                schedule[key] = None
            rules["schedule"] = schedule
            wf.rules = rules
            db.commit()
            claim_due_workflows(db)
            wf = shift_tools.get_workflow_for_user(db, wid, cls.user.id)
            result = execute_scheduled_workflow(db, wf, (wf.rules or {})["schedule"])
            assert result["status"] == "succeeded", result
            return result
        finally:
            db.close()

    @classmethod
    def runs(cls, wid: str) -> list:
        db = SessionLocal()
        try:
            return [
                (r.id, r.run_id, r.status, (r.brief_json or {}).get("as_of_date"))
                for r in db.query(ShiftRun).filter(ShiftRun.workflow_id == wid).order_by(ShiftRun.id).all()
            ]
        finally:
            db.close()

    @classmethod
    def tie_created_at(cls, wid: str, *, reverse: bool = False) -> None:
        """Give every run of the workflow the identical creation instant (optionally with the older run
        looking *newer* to a created_at sort, as clock skew or a coarse timestamp column would)."""
        db = SessionLocal()
        try:
            rows = db.query(ShiftRun).filter(ShiftRun.workflow_id == wid).order_by(ShiftRun.id).all()
            for index, row in enumerate(rows):
                row.created_at = SAME_INSTANT + (timedelta(seconds=len(rows) - index) if reverse else timedelta(0))
            db.commit()
        finally:
            db.close()

    def get(self, path: str, expect: int = 200, cookies=None):
        r = self.client.get(path, cookies=cookies or self.cookies)
        self.assertEqual(r.status_code, expect, r.text)
        return r.json()

    def resume(self, wid):
        return self.get(f"/api/shift/workflows/{wid}/resume")

    def brief(self, wid, run_id=None):
        q = f"?run_id={run_id}" if run_id else ""
        return self.get(f"/api/shift/workflows/{wid}/brief{q}")

    def ask(self, wid, question, run_id=None):
        body = {"question": question}
        if run_id:
            body["run_id"] = run_id
        r = self.client.post(f"/api/shift/workflows/{wid}/ask", json=body, cookies=self.cookies)
        self.assertEqual(r.status_code, 200, r.text)
        return r.json()

    @staticmethod
    def p2(brief: dict):
        return next(r for r in brief["rows"] if r["product_id"] == "P2")

    def verified_pointer(self, wid):
        db = SessionLocal()
        try:
            return db.query(ShiftWorkflow).filter(ShiftWorkflow.workflow_id == wid).first().last_verified_run_id
        finally:
            db.close()

    def run_id_for(self, wid, as_of):
        return next(rid for (_i, rid, st, d) in self.runs(wid) if d == as_of and st == "succeeded")

    def assert_everything_points_at(self, wid, as_of, p2_days):
        """Resume, default brief, evidence, timeline, runs list and the live snapshot agree on one run."""
        pointer = self.verified_pointer(wid)
        res = self.resume(wid)
        self.assertEqual(res["brief"]["as_of_date"], as_of)
        self.assertEqual(res["brief"]["run_id"], pointer)
        self.assertEqual(res["evidence"]["run_id"], pointer)
        self.assertEqual(self.p2(res["brief"])["days_remaining"], p2_days)
        default = self.brief(wid)
        self.assertEqual((default["run_id"], default["as_of_date"]), (pointer, as_of))
        self.assertEqual(default["latest_verified_run_id"], pointer)
        self.assertTrue(default["is_latest_verified"])
        self.assertEqual(self.get(f"/api/shift/workflows/{wid}/evidence")["run_id"], pointer)
        self.assertEqual(self.get(f"/api/shift/workflows/{wid}/timeline")["run_id"], pointer)
        self.assertEqual(self.get(f"/api/shift/workflows/{wid}")["last_verified_brief"]["run_id"], pointer)
        self.assertEqual(self.get(f"/api/shift/workflows/{wid}/live")["last_verified_run_id"], pointer)

    # ---- sanity: the sample numbers the spec relies on ----------------------------------------
    def test_sample_numbers_per_date(self):
        wid = self.shared
        by_date = {d: rid for (_i, rid, st, d) in self.runs(wid) if st == "succeeded"}
        self.assertEqual(set(by_date), {MAR7, MAR8, MAR9})
        self.assertEqual(self.p2(self.brief(wid, by_date[MAR7]))["days_remaining"], 20.0)
        self.assertEqual(self.p2(self.brief(wid, by_date[MAR8]))["days_remaining"], 5.0)
        self.assertEqual(self.p2(self.brief(wid, by_date[MAR9]))["days_remaining"], 8.75)

    # ---- A. two verified runs, identical created_at ---------------------------------------------
    def test_A_two_verified_runs_with_identical_created_at(self):
        wid = self.flow("runsel_a", ("D",))
        for reverse in (False, True):  # tied, and older-looks-newer
            self.tie_created_at(wid, reverse=reverse)
            self.assert_everything_points_at(wid, MAR8, 5.0)
            res = self.resume(wid)
            self.assertEqual(res["latest_run"]["run_id"], res["brief"]["run_id"])  # latest attempt == highest id
        listing = self.get(f"/api/shift/workflows/{wid}/runs")
        ids = [r["run_id"] for r in listing]
        self.assertEqual(ids, [rid for (_i, rid, _s, _d) in sorted(self.runs(wid), reverse=True)])
        self.assertTrue(listing[0]["is_latest_attempt"] and listing[0]["is_latest_verified"])

    # ---- B. three verified runs, identical created_at --------------------------------------------
    def test_B_three_verified_runs_with_identical_created_at(self):
        wid = self.shared
        for reverse in (False, True):
            self.tie_created_at(wid, reverse=reverse)
            self.assert_everything_points_at(wid, MAR9, 8.75)
        # Ask Shift defaults to the same run the workspace shows
        out = self.ask(wid, "Which products could run out?")
        self.assertEqual(out["answered_run_id"], self.verified_pointer(wid))
        self.assertTrue(out["is_latest_verified"])
        self.assertIn("2026-03-09", out["answer"])

    # ---- C. verified run followed by a failed run -----------------------------------------------
    def test_C_success_then_failed_run_keeps_the_verified_brief(self):
        wid = self.flow("runsel_c", ("D",))
        pointer = self.verified_pointer(wid)
        failed_id = str(uuid.uuid4())
        db = SessionLocal()
        try:
            wf = db.query(ShiftWorkflow).filter(ShiftWorkflow.workflow_id == wid).first()
            db.add(ShiftRun(run_id=failed_id, workflow_id=wid, user_id=self.user.id, status="failed", error_message="Inventory file is missing a column", created_at=SAME_INSTANT))
            wf.status = "stale"
            db.commit()
        finally:
            db.close()
        self.tie_created_at(wid)
        res = self.resume(wid)
        self.assertEqual(res["latest_run"]["run_id"], failed_id)  # latest attempt is the failure...
        self.assertEqual(res["brief"]["run_id"], pointer)  # ...but the brief is still the verified one
        self.assertEqual(res["brief"]["as_of_date"], MAR8)
        self.assertEqual(res["brief"]["latest_run_status"], "failed")
        self.assertTrue(res["brief"]["stale"])
        self.assertEqual(self.verified_pointer(wid), pointer)
        default = self.brief(wid)
        self.assertEqual((default["run_id"], default["as_of_date"]), (pointer, MAR8))
        out = self.ask(wid, "Which products could run out?")
        self.assertEqual(out["answered_run_id"], pointer)
        self.assertIn("last verified brief", out["answer"])  # says plainly the refresh did not complete

    # ---- D. verified run followed by a pending run -----------------------------------------------
    def test_D_success_then_pending_run_never_replaces_the_verified_brief(self):
        wid = self.flow("runsel_d", ("D",))
        pointer = self.verified_pointer(wid)
        pending_id = str(uuid.uuid4())
        db = SessionLocal()
        try:
            db.add(ShiftRun(run_id=pending_id, workflow_id=wid, user_id=self.user.id, status="pending", created_at=SAME_INSTANT))
            db.commit()
        finally:
            db.close()
        for status in ("pending", "running"):
            db = SessionLocal()
            try:
                db.query(ShiftRun).filter(ShiftRun.run_id == pending_id).update({"status": status})
                db.commit()
            finally:
                db.close()
            res = self.resume(wid)
            self.assertEqual(res["latest_run"]["run_id"], pending_id)
            self.assertEqual(res["latest_run"]["status"], status)
            self.assertEqual(res["brief"]["run_id"], pointer)
            self.assertEqual(self.p2(res["brief"])["days_remaining"], 5.0)
            self.assertFalse(res["brief"]["stale"])
            live = self.get(f"/api/shift/workflows/{wid}/live")
            self.assertEqual((live["last_verified_run_id"], live["latest_run_id"], live["latest_run_status"]), (pointer, pending_id, status))
        out = self.ask(wid, "How many extra units would give P2 14 days of cover?")
        self.assertEqual(out["answered_run_id"], pointer)
        self.assertEqual(out["extra_units"], 9)
        # the pending run is not offered as a brief
        listing = {r["run_id"]: r for r in self.get(f"/api/shift/workflows/{wid}/runs")}
        self.assertTrue(listing[pending_id]["is_latest_attempt"] and not listing[pending_id]["is_latest_verified"])
        self.assertTrue(listing[pointer]["is_latest_verified"])

    # ---- E. explicit historical deep link followed by refresh -------------------------------------
    def test_E_deep_link_survives_refresh_and_is_not_replaced_by_newer_runs(self):
        wid = self.shared
        old = self.run_id_for(wid, MAR7)
        latest = self.verified_pointer(wid)
        for _refresh in range(3):
            b = self.brief(wid, old)
            self.assertEqual((b["run_id"], b["as_of_date"], b["selected_run_id"]), (old, MAR7, old))
            self.assertFalse(b["is_latest_verified"])
            self.assertEqual(b["latest_verified_run_id"], latest)
            self.assertEqual(self.p2(b)["days_remaining"], 20.0)
            ev = self.get(f"/api/shift/workflows/{wid}/evidence?run_id={old}")
            self.assertEqual(ev["run_id"], old)
        # a plain reload (no run in the URL) goes to the latest verified brief
        self.assertEqual(self.resume(wid)["brief"]["run_id"], latest)
        # a run from another workflow/user is refused, not silently substituted
        self.get(f"/api/shift/workflows/{wid}/brief?run_id={uuid.uuid4()}", expect=404)

    # ---- F. new scheduled delivery while reviewing history ----------------------------------------
    def test_F_new_delivery_while_reviewing_history_keeps_the_selection(self):
        wid = self.flow("runsel_f", ("D",))
        march7, march8 = self.run_id_for(wid, MAR7), self.run_id_for(wid, MAR8)
        viewing = self.brief(wid, march7)
        self.assertEqual(viewing["as_of_date"], MAR7)
        self.deliver_and_run(wid, "E")  # a new brief arrives while the old one is open
        march9 = self.verified_pointer(wid)
        self.assertNotIn(march9, (march7, march8))
        again = self.brief(wid, march7)
        self.assertEqual((again["run_id"], again["as_of_date"]), (march7, MAR7))
        self.assertEqual(again["latest_verified_run_id"], march9)
        live = self.get(f"/api/shift/workflows/{wid}/live")
        self.assertEqual((live["last_verified_run_id"], live["verified_as_of_date"]), (march9, MAR9))
        self.assertEqual(self.resume(wid)["brief"]["run_id"], march9)
        # Ask against the pinned brief answers from it and says so
        out = self.ask(wid, "How many extra units would give P2 14 days of cover?", run_id=march8)
        self.assertEqual(out["answered_run_id"], march8)
        self.assertFalse(out["is_latest_verified"])

    # ---- G. back / forward navigation ---------------------------------------------------------------
    def test_G_back_and_forward_navigation_is_stateless_and_exact(self):
        wid = self.shared
        by_date = {d: rid for (_i, rid, st, d) in self.runs(wid) if st == "succeeded"}
        trail = [MAR9, MAR7, MAR8, MAR9, MAR8, MAR7]  # every history step, forwards and backwards
        for as_of in trail:
            b = self.brief(wid, by_date[as_of])
            ev = self.get(f"/api/shift/workflows/{wid}/evidence?run_id={by_date[as_of]}")
            self.assertEqual((b["run_id"], b["as_of_date"], ev["run_id"]), (by_date[as_of], as_of, by_date[as_of]))
        js = (REPO_ROOT / "static" / "js" / "shift_ui.js").read_text()
        # popstate re-selects by the run in the URL, falling back to the latest verified brief
        self.assertIn("showRun(run || state.latestVerifiedId, { noUrl: true })", js)
        self.assertIn('window.addEventListener("popstate"', js)

    # ---- H. Ask Shift on the selected historical brief ------------------------------------------------
    def test_H_ask_uses_the_selected_historical_brief(self):
        wid = self.shared
        by_date = {d: rid for (_i, rid, st, d) in self.runs(wid) if st == "succeeded"}
        out = self.ask(wid, "How many extra units would give P2 14 days of cover?", run_id=by_date[MAR8])
        self.assertEqual((out["answered_run_id"], out["extra_units"], out["as_of_date"]), (by_date[MAR8], 9, MAR8))
        self.assertIn("2026-03-08", out["answer"])
        out = self.ask(wid, "Which products could run out?", run_id=by_date[MAR7])
        self.assertEqual((out["answered_run_id"], out["as_of_date"]), (by_date[MAR7], MAR7))
        out = self.ask(wid, "Why did P2 become a risk?", run_id=by_date[MAR9])
        self.assertEqual(out["answered_run_id"], by_date[MAR9])
        self.assertIn("8.75", out["answer"])
        # a run that is not this workflow's is refused, never silently swapped for the latest
        r = self.client.post(f"/api/shift/workflows/{wid}/ask", json={"question": "Which products could run out?", "run_id": str(uuid.uuid4())}, cookies=self.cookies)
        self.assertEqual(r.status_code, 404)

    # ---- I. concurrent / delayed responses ---------------------------------------------------------------
    def test_I_concurrent_reads_are_each_internally_consistent(self):
        wid = self.shared
        by_date = {d: rid for (_i, rid, st, d) in self.runs(wid) if st == "succeeded"}
        errors = []

        def reader(as_of):
            local = TestClient(app)
            for _ in range(4):
                b = local.get(f"/api/shift/workflows/{wid}/brief?run_id={by_date[as_of]}", cookies=self.cookies).json()
                ev = local.get(f"/api/shift/workflows/{wid}/evidence?run_id={by_date[as_of]}", cookies=self.cookies).json()
                if (b.get("run_id"), b.get("as_of_date"), ev.get("run_id")) != (by_date[as_of], as_of, by_date[as_of]):
                    errors.append((as_of, b.get("as_of_date"), ev.get("run_id")))

        with ThreadPoolExecutor(max_workers=6) as pool:
            list(pool.map(reader, [MAR7, MAR8, MAR9, MAR7, MAR8, MAR9]))
        self.assertEqual(errors, [])

    def test_I_a_late_finishing_older_run_cannot_roll_the_pointer_back(self):
        wid = self.flow("runsel_i", ("D", "E"))
        by_date = {d: rid for (_i, rid, st, d) in self.runs(wid) if st == "succeeded"}
        db = SessionLocal()
        try:
            wf = db.query(ShiftWorkflow).filter(ShiftWorkflow.workflow_id == wid).first()
            march8 = db.query(ShiftRun).filter(ShiftRun.run_id == by_date[MAR8]).first()
            march9 = db.query(ShiftRun).filter(ShiftRun.run_id == by_date[MAR9]).first()
            self.assertEqual(wf.last_verified_run_id, march9.run_id)
            self.assertFalse(shift_runs.may_advance_verified(db, wf, march8))
            self.assertTrue(shift_runs.may_advance_verified(db, wf, march9))
            # pretend 8 March is only now reporting completion: forget its stored result and re-sync it
            march8.status = "running"
            march8.brief_json = None
            db.commit()
            shift_tools.sync_run_from_job(db, march8, wf)
            db.refresh(march8)
            db.refresh(wf)
            self.assertEqual(march8.status, "succeeded")  # it keeps its own result for deep links
            self.assertEqual(wf.last_verified_run_id, march9.run_id)  # but never becomes "latest"
            # no pointer yet / dangling pointer: any verified run may take it
            self.assertTrue(shift_runs.may_advance_verified(db, ShiftWorkflow(workflow_id=wid, last_verified_run_id=None), march8))
            self.assertTrue(shift_runs.may_advance_verified(db, ShiftWorkflow(workflow_id=wid, last_verified_run_id="gone"), march8))
        finally:
            db.close()
        self.assertEqual(self.resume(wid)["brief"]["run_id"], by_date[MAR9])

    def test_I_the_ui_drops_stale_and_superseded_responses(self):
        js = (REPO_ROOT / "static" / "js" / "shift_ui.js").read_text()
        for needle in (
            "var seq = ++state.selectSeq;",
            "seq !== state.selectSeq",
            "state.selecting",
            "var shown = (state.brief && state.brief.run_id) || selectedRunId;",
            "(!userInitiated && (state.selecting || state.viewRunId))",
        ):
            self.assertIn(needle, js)

    # ---- J. previously saved workflows stay readable ----------------------------------------------------
    def test_J_saved_workflows_without_or_with_a_dangling_pointer_stay_readable(self):
        wid = self.flow("runsel_j", ("D", "E"))
        newest = self.verified_pointer(wid)
        for pointer in (None, "no-such-run"):
            db = SessionLocal()
            try:
                db.query(ShiftWorkflow).filter(ShiftWorkflow.workflow_id == wid).update({"last_verified_run_id": pointer})
                db.commit()
            finally:
                db.close()
            self.tie_created_at(wid)
            res = self.resume(wid)
            self.assertEqual((res["brief"]["run_id"], res["brief"]["as_of_date"]), (newest, MAR9))
            self.assertEqual(self.brief(wid)["run_id"], newest)
            self.assertEqual(self.ask(wid, "Which products could run out?")["answered_run_id"], newest)
        # and the other user cannot read any of it
        self.get(f"/api/shift/workflows/{wid}/resume", expect=404, cookies=self.other_cookies)

    # ---- helpers behave --------------------------------------------------------------------------------
    def test_runs_helpers_order_by_insertion_not_timestamp(self):
        wid = self.shared
        self.tie_created_at(wid, reverse=True)
        db = SessionLocal()
        try:
            wf = db.query(ShiftWorkflow).filter(ShiftWorkflow.workflow_id == wid).first()
            ids = [r.id for r in shift_runs.succeeded_runs(db, wf)]
            self.assertEqual(ids, sorted(ids, reverse=True))
            self.assertEqual(shift_runs.latest_attempt(db, wf).id, ids[0])
            self.assertEqual(shift_runs.latest_verified(db, wf).run_id, wf.last_verified_run_id)
        finally:
            db.close()


if __name__ == "__main__":
    unittest.main()
