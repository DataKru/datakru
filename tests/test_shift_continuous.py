"""Continuous Shift pilot — agent activation, schedule claim, recovery."""

from __future__ import annotations

import os
import shutil
import sys
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT))

_TEST_DB = REPO_ROOT / "tests" / "_shift_continuous.sqlite"
os.environ["DATABASE_URL"] = f"sqlite:///{_TEST_DB}"
os.environ["SHIFT_SCHEDULER_DISABLED"] = "1"
os.environ["SHIFT_LLM_NO_LOCAL_ENV"] = "1"  # tests never read the developer's .openaienv
os.environ["SHIFT_LLM_BUDGET_SHARED"] = "0"  # unit tests use the per-process spend counter only
os.environ["SHIFT_LLM_DISABLED"] = "1"  # deterministic rules path in CI/tests
if _TEST_DB.exists():
    _TEST_DB.unlink()

from fastapi.testclient import TestClient  # noqa: E402

from app.database import Base, SessionLocal, engine  # noqa: E402
from app.main import app  # noqa: E402
from app.models.user import User  # noqa: E402
from app.services.auth import create_access_token, get_password_hash  # noqa: E402
from app.services.shift.scheduler import claim_due_workflows, execute_scheduled_workflow, poll_once  # noqa: E402
from app.services.shift import tools as shift_tools  # noqa: E402


def _notifications(db, wf):
    """Persisted in-app notifications for a workflow (table-backed)."""
    from app.services.shift import watches as _watches

    return _watches.list_notifications(db, wf)


FIXTURE_DIR = REPO_ROOT / "tests" / "fixtures" / "shift"
GOAL = (
    "Every morning at 9, use my sales and inventory data to tell me which products "
    "could run out in the next seven days. Show me why and tell me if the data is late."
)


def _user() -> User:
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        existing = db.query(User).filter(User.username == "shift_cont").first()
        if existing:
            db.expunge(existing)
            return existing
        user = User(
            username="shift_cont",
            email="shift_cont@example.com",
            hashed_password=get_password_hash("testpass"),
            full_name="Shift Cont",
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


def _cookies(user: User) -> dict:
    return {"session_token": create_access_token(data={"sub": user.username})}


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


class ShiftContinuousTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        os.chdir(REPO_ROOT)
        cls.user = _user()
        cls.cookies = _cookies(cls.user)
        cls.client = TestClient(app)

    def test_interpret_morning_instruction(self):
        resp = self.client.post(
            "/api/shift/agent/interpret",
            json={
                "instruction": GOAL,
                "sales_path": "uploads/user_1/x.csv",
                "inventory_path": "uploads/user_1/y.csv",
            },
            cookies=self.cookies,
        )
        self.assertEqual(resp.status_code, 200, resp.text)
        body = resp.json()
        self.assertTrue(body["supported"])
        self.assertEqual(body["schedule"]["hour"], 9)
        self.assertEqual(body["schedule"]["minute"], 0)
        self.assertEqual(body["schedule"]["timezone"], "Asia/Kolkata")
        self.assertEqual(body["schedule"]["risk_days"], 7)
        self.assertIn(body.get("interpreter"), ("rules", "model"))
        self.assertIn("interpreter_meta", body)

    def test_daily_schedule_next_run_is_9am_ist(self):
        from zoneinfo import ZoneInfo

        sales, inv = _copy(self.user.id, "A", "cont_daily")
        resp = self.client.post(
            "/api/shift/agent/activate",
            json={
                "instruction": GOAL,
                "sales_path": sales,
                "inventory_path": inv,
                "timezone": "Asia/Kolkata",
                "schedule_type": "cron_daily",
                "hour": 9,
                "minute": 0,
                "run_now": True,
                "run_async": False,
            },
            cookies=self.cookies,
        )
        self.assertEqual(resp.status_code, 200, resp.text)
        body = resp.json()
        self.assertEqual(body["status"], "active")
        act = body["activation"]
        self.assertEqual(act["schedule_type"], "cron_daily")
        self.assertEqual(act["hour"], 9)
        self.assertEqual(act["minute"], 0)
        self.assertEqual(act["timezone"], "Asia/Kolkata")
        self.assertTrue(body["brief"]["timeline"])
        self.assertTrue(all(s.get("status") == "completed" for s in body["brief"]["timeline"]))
        nxt = datetime.fromisoformat(act["next_run_at"].replace("Z", "+00:00"))
        local = nxt.astimezone(ZoneInfo("Asia/Kolkata"))
        self.assertEqual(local.hour, 9)
        self.assertEqual(local.minute, 0)
        # Pause / resume persists controls
        wid = body["workflow_id"]
        paused = self.client.post(
            f"/api/shift/workflows/{wid}/schedule",
            json={"paused": True},
            cookies=self.cookies,
        ).json()
        self.assertTrue(paused["schedule"]["paused"])
        resumed = self.client.post(
            f"/api/shift/workflows/{wid}/schedule",
            json={"paused": False},
            cookies=self.cookies,
        ).json()
        self.assertFalse(resumed["schedule"]["paused"])
        self.assertTrue(resumed["schedule"]["enabled"])
        self.assertTrue(resumed["schedule"]["next_run_at"])
        reopen = self.client.get(f"/api/shift/workflows/{wid}/resume", cookies=self.cookies).json()
        self.assertTrue(reopen["schedule"])
        self.assertEqual(reopen["schedule"]["schedule_type"], "cron_daily")
        self.assertTrue(reopen["timeline"])

    def test_deliver_sample_queues_without_run_now(self):
        sales, inv = _copy(self.user.id, "A", "cont_deliver")
        act = self.client.post(
            "/api/shift/agent/activate",
            json={
                "instruction": GOAL,
                "sales_path": sales,
                "inventory_path": inv,
                "schedule_type": "interval",
                "interval_seconds": 20,
                "run_now": True,
                "run_async": False,
            },
            cookies=self.cookies,
        ).json()
        wid = act["workflow_id"]
        first_run = act["brief"]["run_id"]
        delivery = self.client.post(
            f"/api/shift/workflows/{wid}/deliver-sample?fixture=D",
            cookies=self.cookies,
        )
        self.assertEqual(delivery.status_code, 200, delivery.text)
        body = delivery.json()
        self.assertEqual(body["status"], "queued")
        self.assertEqual(body["sales_file"], "sales.csv")
        self.assertEqual(body["inventory_file"], "inventory.csv")
        # Deliver must not create a new run immediately
        runs = self.client.get(f"/api/shift/workflows/{wid}/runs", cookies=self.cookies).json()
        self.assertEqual(len(runs), 1)
        self.assertEqual(runs[0]["run_id"], first_run)
        # Scheduler then publishes exactly one new brief from inbox
        db = SessionLocal()
        try:
            wf = shift_tools.get_workflow_for_user(db, wid, self.user.id)
            rules = dict(wf.rules or {})
            schedule = dict(rules["schedule"])
            schedule["next_run_at"] = (datetime.now(timezone.utc) - timedelta(seconds=1)).isoformat()
            schedule["claim_status"] = None
            schedule["claimed_slot_id"] = None
            schedule["last_slot_id"] = None
            rules["schedule"] = schedule
            wf.rules = rules
            db.commit()
            claimed = claim_due_workflows(db)
            self.assertTrue(any(w.workflow_id == wid for w, _ in claimed))
            wf = shift_tools.get_workflow_for_user(db, wid, self.user.id)
            result = execute_scheduled_workflow(db, wf, (wf.rules or {})["schedule"])
            self.assertEqual(result["status"], "succeeded", result)
            self.assertEqual(result.get("triggered_by"), "shift_scheduler")
            brief2 = shift_tools.get_brief(db, self.user.id, wf)
            self.assertEqual(brief2["as_of_date"], "2026-12-14")
            self.assertEqual(brief2["diff"]["newly_at_risk"], ["P2"])
            self.assertEqual(brief2["diff"]["cleared_risk"], ["P1"])
        finally:
            db.close()
        runs2 = self.client.get(f"/api/shift/workflows/{wid}/runs", cookies=self.cookies).json()
        self.assertEqual(len(runs2), 2)

    def test_activate_runs_tools_and_schedules(self):
        sales, inv = _copy(self.user.id, "A", "cont_act")
        resp = self.client.post(
            "/api/shift/agent/activate",
            json={
                "instruction": GOAL,
                "sales_path": sales,
                "inventory_path": inv,
                "timezone": "Asia/Kolkata",
                "schedule_type": "interval",
                "interval_seconds": 15,
                "run_now": True,
                "run_async": False,
            },
            cookies=self.cookies,
        )
        self.assertEqual(resp.status_code, 200, resp.text)
        body = resp.json()
        self.assertEqual(body["status"], "active")
        tools = [t["tool"] for t in body["tool_calls"]]
        self.assertIn("interpret_instruction", tools)
        self.assertIn("inspect_schema", tools)
        self.assertIn("propose_mappings", tools)
        self.assertIn("confirm_mappings", tools)
        self.assertIn("run_quality_checks", tools)
        self.assertIn("build_and_run_stockout", tools)
        self.assertTrue(body["activation"]["enabled"])
        self.assertIn("shift_inbox", body["activation"]["inbox_rel"])
        brief = body["brief"]
        at_risk = [r["product_id"] for r in brief["rows"] if r.get("at_risk")]
        self.assertEqual(at_risk, ["P1", "P3"])

    def test_scheduler_blocks_missing_inbox_and_recovers(self):
        sales, inv = _copy(self.user.id, "A", "cont_sched")
        act = self.client.post(
            "/api/shift/agent/activate",
            json={
                "instruction": GOAL,
                "sales_path": sales,
                "inventory_path": inv,
                "schedule_type": "interval",
                "interval_seconds": 10,
                "run_now": True,
                "run_async": False,
            },
            cookies=self.cookies,
        ).json()
        wid = act["workflow_id"]
        verified = act["brief"]["run_id"]

        db = SessionLocal()
        try:
            wf = shift_tools.get_workflow_for_user(db, wid, self.user.id)
            rules = dict(wf.rules or {})
            schedule = dict(rules["schedule"])
            schedule["next_run_at"] = (datetime.now(timezone.utc) - timedelta(seconds=1)).isoformat()
            schedule["last_slot_id"] = None
            schedule["claim_status"] = None
            rules["schedule"] = schedule
            wf.rules = rules
            db.commit()
            db.refresh(wf)

            claimed = claim_due_workflows(db)
            self.assertTrue(any(w.workflow_id == wid for w, _ in claimed))
            wf = shift_tools.get_workflow_for_user(db, wid, self.user.id)
            result = execute_scheduled_workflow(db, wf, (wf.rules or {})["schedule"])
            # No new delivery is the normal waiting state, not a failure (nothing was attempted).
            self.assertEqual(result["status"], "waiting")
            self.assertTrue(result["waiting_for_data"])
            self.assertIn("Inbox missing", result["blocked"])
            self.assertNotEqual(wf.status, "stale")
            self.assertFalse((wf.rules or {}).get("last_blocked_attempt"))
            brief = shift_tools.get_brief(db, self.user.id, wf)
            self.assertEqual(brief["run_id"], verified)
            self.assertTrue(brief["stale"] or brief["as_of_date"] == "2026-12-13")

            # Deliver day-2 fixtures into inbox and recover
            inbox = Path(shift_tools.ensure_workflow_inbox(self.user.id, wid)["inbox_abs"])
            shutil.copy2(FIXTURE_DIR / "fixture_d" / "sales.csv", inbox / "sales.csv")
            shutil.copy2(FIXTURE_DIR / "fixture_d" / "inventory.csv", inbox / "inventory.csv")
            wf = shift_tools.get_workflow_for_user(db, wid, self.user.id)
            schedule = dict((wf.rules or {}).get("schedule") or {})
            schedule["next_run_at"] = (datetime.now(timezone.utc) - timedelta(seconds=1)).isoformat()
            schedule["claim_status"] = None
            schedule["claimed_slot_id"] = None
            rules = dict(wf.rules or {})
            rules["schedule"] = schedule
            wf.rules = rules
            db.commit()
            claimed = claim_due_workflows(db)
            wf = shift_tools.get_workflow_for_user(db, wid, self.user.id)
            result2 = execute_scheduled_workflow(db, wf, (wf.rules or {})["schedule"])
            self.assertEqual(result2["status"], "succeeded", result2)
            brief2 = shift_tools.get_brief(db, self.user.id, wf)
            self.assertEqual(brief2["as_of_date"], "2026-12-14")
            self.assertEqual(brief2["diff"]["newly_at_risk"], ["P2"])
            self.assertEqual(brief2["diff"]["cleared_risk"], ["P1"])

            # Duplicate publish for same slot is skipped
            slot = result2["slot_id"]
            wf = shift_tools.get_workflow_for_user(db, wid, self.user.id)
            schedule = dict((wf.rules or {}).get("schedule") or {})
            schedule["next_run_at"] = slot
            schedule["claimed_slot_id"] = slot
            schedule["claim_status"] = "published"
            schedule["last_slot_id"] = slot
            rules = dict(wf.rules or {})
            rules["schedule"] = schedule
            wf.rules = rules
            db.commit()
            dup = execute_scheduled_workflow(db, wf, schedule)
            self.assertEqual(dup["status"], "skipped_duplicate")
        finally:
            db.close()

    def test_previous_run_brief_stays_visible_api(self):
        sales, inv = _copy(self.user.id, "A", "cont_prev")
        act = self.client.post(
            "/api/shift/agent/activate",
            json={
                "instruction": GOAL,
                "sales_path": sales,
                "inventory_path": inv,
                "schedule_type": "interval",
                "run_now": True,
                "run_async": False,
                "interval_seconds": 30,
            },
            cookies=self.cookies,
        ).json()
        wid = act["workflow_id"]
        run_id = act["brief"]["run_id"]
        self.assertTrue(act["brief"].get("timeline"))
        brief = self.client.get(
            f"/api/shift/workflows/{wid}/brief?run_id={run_id}",
            cookies=self.cookies,
        ).json()
        self.assertEqual(brief["run_id"], run_id)
        self.assertFalse(brief["stale"])
        self.assertTrue(brief["rows"])
        evidence = self.client.get(
            f"/api/shift/workflows/{wid}/evidence?run_id={run_id}",
            cookies=self.cookies,
        ).json()
        self.assertEqual(evidence["run_id"], run_id)
        self.assertTrue(evidence.get("sales_path"))
        self.assertTrue(evidence.get("inventory_path"))


    def test_ask_shift_extra_units_and_watch_notification(self):
        sales, inv = _copy(self.user.id, "A", "ask_a")
        act = self.client.post(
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
            cookies=self.cookies,
        ).json()
        wid = act["workflow_id"]
        # Day-2 via deliver-sample path
        self.client.post(f"/api/shift/workflows/{wid}/deliver-sample?fixture=D", cookies=self.cookies)
        db = SessionLocal()
        try:
            wf = shift_tools.get_workflow_for_user(db, wid, self.user.id)
            rules = dict(wf.rules or {})
            schedule = dict(rules["schedule"])
            schedule["next_run_at"] = (datetime.now(timezone.utc) - timedelta(seconds=1)).isoformat()
            schedule["claim_status"] = None
            schedule["claimed_slot_id"] = None
            schedule["claimed_batch_id"] = None
            schedule["last_slot_id"] = None
            rules["schedule"] = schedule
            wf.rules = rules
            db.commit()
            claim_due_workflows(db)
            wf = shift_tools.get_workflow_for_user(db, wid, self.user.id)
            result = execute_scheduled_workflow(db, wf, (wf.rules or {})["schedule"])
            self.assertEqual(result["status"], "succeeded", result)
            self.assertTrue(result.get("batch_id"))
        finally:
            db.close()

        why = self.client.post(
            f"/api/shift/workflows/{wid}/ask",
            json={"question": "Why did P2 become newly at risk?"},
            cookies=self.cookies,
        ).json()
        self.assertIn("P2", why["answer"])
        self.assertEqual(why["tool_calls"][0]["tool"], "compare_product_across_briefs")

        units = self.client.post(
            f"/api/shift/workflows/{wid}/ask",
            json={"question": "How many extra units would give P2 14 days of cover?"},
            cookies=self.cookies,
        ).json()
        self.assertEqual(units.get("extra_units"), 9)
        self.assertIn("5", units["answer"])

        proposed = self.client.post(
            f"/api/shift/workflows/{wid}/ask",
            json={"question": "Tell me when P2 gets back to seven days of cover."},
            cookies=self.cookies,
        ).json()
        self.assertEqual(proposed["status"], "needs_approval", proposed)
        watch = self.client.post(
            f"/api/shift/workflows/{wid}/ask",
            json={
                "question": "Tell me when P2 gets back to seven days of cover.",
                "approve_watch": True,
                "proposal_id": proposed["proposal"]["proposal_id"],
                "watch_product_id": "P2",
                "watch_threshold_days": 7,
            },
            cookies=self.cookies,
        ).json()
        self.assertEqual(watch["status"], "ok")
        self.assertTrue(watch.get("watch"))

        # Fixture E: P2 to 10 days cover
        self.client.post(f"/api/shift/workflows/{wid}/deliver-sample?fixture=E", cookies=self.cookies)
        db = SessionLocal()
        try:
            wf = shift_tools.get_workflow_for_user(db, wid, self.user.id)
            rules = dict(wf.rules or {})
            schedule = dict(rules["schedule"])
            schedule["next_run_at"] = (datetime.now(timezone.utc) - timedelta(seconds=1)).isoformat()
            schedule["claim_status"] = None
            schedule["claimed_slot_id"] = None
            schedule["claimed_batch_id"] = None
            rules["schedule"] = schedule
            wf.rules = rules
            db.commit()
            claim_due_workflows(db)
            wf = shift_tools.get_workflow_for_user(db, wid, self.user.id)
            result = execute_scheduled_workflow(db, wf, (wf.rules or {})["schedule"])
            self.assertEqual(result["status"], "succeeded", result)
            notes = _notifications(db, wf)
            self.assertTrue(notes, "expected one watch notification")
            self.assertEqual(notes[-1]["product_id"], "P2")
            # Replay same run evaluation should not duplicate
            from app.services.shift.ask import evaluate_watches_after_brief

            run = shift_tools.get_run_for_user(db, result["run_id"], self.user.id)
            evaluate_watches_after_brief(db, wf, run)
            db.refresh(wf)
            notes2 = _notifications(db, wf)
            self.assertEqual(len(notes2), len(notes))
        finally:
            db.close()

    def test_malformed_batch_blocks_once_and_recovers(self):
        sales, inv = _copy(self.user.id, "A", "bad_batch")
        act = self.client.post(
            "/api/shift/agent/activate",
            json={
                "instruction": GOAL,
                "sales_path": sales,
                "inventory_path": inv,
                "schedule_type": "interval",
                "interval_seconds": 10,
                "run_now": True,
                "run_async": False,
            },
            cookies=self.cookies,
        ).json()
        wid = act["workflow_id"]
        verified = act["brief"]["run_id"]
        # Write invalid CSVs via deliver API
        bad_sales = REPO_ROOT / "uploads" / f"user_{self.user.id}" / "bad_sales.csv"
        bad_inv = REPO_ROOT / "uploads" / f"user_{self.user.id}" / "bad_inv.csv"
        bad_sales.write_text("foo,bar\n1,2\n", encoding="utf-8")
        bad_inv.write_text("foo,bar\n1,2\n", encoding="utf-8")
        with bad_sales.open("rb") as fs, bad_inv.open("rb") as fi:
            resp = self.client.post(
                f"/api/shift/workflows/{wid}/deliver",
                files={"sales": ("sales.csv", fs, "text/csv"), "inventory": ("inventory.csv", fi, "text/csv")},
                cookies=self.cookies,
            )
        self.assertEqual(resp.status_code, 200, resp.text)
        batch_id = resp.json()["batch_id"]
        db = SessionLocal()
        try:
            wf = shift_tools.get_workflow_for_user(db, wid, self.user.id)
            rules = dict(wf.rules or {})
            schedule = dict(rules["schedule"])
            schedule["next_run_at"] = (datetime.now(timezone.utc) - timedelta(seconds=1)).isoformat()
            schedule["claim_status"] = None
            schedule["claimed_batch_id"] = None
            rules["schedule"] = schedule
            wf.rules = rules
            db.commit()
            claim_due_workflows(db)
            wf = shift_tools.get_workflow_for_user(db, wid, self.user.id)
            blocked = execute_scheduled_workflow(db, wf, (wf.rules or {})["schedule"])
            self.assertEqual(blocked["status"], "blocked")
            self.assertEqual(blocked.get("batch_id"), batch_id)
            brief = shift_tools.get_brief(db, self.user.id, wf)
            self.assertEqual(brief["run_id"], verified)
            # Same blocked batch must not be reclaimed
            schedule = dict((wf.rules or {})["schedule"])
            self.assertIn(batch_id, schedule.get("blocked_batch_ids") or [])
            schedule["next_run_at"] = (datetime.now(timezone.utc) - timedelta(seconds=1)).isoformat()
            schedule["claim_status"] = None
            schedule["claimed_batch_id"] = None
            rules = dict(wf.rules or {})
            rules["schedule"] = schedule
            wf.rules = rules
            db.commit()
            discovery = shift_tools.discover_inbox_inputs(self.user.id, wid, schedule)
            self.assertTrue(discovery.get("blocked") or discovery.get("batch_id") != batch_id)
        finally:
            db.close()
        # Corrected delivery recovers
        self.client.post(f"/api/shift/workflows/{wid}/deliver-sample?fixture=D", cookies=self.cookies)
        db = SessionLocal()
        try:
            wf = shift_tools.get_workflow_for_user(db, wid, self.user.id)
            rules = dict(wf.rules or {})
            schedule = dict(rules["schedule"])
            schedule["next_run_at"] = (datetime.now(timezone.utc) - timedelta(seconds=1)).isoformat()
            schedule["claim_status"] = None
            schedule["claimed_batch_id"] = None
            rules["schedule"] = schedule
            wf.rules = rules
            db.commit()
            claim_due_workflows(db)
            wf = shift_tools.get_workflow_for_user(db, wid, self.user.id)
            ok = execute_scheduled_workflow(db, wf, (wf.rules or {})["schedule"])
            self.assertEqual(ok["status"], "succeeded", ok)
            brief = shift_tools.get_brief(db, self.user.id, wf)
            self.assertEqual(brief["as_of_date"], "2026-12-14")
        finally:
            db.close()

    def test_ask_uses_selected_brief_run_id(self):
        sales, inv = _copy(self.user.id, "A", "ask_sel")
        act = self.client.post(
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
            cookies=self.cookies,
        ).json()
        wid = act["workflow_id"]

        def _force_due_and_run():
            db = SessionLocal()
            try:
                wf = shift_tools.get_workflow_for_user(db, wid, self.user.id)
                rules = dict(wf.rules or {})
                schedule = dict(rules["schedule"])
                schedule["next_run_at"] = (datetime.now(timezone.utc) - timedelta(seconds=1)).isoformat()
                schedule["claim_status"] = None
                schedule["claimed_slot_id"] = None
                schedule["claimed_batch_id"] = None
                rules["schedule"] = schedule
                wf.rules = rules
                db.commit()
                claim_due_workflows(db)
                wf = shift_tools.get_workflow_for_user(db, wid, self.user.id)
                return execute_scheduled_workflow(db, wf, (wf.rules or {})["schedule"])
            finally:
                db.close()

        self.client.post(f"/api/shift/workflows/{wid}/deliver-sample?fixture=D", cookies=self.cookies)
        day2 = _force_due_and_run()
        self.assertEqual(day2["status"], "succeeded", day2)
        run_mar8 = day2["run_id"]
        units8 = self.client.post(
            f"/api/shift/workflows/{wid}/ask",
            json={
                "question": "How many extra units would give P2 14 days of cover?",
                "run_id": run_mar8,
            },
            cookies=self.cookies,
        ).json()
        self.assertEqual(units8.get("extra_units"), 9, units8)
        self.assertEqual(units8.get("as_of_date"), "2026-12-14")
        self.assertIn("2026-12-14", units8["answer"])
        self.assertIn(run_mar8, units8.get("brief_url") or "")

        self.client.post(f"/api/shift/workflows/{wid}/deliver-sample?fixture=E", cookies=self.cookies)
        day3 = _force_due_and_run()
        self.assertEqual(day3["status"], "succeeded", day3)
        run_mar9 = day3["run_id"]
        units9 = self.client.post(
            f"/api/shift/workflows/{wid}/ask",
            json={
                "question": "How many extra units would give P2 14 days of cover?",
                "run_id": run_mar9,
            },
            cookies=self.cookies,
        ).json()
        self.assertEqual(units9.get("extra_units"), 6, units9)
        self.assertEqual(units9.get("as_of_date"), "2026-12-15")
        self.assertIn("2026-12-15", units9["answer"])

        # Selecting the older brief still answers against Dec 14.
        units8_again = self.client.post(
            f"/api/shift/workflows/{wid}/ask",
            json={
                "question": "How many extra units would give P2 14 days of cover?",
                "run_id": run_mar8,
            },
            cookies=self.cookies,
        ).json()
        self.assertEqual(units8_again.get("extra_units"), 9, units8_again)
        self.assertEqual(units8_again.get("as_of_date"), "2026-12-14")

    def test_watch_same_second_predecessor_fires_once(self):
        """P2 20 → 5 → 8.75 with identical created_at; watch after 5d fires once on 8.75."""
        import uuid

        from app.models.shift import ShiftRun, ShiftWorkflow
        from app.services.shift.ask import evaluate_watches_after_brief

        sales, inv = _copy(self.user.id, "A", "watch_same")
        stamped = datetime(2026, 12, 15, 12, 0, 0, tzinfo=timezone.utc)
        wid = str(uuid.uuid4())
        run_ids = [str(uuid.uuid4()) for _ in range(3)]
        covers = [20.0, 5.0, 8.75]
        stocks = [20.0, 5.0, 10.0]

        db = SessionLocal()
        try:
            wf = ShiftWorkflow(
                workflow_id=wid,
                user_id=self.user.id,
                goal=GOAL,
                status="confirmed",
                sales_path=sales,
                inventory_path=inv,
                lookback_days=7,
                risk_days=7,
                as_of_date="2026-12-15",
                rules={"watches": [], "notifications": []},
            )
            db.add(wf)
            db.flush()
            prev = None
            runs = []
            for idx, (rid, cover, stock) in enumerate(zip(run_ids, covers, stocks)):
                brief = {
                    "as_of_date": f"2026-03-0{7 + idx}",
                    "risk_days": 7,
                    "rows": [
                        {
                            "product_id": "P2",
                            "stock_on_hand": stock,
                            "sales_rate": 1.0 if idx < 2 else round(10 / 8.75, 4),
                            "days_remaining": cover,
                            "at_risk": cover < 7,
                            "incomplete": False,
                        }
                    ],
                }
                evidence = {"previous_verified_run_id": prev}
                run = ShiftRun(
                    run_id=rid,
                    workflow_id=wid,
                    user_id=self.user.id,
                    status="succeeded",
                    sales_path=sales,
                    inventory_path=inv,
                    brief_json=brief,
                    evidence=evidence,
                    verified_at=stamped,
                    created_at=stamped,
                    completed_at=stamped,
                )
                db.add(run)
                runs.append(run)
                prev = rid
            wf.last_verified_run_id = run_ids[1]
            db.commit()

            # Approve watch after the five-day brief.
            proposed = self.client.post(
                f"/api/shift/workflows/{wid}/ask",
                json={"question": "Tell me when P2 gets back to seven days of cover.", "run_id": run_ids[1]},
                cookies=self.cookies,
            ).json()
            watch = self.client.post(
                f"/api/shift/workflows/{wid}/ask",
                json={
                    "question": "Tell me when P2 gets back to seven days of cover.",
                    "approve_watch": True,
                    "proposal_id": proposed["proposal"]["proposal_id"],
                    "watch_product_id": "P2",
                    "watch_threshold_days": 7,
                    "run_id": run_ids[1],
                },
                cookies=self.cookies,
            ).json()
            self.assertEqual(watch["status"], "ok", watch)

            wf = shift_tools.get_workflow_for_user(db, wid, self.user.id)
            # Simulate publishing the 8.75 brief with the same created_at as peers.
            run3 = shift_tools.get_run_for_user(db, run_ids[2], self.user.id)
            wf.last_verified_run_id = run_ids[2]
            db.commit()
            notes = evaluate_watches_after_brief(db, wf, run3)
            self.assertEqual(len(notes), 1, notes)
            self.assertEqual(notes[0]["previous"], 5.0)
            self.assertEqual(notes[0]["current"], 8.75)
            self.assertEqual(notes[0]["run_id"], run_ids[2])

            # Replay must not duplicate.
            again = evaluate_watches_after_brief(db, wf, run3)
            self.assertEqual(again, [])
            db.refresh(wf)
            all_notes = _notifications(db, wf)
            self.assertEqual(len(all_notes), 1)
        finally:
            db.close()


if __name__ == "__main__":
    unittest.main()
