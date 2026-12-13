"""Regression tests for the Shift local QA list (schedule time, watches, run links, live state)."""

from __future__ import annotations

import os
import shutil
import sys
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT))

_TEST_DB = REPO_ROOT / "tests" / "_shift_qa_fixes.sqlite"
os.environ["DATABASE_URL"] = f"sqlite:///{_TEST_DB}"
os.environ["SHIFT_SCHEDULER_DISABLED"] = "1"
os.environ["SHIFT_LLM_NO_LOCAL_ENV"] = "1"  # tests never read the developer's .openaienv
os.environ["SHIFT_LLM_BUDGET_SHARED"] = "0"  # unit tests use the per-process spend counter only
os.environ["SHIFT_LLM_DISABLED"] = "1"
if _TEST_DB.exists():
    _TEST_DB.unlink()

from fastapi.testclient import TestClient  # noqa: E402

from app.database import Base, SessionLocal, engine  # noqa: E402
from app.main import app  # noqa: E402
from app.models.user import User  # noqa: E402
from app.services.auth import create_access_token, get_password_hash  # noqa: E402
from app.services.shift import tools as shift_tools  # noqa: E402
from app.services.shift.scheduler import claim_due_workflows, execute_scheduled_workflow  # noqa: E402
from app.utils.user_paths import UserPathError, resolve_user_data_file  # noqa: E402


def _notifications(db, wf):
    """Persisted in-app notifications for a workflow (table-backed)."""
    from app.services.shift import watches as _watches

    return _watches.list_notifications(db, wf)


FIXTURE_DIR = REPO_ROOT / "tests" / "fixtures" / "shift"
GOAL = "Every morning, use my sales and inventory data to tell me which products could run out in the next seven days."


def _user() -> User:
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        existing = db.query(User).filter(User.username == "shift_qa").first()
        if existing:
            db.expunge(existing)
            return existing
        user = User(
            username="shift_qa",
            email="shift_qa@example.com",
            hashed_password=get_password_hash("testpass"),
            full_name="Shift QA",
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


class ShiftQaFixTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        os.chdir(REPO_ROOT)
        cls.user = _user()
        cls.cookies = {"session_token": create_access_token(data={"sub": cls.user.username})}
        cls.client = TestClient(app)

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

    def _ask(self, wid: str, body: dict) -> dict:
        resp = self.client.post(f"/api/shift/workflows/{wid}/ask", json=body, cookies=self.cookies)
        self.assertEqual(resp.status_code, 200, resp.text)
        return resp.json()

    # -- schedule time ---------------------------------------------------------------------
    def test_explicit_daily_time_is_saved_and_survives_reload(self):
        body = self._activate(
            "qa_time", schedule_type="cron_daily", hour=10, minute=45, timezone="Asia/Kolkata", run_now=False
        )
        sched = body["activation"]
        self.assertEqual((sched["hour"], sched["minute"]), (10, 45))
        self.assertEqual(sched["timezone"], "Asia/Kolkata")
        resume = self.client.get(f"/api/shift/workflows/{body['workflow_id']}/resume", cookies=self.cookies).json()
        saved = resume["schedule"]
        self.assertEqual((saved["hour"], saved["minute"]), (10, 45))
        self.assertEqual(saved["local_time"], "10:45")
        next_run = datetime.fromisoformat(saved["next_run_at"].replace("Z", "+00:00"))
        ist = next_run.astimezone(timezone(timedelta(hours=5, minutes=30)))
        self.assertEqual((ist.hour, ist.minute), (10, 45))

    def test_midnight_is_not_treated_as_default_hour(self):
        body = self._activate("qa_midnight", schedule_type="cron_daily", hour=0, minute=0, run_now=False)
        self.assertEqual(body["activation"]["hour"], 0)
        resume = self.client.get(f"/api/shift/workflows/{body['workflow_id']}/resume", cookies=self.cookies).json()
        self.assertEqual(resume["schedule"]["hour"], 0)
        self.assertEqual(resume["schedule"]["local_time"], "00:00")

    def test_interpreter_reports_where_the_time_came_from(self):
        def interpret(text):
            return self.client.post(
                "/api/shift/agent/interpret",
                json={"instruction": text, "sales_path": "uploads/a.csv", "inventory_path": "uploads/b.csv"},
                cookies=self.cookies,
            ).json()["schedule"]

        default = interpret("Every morning, check my sales and inventory and tell me which products could run out in the next seven days.")
        self.assertEqual((default["hour"], default["minute"], default["time_source"]), (9, 0, "default"))
        explicit = interpret("Every day at 8:30 AM check my sales and inventory and tell me which products could run out in the next seven days.")
        self.assertEqual((explicit["hour"], explicit["minute"], explicit["time_source"]), (8, 30, "instruction"))
        midnight = interpret("Every day at midnight check my sales and inventory and tell me which products could run out in the next seven days.")
        self.assertEqual((midnight["hour"], midnight["minute"]), (0, 0))

    # -- pause -----------------------------------------------------------------------------
    def test_paused_schedule_hides_next_check_until_resumed(self):
        body = self._activate("qa_pause", schedule_type="cron_daily", hour=10, minute=45, run_now=False)
        wid = body["workflow_id"]
        paused = self.client.post(f"/api/shift/workflows/{wid}/schedule", json={"paused": True}, cookies=self.cookies).json()
        self.assertTrue(paused["schedule"]["paused"])
        self.assertFalse(paused["schedule"].get("next_run_at"))
        resume = self.client.get(f"/api/shift/workflows/{wid}/resume", cookies=self.cookies).json()
        self.assertFalse(resume["schedule"].get("next_run_at"))
        live = self.client.get(f"/api/shift/workflows/{wid}/live", cookies=self.cookies).json()
        self.assertTrue(live["schedule"]["paused"])
        self.assertFalse(live["schedule"].get("next_run_at"))
        resumed = self.client.post(f"/api/shift/workflows/{wid}/schedule", json={"paused": False}, cookies=self.cookies).json()
        self.assertFalse(resumed["schedule"]["paused"])
        self.assertTrue(resumed["schedule"]["next_run_at"])

    def test_pause_without_schedule_is_rejected_and_enable_works(self):
        sales, inv = _copy(self.user.id, "A", "qa_oneoff")
        wf = self.client.post(
            "/api/shift/workflows",
            json={"goal": GOAL, "sales_path": sales, "inventory_path": inv, "use_samples": False},
            cookies=self.cookies,
        ).json()
        wid = wf["workflow_id"]
        bad = self.client.post(f"/api/shift/workflows/{wid}/schedule", json={"paused": True}, cookies=self.cookies)
        self.assertEqual(bad.status_code, 400)
        ok = self.client.post(
            f"/api/shift/workflows/{wid}/schedule",
            json={"enabled": True, "schedule_type": "cron_daily", "hour": 7, "minute": 15},
            cookies=self.cookies,
        )
        self.assertEqual(ok.status_code, 200, ok.text)
        sched = ok.json()["schedule"]
        self.assertEqual((sched["hour"], sched["minute"]), (7, 15))
        self.assertFalse(sched["paused"])

    # -- live tab + stale delivery error ----------------------------------------------------
    def test_live_endpoint_follows_two_consecutive_deliveries(self):
        body = self._activate("qa_live")
        wid = body["workflow_id"]
        first = self.client.get(f"/api/shift/workflows/{wid}/live", cookies=self.cookies).json()
        self.assertEqual(first["verified_as_of_date"], "2026-03-07")

        self._deliver_and_run(wid, "D")
        second = self.client.get(f"/api/shift/workflows/{wid}/live", cookies=self.cookies).json()
        self.assertEqual(second["verified_as_of_date"], "2026-03-08")
        self.assertNotEqual(second["last_verified_run_id"], first["last_verified_run_id"])
        self.assertEqual(second["delivery"]["status"], "consumed")
        self.assertFalse(second.get("blocked_attempt"))

        self._deliver_and_run(wid, "E")
        third = self.client.get(f"/api/shift/workflows/{wid}/live", cookies=self.cookies).json()
        self.assertEqual(third["verified_as_of_date"], "2026-03-09")
        self.assertNotEqual(third["last_verified_run_id"], second["last_verified_run_id"])

    def test_old_schedule_error_does_not_block_a_new_batch(self):
        body = self._activate("qa_stale")
        wid = body["workflow_id"]
        db = SessionLocal()
        try:
            wf = shift_tools.get_workflow_for_user(db, wid, self.user.id)
            rules = dict(wf.rules or {})
            schedule = dict(rules["schedule"])
            schedule["last_error"] = "No new batch was waiting."
            rules["schedule"] = schedule
            rules["last_blocked_attempt"] = {"reason": "No new batch was waiting."}
            wf.rules = rules
            db.commit()
        finally:
            db.close()
        self.client.post(f"/api/shift/workflows/{wid}/deliver-sample?fixture=D", cookies=self.cookies)
        live = self.client.get(f"/api/shift/workflows/{wid}/live", cookies=self.cookies).json()
        self.assertEqual(live["delivery"]["status"], "queued")
        self.assertFalse(live["delivery"].get("blocked_reason"))
        self.assertFalse(live.get("blocked_attempt"))

    # -- watches ---------------------------------------------------------------------------
    def test_approving_the_same_watch_twice_creates_one_watch_and_one_notification(self):
        body = self._activate("qa_watch")
        wid = body["workflow_id"]
        self._deliver_and_run(wid, "D")
        proposed = self._ask(wid, {"question": "Tell me when P2 gets back to seven days of cover."})
        approve = {
            "question": "Tell me when P2 gets back to seven days of cover.",
            "approve_watch": True,
            "proposal_id": proposed["proposal"]["proposal_id"],
            "watch_product_id": "P2",
            "watch_threshold_days": 7,
        }
        first = self._ask(wid, approve)
        second = self._ask(wid, approve)
        self.assertEqual(first["status"], "ok")
        self.assertEqual(second["status"], "ok")
        db = SessionLocal()
        try:
            wf = shift_tools.get_workflow_for_user(db, wid, self.user.id)
            active = [w for w in (wf.rules or {}).get("watches") or [] if w.get("status", "active") == "active"]
            self.assertEqual(len(active), 1, active)
        finally:
            db.close()
        self._deliver_and_run(wid, "E")
        db = SessionLocal()
        try:
            wf = shift_tools.get_workflow_for_user(db, wid, self.user.id)
            notes = [n for n in _notifications(db, wf) if n.get("product_id") == "P2"]
            self.assertEqual(len(notes), 1, notes)
        finally:
            db.close()

    # -- historical briefs -----------------------------------------------------------------
    def test_run_links_open_that_run_and_reject_foreign_runs(self):
        a = self._activate("qa_runs_a")
        first_run = a["brief"]["run_id"]
        wid = a["workflow_id"]
        self._deliver_and_run(wid, "D")
        other = self._activate("qa_runs_b")

        old = self.client.get(f"/api/shift/workflows/{wid}/brief?run_id={first_run}", cookies=self.cookies)
        self.assertEqual(old.status_code, 200, old.text)
        self.assertEqual(old.json()["as_of_date"], "2026-03-07")
        latest = self.client.get(f"/api/shift/workflows/{wid}/brief", cookies=self.cookies).json()
        self.assertEqual(latest["as_of_date"], "2026-03-08")
        self.assertEqual(latest["previous_run_id"], first_run)
        self.assertFalse(latest["is_first_brief"])
        ev = self.client.get(f"/api/shift/workflows/{wid}/evidence?run_id={first_run}", cookies=self.cookies)
        self.assertEqual(ev.status_code, 200, ev.text)

        for path in ("brief", "evidence"):
            missing = self.client.get(f"/api/shift/workflows/{wid}/{path}?run_id=not-a-run", cookies=self.cookies)
            self.assertEqual(missing.status_code, 404)
            foreign = self.client.get(
                f"/api/shift/workflows/{wid}/{path}?run_id={other['brief']['run_id']}", cookies=self.cookies
            )
            self.assertEqual(foreign.status_code, 404)
        ask = self.client.post(
            f"/api/shift/workflows/{wid}/ask",
            json={"question": "Which products are at risk?", "run_id": other["brief"]["run_id"]},
            cookies=self.cookies,
        )
        self.assertEqual(ask.status_code, 404)

    # -- first run -------------------------------------------------------------------------
    def test_first_brief_is_a_baseline_and_status_questions_are_answerable(self):
        body = self._activate("qa_first")
        wid = body["workflow_id"]
        brief = self.client.get(f"/api/shift/workflows/{wid}/brief", cookies=self.cookies).json()
        self.assertTrue(brief["is_first_brief"])
        self.assertIsNone(brief["previous_run_id"])
        why = self._ask(wid, {"question": "Why did P2 become newly at risk?"})
        self.assertEqual(why["status"], "baseline", why)
        status = self._ask(wid, {"question": "Which products are at risk?"})
        self.assertEqual(status["status"], "ok", status)
        self.assertEqual(status["tool_calls"][0]["tool"], "get_brief_summary")
        self.assertIn("P1", status["answer"])

    def test_proposing_an_existing_watch_does_not_ask_for_approval_again(self):
        body = self._activate("qa_watch_prop")
        wid = body["workflow_id"]
        self._deliver_and_run(wid, "D")
        proposed = self._ask(wid, {"question": "Tell me when P2 gets back to seven days of cover."})
        approve = {
            "question": "Tell me when P2 gets back to seven days of cover.",
            "approve_watch": True,
            "proposal_id": proposed["proposal"]["proposal_id"],
            "watch_product_id": "P2",
            "watch_threshold_days": 7,
        }
        self._ask(wid, approve)
        again = self._ask(wid, {"question": "Tell me when P2 gets back to seven days of cover."})
        self.assertFalse(again.get("proposal"), again)
        self.assertIn("Already watching", again["answer"])
        self.assertNotIn("needs_approval", [c["status"] for c in again["tool_calls"]])

    # -- lineage ---------------------------------------------------------------------------
    def test_run_lineage_is_scoped_to_one_run_even_when_file_names_repeat(self):
        a = self._activate("qa_lin")  # qa_lin_sales.csv / qa_lin_inventory.csv
        b = self._activate("qa_lin")  # same file names, different workflow
        run_a = self.client.get(f"/api/shift/workflows/{a['workflow_id']}/evidence", cookies=self.cookies).json()
        run_b = self.client.get(f"/api/shift/workflows/{b['workflow_id']}/evidence", cookies=self.cookies).json()
        self.assertTrue(run_a["lineage_run_id"] and run_b["lineage_run_id"])
        self.assertNotEqual(run_a["lineage_run_id"], run_b["lineage_run_id"])

        la = self.client.get(f"/api/lineage/run/{run_a['lineage_run_id']}", cookies=self.cookies)
        self.assertEqual(la.status_code, 200, la.text)
        data = la.json()
        self.assertEqual(data["run"]["id"], run_a["lineage_run_id"])
        self.assertEqual(data["inputs"], ["qa_lin_sales.csv", "qa_lin_inventory.csv"])
        self.assertEqual(data["outputs"], ["brief.csv"])
        self.assertIn("shift_stockout", data["job"]["name"])
        lb = self.client.get(f"/api/lineage/run/{run_b['lineage_run_id']}", cookies=self.cookies).json()
        self.assertEqual(lb["run"]["id"], run_b["lineage_run_id"])
        self.assertEqual(len(lb["inputs"]), 2)

    def test_run_lineage_hides_unknown_and_other_users_runs(self):
        missing = self.client.get("/api/lineage/run/not-a-run", cookies=self.cookies)
        self.assertEqual(missing.status_code, 404)
        body = self._activate("qa_lin_owner")
        ev = self.client.get(f"/api/shift/workflows/{body['workflow_id']}/evidence", cookies=self.cookies).json()
        Base.metadata.create_all(bind=engine)
        db = SessionLocal()
        try:
            other = db.query(User).filter(User.username == "shift_qa_other").first()
            if not other:
                other = User(
                    username="shift_qa_other",
                    email="shift_qa_other@example.com",
                    hashed_password=get_password_hash("testpass"),
                    full_name="Other",
                    is_active=True,
                    is_admin=False,
                )
                db.add(other)
                db.commit()
                db.refresh(other)
            other_cookies = {"session_token": create_access_token(data={"sub": other.username})}
        finally:
            db.close()
        denied = self.client.get(f"/api/lineage/run/{ev['lineage_run_id']}", cookies=other_cookies)
        self.assertEqual(denied.status_code, 404)

    # -- path ownership --------------------------------------------------------------------
    def test_user_data_paths_do_not_match_a_longer_user_id(self):
        owned = REPO_ROOT / "uploads" / "user_1" / "qa_owned.csv"
        neighbour = REPO_ROOT / "uploads" / "user_10" / "qa_other.csv"
        for path in (owned, neighbour):
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("a\n1\n")
        try:
            self.assertTrue(resolve_user_data_file(1, "uploads/user_1/qa_owned.csv").endswith("qa_owned.csv"))
            with self.assertRaises(UserPathError) as ctx:
                resolve_user_data_file(1, "uploads/user_10/qa_other.csv")
            self.assertEqual(ctx.exception.status_code, 403)
        finally:
            owned.unlink(missing_ok=True)
            neighbour.unlink(missing_ok=True)


if __name__ == "__main__":
    unittest.main()
