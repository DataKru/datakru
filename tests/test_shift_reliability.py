"""Production-stabilization regressions: scheduled runs, publication state, watches, notifications.

The first defect (successful job shown as failed) only reproduces on a database with snapshot reads
(MySQL InnoDB REPEATABLE READ, which is what production uses). SQLite's default does not. These tests
emulate it with SQLite WAL + an explicit ``BEGIN`` per transaction (``repeatable_read()`` below), so the
scheduler is exercised with the same visibility rules as production.
"""

from __future__ import annotations

import contextlib
import os
import shutil
import sys
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT))

_TEST_DB = REPO_ROOT / "tests" / "_shift_reliability.sqlite"
os.environ["DATABASE_URL"] = f"sqlite:///{_TEST_DB}"
os.environ["SHIFT_SCHEDULER_DISABLED"] = "1"
os.environ["SHIFT_LLM_NO_LOCAL_ENV"] = "1"
os.environ["SHIFT_LLM_BUDGET_SHARED"] = "0"
os.environ["SHIFT_LLM_DISABLED"] = "1"
os.environ.setdefault("FAIR_USE_MAX_JOBS_PER_DAY", "5000")
if _TEST_DB.exists():
    _TEST_DB.unlink()

from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import event  # noqa: E402

from app.database import Base, SessionLocal, engine  # noqa: E402
from app.main import app  # noqa: E402
from app.models.user import User  # noqa: E402
from app.services.auth import create_access_token, get_password_hash  # noqa: E402
from app.services.shift import tools as shift_tools  # noqa: E402
from app.services.shift.scheduler import claim_due_workflows, execute_scheduled_workflow  # noqa: E402

FIXTURE_DIR = REPO_ROOT / "tests" / "fixtures" / "shift"
GOAL = "Every morning at 8:30, tell me which products could run out in the next 7 days."


@contextlib.contextmanager
def repeatable_read():
    """Make every transaction a snapshot read, like MySQL REPEATABLE READ (the production default)."""

    def on_connect(dbapi_connection, _record):
        dbapi_connection.isolation_level = None  # we issue BEGIN ourselves
        dbapi_connection.execute("PRAGMA journal_mode=WAL")

    def on_begin(conn):
        conn.info["wrote"] = False
        conn.exec_driver_sql("BEGIN")  # deferred: the snapshot is taken by the first read

    def on_execute(conn, cursor, statement, parameters, context, executemany):
        # MySQL lets a snapshot transaction write; SQLite refuses (SQLITE_BUSY_SNAPSHOT). Emulate MySQL by
        # taking the write lock at the first write, which only refreshes the snapshot at that moment.
        if conn.info.get("wrote") is False and statement.lstrip().upper().startswith(("INSERT", "UPDATE", "DELETE", "SAVEPOINT")):
            cursor.connection.execute("COMMIT")
            cursor.connection.execute("BEGIN IMMEDIATE")
            conn.info["wrote"] = True

    engine.dispose()
    event.listen(engine, "connect", on_connect)
    event.listen(engine, "begin", on_begin)
    event.listen(engine, "before_cursor_execute", on_execute)
    try:
        yield
    finally:
        event.remove(engine, "connect", on_connect)
        event.remove(engine, "begin", on_begin)
        event.remove(engine, "before_cursor_execute", on_execute)
        engine.dispose()


def _user(name: str = "shift_rel") -> User:
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        existing = db.query(User).filter(User.username == name).first()
        if existing:
            db.expunge(existing)
            return existing
        user = User(
            username=name,
            email=f"{name}@example.com",
            hashed_password=get_password_hash("testpass"),
            full_name=name,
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


def _copy(user_id: int, fixture: str, prefix: str):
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


class ReliabilityBase(unittest.TestCase):
    user_name = "shift_rel"

    @classmethod
    def setUpClass(cls):
        os.chdir(REPO_ROOT)
        cls.user = _user(cls.user_name)
        cls.cookies = _cookies(cls.user)
        cls.client = TestClient(app)
        cls._n = 0

    def activate(self, fixture: str = "A", schedule_type: str = "interval") -> str:
        type(self)._n += 1
        sales, inv = _copy(self.user.id, fixture, f"rel_{type(self).__name__}_{self._n}")
        resp = self.client.post(
            "/api/shift/agent/activate",
            json={
                "instruction": GOAL,
                "sales_path": sales,
                "inventory_path": inv,
                "schedule_type": schedule_type,
                "interval_seconds": 20,
                "run_now": True,
                "run_async": False,
            },
            cookies=self.cookies,
        )
        self.assertEqual(resp.status_code, 200, resp.text)
        return resp.json()["workflow_id"]

    def deliver(self, wid: str, fixture: str) -> dict:
        resp = self.client.post(f"/api/shift/workflows/{wid}/deliver-sample?fixture={fixture}", cookies=self.cookies)
        self.assertEqual(resp.status_code, 200, resp.text)
        return resp.json()

    def run_due_slot(self, wid: str) -> dict:
        """Make the schedule due, claim it exactly like the poller, and execute it."""
        db = SessionLocal()
        try:
            wf = shift_tools.get_workflow_for_user(db, wid, self.user.id)
            rules = dict(wf.rules or {})
            schedule = dict(rules["schedule"])
            schedule.update(
                next_run_at=(datetime.now(timezone.utc) - timedelta(seconds=1)).isoformat(),
                claim_status=None,
                claimed_slot_id=None,
                last_slot_id=None,
            )
            rules["schedule"] = schedule
            wf.rules = rules
            db.commit()
            claimed = [w for w, _ in claim_due_workflows(db) if w.workflow_id == wid]
            self.assertTrue(claimed, "schedule was not claimed")
            wf = shift_tools.get_workflow_for_user(db, wid, self.user.id)
            return execute_scheduled_workflow(db, wf, (wf.rules or {})["schedule"])
        finally:
            db.close()

    def state(self, wid: str) -> dict:
        resume = self.client.get(f"/api/shift/workflows/{wid}/resume", cookies=self.cookies)
        self.assertEqual(resume.status_code, 200, resume.text)
        return resume.json()


class ScheduledPublicationUnderSnapshotReads(ReliabilityBase):
    """P0: a scheduled run whose job succeeded must be published, not reported failed."""

    def test_scheduled_success_is_published_under_repeatable_read(self):
        with repeatable_read():
            wid = self.activate("A")
            self.deliver(wid, "D")
            result = self.run_due_slot(wid)
        self.assertEqual(result["status"], "succeeded", result)
        self.assertEqual(result.get("triggered_by"), "shift_scheduler")

        db = SessionLocal()
        try:
            wf = shift_tools.get_workflow_for_user(db, wid, self.user.id)
            rules = dict(wf.rules or {})
            delivery = rules.get("delivery") or {}
            self.assertEqual(delivery.get("status"), "consumed", delivery)
            self.assertFalse(rules.get("last_blocked_attempt"))
            self.assertEqual((rules.get("schedule") or {}).get("claim_status"), "published")
            self.assertFalse((rules.get("schedule") or {}).get("blocked_batch_ids"))
            self.assertEqual(wf.status, "confirmed")
            runs = self.client.get(f"/api/shift/workflows/{wid}/runs", cookies=self.cookies).json()
            self.assertEqual([r["status"] for r in runs], ["succeeded", "succeeded"])
            latest = shift_tools.get_brief(db, self.user.id, wf)
            ev = latest.get("evidence") or {}
            self.assertEqual(ev.get("triggered_by"), "shift_scheduler")
            self.assertTrue(ev.get("schedule_slot_id"), "published run must record its schedule slot")
        finally:
            db.close()

    def test_resume_reports_consistent_success_after_reload(self):
        with repeatable_read():
            wid = self.activate("A")
            self.deliver(wid, "D")
            self.run_due_slot(wid)
        body = self.state(wid)
        timeline = body.get("timeline") or []
        self.assertTrue(timeline)
        self.assertTrue(all(s.get("status") == "completed" for s in timeline), timeline)
        self.assertNotEqual((body.get("delivery") or {}).get("status"), "blocked")


class WatchPausePersistence(ReliabilityBase):
    """P1: pausing one watch must be written to the database, survive a reload, and leave the schedule alone."""

    def _watch(self, wid: str, product: str = "P2", threshold: float = 7) -> dict:
        asked = self.client.post(
            f"/api/shift/workflows/{wid}/ask",
            json={"question": f"Notify me when {product} gets back to {threshold:g} days of cover."},
            cookies=self.cookies,
        )
        self.assertEqual(asked.status_code, 200, asked.text)
        proposal = asked.json()["proposal"]
        approved = self.client.post(
            f"/api/shift/workflows/{wid}/ask",
            json={"question": "approve", "approve_watch": True, "proposal_id": proposal["proposal_id"]},
            cookies=self.cookies,
        )
        self.assertEqual(approved.status_code, 200, approved.text)
        return approved.json()["watch"]

    def test_pause_and_resume_persist_in_the_database(self):
        wid = self.activate("A")
        watch = self._watch(wid)
        schedule_before = self.state(wid)["schedule"]

        paused = self.client.post(
            f"/api/shift/workflows/{wid}/watches/{watch['watch_id']}", json={"paused": True}, cookies=self.cookies
        )
        self.assertEqual(paused.status_code, 200, paused.text)

        db = SessionLocal()  # a brand new session = another browser / a reload
        try:
            wf = shift_tools.get_workflow_for_user(db, wid, self.user.id)
            saved = next(w for w in (wf.rules or {})["watches"] if w["watch_id"] == watch["watch_id"])
            self.assertTrue(saved["paused"], "pause was not written to the database")
            self.assertEqual(saved["status"], "paused")
        finally:
            db.close()
        again = next(w for w in self.state(wid)["watches"] if w["watch_id"] == watch["watch_id"])
        self.assertTrue(again["paused"])
        self.assertEqual(self.state(wid)["schedule"]["paused"], schedule_before["paused"], "watch pause changed the schedule")

        resumed = self.client.post(
            f"/api/shift/workflows/{wid}/watches/{watch['watch_id']}", json={"paused": False}, cookies=self.cookies
        )
        self.assertEqual(resumed.status_code, 200, resumed.text)
        back = next(w for w in self.state(wid)["watches"] if w["watch_id"] == watch["watch_id"])
        self.assertFalse(back["paused"])
        self.assertEqual(back["status"], "active")


class ScheduledRunOutcomes(ReliabilityBase):
    """Retry, duplicate execution, restart, genuine failure and the normal waiting state."""

    def _db_state(self, wid):
        db = SessionLocal()
        try:
            wf = shift_tools.get_workflow_for_user(db, wid, self.user.id)
            return dict(wf.rules or {}), wf.status, wf.last_verified_run_id
        finally:
            db.close()

    def test_duplicate_slot_execution_publishes_once(self):
        with repeatable_read():
            wid = self.activate("A")
            self.deliver(wid, "D")
            first = self.run_due_slot(wid)
            self.assertEqual(first["status"], "succeeded", first)
            db = SessionLocal()
            try:
                wf = shift_tools.get_workflow_for_user(db, wid, self.user.id)
                schedule = dict((wf.rules or {})["schedule"])
                # Another worker replays the slot that was already published.
                schedule.update(claimed_slot_id=first["slot_id"], claim_status="running")
                again = execute_scheduled_workflow(db, wf, schedule)
            finally:
                db.close()
        self.assertIn(again["status"], ("skipped_duplicate", "waiting"), again)
        runs = self.client.get(f"/api/shift/workflows/{wid}/runs", cookies=self.cookies).json()
        self.assertEqual(len(runs), 2, "a replayed slot must not create another brief")

    def test_no_new_delivery_is_waiting_not_failure(self):
        with repeatable_read():
            wid = self.activate("A")
            result = self.run_due_slot(wid)  # nothing delivered since activation
        self.assertEqual(result["status"], "waiting", result)
        rules, status, verified = self._db_state(wid)
        self.assertNotEqual(status, "stale")
        self.assertFalse(rules.get("last_blocked_attempt"))
        self.assertTrue(verified)
        self.assertEqual((rules["schedule"].get("last_check") or {}).get("result"), "no_new_delivery")
        self.assertIsNone(rules["schedule"].get("last_error"))
        delivery = self.state(wid)["delivery"]
        self.assertNotEqual(delivery["status"], "blocked", delivery)

    def test_run_left_active_by_a_restart_is_settled_not_blocked(self):
        """The process died after the job finished but before the run was recorded: the next check publishes it."""
        with repeatable_read():
            wid = self.activate("A")
            self.deliver(wid, "D")
            first = self.run_due_slot(wid)
            self.assertEqual(first["status"], "succeeded")
            self.deliver(wid, "E")
            db = SessionLocal()
            try:
                # Simulate the crash window on the March 8 run: job succeeded, run row not yet synced.
                run = shift_tools.get_run_for_user(db, first["run_id"], self.user.id)
                run.status, run.brief_json, run.verified_at = "running", None, None
                db.commit()
                wf = shift_tools.get_workflow_for_user(db, wid, self.user.id)
                wf.last_verified_run_id = None
                db.commit()
            finally:
                db.close()
            result = self.run_due_slot(wid)
        self.assertEqual(result["status"], "succeeded", result)
        rules, status, verified = self._db_state(wid)
        self.assertEqual(status, "confirmed")
        self.assertFalse((rules["schedule"].get("blocked_batch_ids") or []))

    def test_genuine_failure_is_reported_and_keeps_the_verified_brief(self):
        with repeatable_read():
            wid = self.activate("A")
            verified_before = self._db_state(wid)[2]
            bad_sales = REPO_ROOT / "uploads" / f"user_{self.user.id}" / "rel_bad_sales.csv"
            bad_inv = REPO_ROOT / "uploads" / f"user_{self.user.id}" / "rel_bad_inventory.csv"
            bad_sales.write_text("product_id,when\nP1,2026-03-08\n")
            bad_inv.write_text("product_id,stock_quantity,inventory_as_of\nP1,5,2026-03-08\n")
            db = SessionLocal()
            try:
                wf = shift_tools.get_workflow_for_user(db, wid, self.user.id)
                shift_tools.deliver_inbox_pair(db, self.user.id, wf, sales_abs=str(bad_sales), inventory_abs=str(bad_inv))
            finally:
                db.close()
            result = self.run_due_slot(wid)
        self.assertEqual(result["status"], "blocked", result)
        rules, status, verified = self._db_state(wid)
        self.assertEqual(verified, verified_before, "a failed delivery must never replace the verified brief")
        self.assertEqual(rules["last_blocked_attempt"]["kind"], "malformed_batch")
        self.assertEqual((rules.get("delivery") or {}).get("status"), "blocked")
        brief = self.client.get(f"/api/shift/workflows/{wid}/brief", cookies=self.cookies).json()
        self.assertEqual(brief["run_id"], verified_before)
        self.assertEqual(brief["status"], "succeeded")


def _make_workflow_with_runs(user_id: int, product: str = "P2", threshold: float = 7.0):
    """Directly persist a workflow with one watch; returns (workflow_id, publish) where publish(value|reason)
    stores the next verified brief exactly like job completion does and returns its run."""
    import uuid

    from app.models.shift import ShiftRun, ShiftWorkflow

    wid = str(uuid.uuid4())
    watch_id = str(uuid.uuid4())
    db = SessionLocal()
    try:
        db.add(
            ShiftWorkflow(
                workflow_id=wid,
                user_id=user_id,
                goal="watch semantics",
                status="confirmed",
                rules={
                    "watches": [
                        {
                            "watch_id": watch_id,
                            "product_id": product,
                            "condition": "days_remaining_gte",
                            "threshold_days": threshold,
                            "status": "active",
                            "paused": False,
                        }
                    ]
                },
            )
        )
        db.commit()
    finally:
        db.close()
    counter = {"n": 0, "prev": None}

    def publish(value, *, sales_status="ok"):
        counter["n"] += 1
        run_id = str(uuid.uuid4())
        incomplete = value is None
        row = {
            "product_id": product,
            "days_remaining": value,
            "incomplete": incomplete,
            "sales_status": sales_status if incomplete else "ok",
            "at_risk": value is not None and value < 7,
        }
        db = SessionLocal()
        try:
            wf = db.query(ShiftWorkflow).filter(ShiftWorkflow.workflow_id == wid).first()
            run = ShiftRun(
                run_id=run_id,
                workflow_id=wid,
                user_id=user_id,
                status="succeeded",
                brief_json={"as_of_date": f"2026-03-{6 + counter['n']:02d}", "rows": [row]},
                evidence={"previous_verified_run_id": counter["prev"]},
            )
            db.add(run)
            wf.last_verified_run_id = run_id
            db.commit()
            db.refresh(run)
            db.refresh(wf)
            from app.services.shift import publication

            outcome = publication.finalize_verified(db, wf, run)
            counter["prev"] = run_id
            return run_id, outcome
        finally:
            db.close()

    return wid, watch_id, publish


class WatchSemantics(ReliabilityBase):
    user_name = "shift_rel_watch"

    def _notes(self, wid):
        from app.services.shift import watches

        db = SessionLocal()
        try:
            wf = shift_tools.get_workflow_for_user(db, wid, self.user.id)
            return watches.list_notifications(db, wf)
        finally:
            db.close()

    def _watch(self, wid):
        db = SessionLocal()
        try:
            wf = shift_tools.get_workflow_for_user(db, wid, self.user.id)
            return dict((wf.rules or {})["watches"][0])
        finally:
            db.close()

    def test_recovery_notifies_once_with_evidence(self):
        wid, _wid, publish = _make_workflow_with_runs(self.user.id)
        publish(20.0)
        publish(5.0)
        run_id, outcome = publish(8.75)
        self.assertEqual(outcome["status"], "ok")
        notes = self._notes(wid)
        self.assertEqual(len(notes), 1, notes)
        note = notes[0]
        self.assertEqual(note["run_id"], run_id)
        self.assertEqual((note["previous"], note["current"], note["threshold_days"]), (5.0, 8.75, 7.0))
        self.assertIn("P2 has recovered", note["message"])
        self.assertIn("5 days to 8.75 days", note["message"])
        self.assertIn(run_id, note["brief_url"])
        self.assertEqual(note["evidence"]["previous_run_id"] is not None, True)
        self.assertEqual(self._watch(wid)["status"], "triggered")

    def test_same_run_evaluated_again_is_idempotent(self):
        from app.services.shift import publication

        wid, _w, publish = _make_workflow_with_runs(self.user.id)
        publish(5.0)
        run_id, _ = publish(9.0)
        db = SessionLocal()
        try:
            from app.models.shift import ShiftRun

            wf = shift_tools.get_workflow_for_user(db, wid, self.user.id)
            run = db.query(ShiftRun).filter(ShiftRun.run_id == run_id).first()
            for _ in range(3):
                publication.finalize_verified(db, wf, run)
        finally:
            db.close()
        self.assertEqual(len(self._notes(wid)), 1)

    def test_notification_key_blocks_a_second_worker(self):
        """Even if another process bypasses the in-memory lock, the unique event key stops a duplicate."""
        from app.models.shift import ShiftRun
        from app.services.shift import watches

        wid, _w, publish = _make_workflow_with_runs(self.user.id)
        publish(5.0)
        run_id, _ = publish(9.0)
        db = SessionLocal()
        try:
            wf = shift_tools.get_workflow_for_user(db, wid, self.user.id)
            run = db.query(ShiftRun).filter(ShiftRun.run_id == run_id).first()
            watch = dict((wf.rules or {})["watches"][0])
            dup = watches._post_notification(db, wf, watch, run, previous=5.0, current=9.0, threshold=7.0, prev_run=None)
            db.commit()
        finally:
            db.close()
        self.assertIsNone(dup)
        self.assertEqual(len(self._notes(wid)), 1)

    def test_staying_above_or_below_does_not_notify(self):
        wid, _w, publish = _make_workflow_with_runs(self.user.id)
        for value in (3.0, 4.0, 6.9):
            publish(value)
        for value in (12.0, 15.0):  # first crossing fires once, staying above never repeats
            publish(value)
        self.assertEqual(len(self._notes(wid)), 1)

    def test_exactly_at_threshold_counts_as_recovered(self):
        wid, _w, publish = _make_workflow_with_runs(self.user.id)
        publish(5.0)
        publish(7.0)
        self.assertEqual(len(self._notes(wid)), 1)

    def test_recurring_watch_rearms_after_falling_below_again(self):
        wid, _w, publish = _make_workflow_with_runs(self.user.id)
        publish(5.0)
        publish(8.0)  # recovery #1
        self.assertEqual(self._watch(wid)["status"], "triggered")
        publish(4.0)  # falls below again: re-armed
        w = self._watch(wid)
        self.assertEqual(w["status"], "active")
        self.assertEqual(w.get("rearm_count"), 1)
        publish(9.5)  # recovery #2
        notes = self._notes(wid)
        self.assertEqual(len(notes), 2)
        self.assertEqual(len({n["run_id"] for n in notes}), 2)

    def test_missing_and_zero_sales_never_notify_and_keep_the_known_state(self):
        wid, _w, publish = _make_workflow_with_runs(self.user.id)
        publish(5.0)
        publish(None, sales_status="missing")
        w = self._watch(wid)
        self.assertEqual((w["status"], w["data_status"]), ("waiting", "missing_sales"))
        self.assertEqual(w["state"], "below", "missing data must not erase the last known state")
        publish(None, sales_status="zero")
        self.assertEqual(self._watch(wid)["data_status"], "zero_sales")
        self.assertEqual(self._notes(wid), [])
        publish(8.0)  # data is back and the product recovered since the last known reading
        self.assertEqual(len(self._notes(wid)), 1)

    def test_paused_watch_is_not_evaluated_and_resume_does_not_replay(self):
        from app.services.shift import watches

        wid, watch_id, publish = _make_workflow_with_runs(self.user.id)
        publish(5.0)
        db = SessionLocal()
        try:
            wf = shift_tools.get_workflow_for_user(db, wid, self.user.id)
            watches.set_paused(db, wf, watch_id, True)
        finally:
            db.close()
        publish(9.0)  # recovers while paused
        self.assertEqual(self._notes(wid), [], "a paused watch must not notify")
        db = SessionLocal()
        try:
            wf = shift_tools.get_workflow_for_user(db, wid, self.user.id)
            watches.set_paused(db, wf, watch_id, False)
        finally:
            db.close()
        publish(10.0)  # already recovered before it was resumed: nothing to announce
        self.assertEqual(self._notes(wid), [])
        publish(3.0)
        publish(8.0)  # a real new recovery after resuming
        self.assertEqual(len(self._notes(wid)), 1)

    def test_older_late_run_never_announces(self):
        from app.models.shift import ShiftRun
        from app.services.shift import publication

        wid, _w, publish = _make_workflow_with_runs(self.user.id)
        older_id, _ = publish(5.0)
        publish(5.5)
        db = SessionLocal()
        try:
            wf = shift_tools.get_workflow_for_user(db, wid, self.user.id)
            run = db.query(ShiftRun).filter(ShiftRun.run_id == older_id).first()
            run.brief_json = {"as_of_date": "2026-03-01", "rows": [{"product_id": "P2", "days_remaining": 30.0, "incomplete": False, "sales_status": "ok"}]}
            db.commit()
            out = publication.finalize_verified(db, wf, run)
        finally:
            db.close()
        self.assertEqual(out.get("reason"), "not_latest_verified")
        self.assertEqual(self._notes(wid), [])

    def test_downstream_failure_is_reported_separately_and_keeps_the_brief(self):
        from unittest import mock

        from app.models.shift import ShiftRun
        from app.services.shift import publication, watches

        wid, _w, publish = _make_workflow_with_runs(self.user.id)
        publish(5.0)
        with mock.patch.object(watches, "evaluate_after_brief", side_effect=RuntimeError("boom")):
            run_id, outcome = publish(9.0)
        self.assertEqual(outcome["status"], "failed")
        self.assertIn("boom", outcome["error"])
        db = SessionLocal()
        try:
            run = db.query(ShiftRun).filter(ShiftRun.run_id == run_id).first()
            self.assertEqual(run.status, "succeeded", "a watch failure must not invalidate the verified brief")
            self.assertEqual(run.evidence["downstream"]["watches"]["status"], "failed")
            wf = shift_tools.get_workflow_for_user(db, wid, self.user.id)
            self.assertEqual(wf.last_verified_run_id, run_id)
            # The retry that follows (same run) succeeds and announces exactly once.
            publication.finalize_verified(db, wf, run)
            publication.finalize_verified(db, wf, run)
        finally:
            db.close()
        self.assertEqual(len(self._notes(wid)), 1)


class RecoveryWatchScenario(ReliabilityBase):
    """The production QA scenario end to end: March 7 (20d) -> March 8 (5d) -> approve watch -> March 9 (8.75d)."""

    def _ask(self, wid, body):
        resp = self.client.post(f"/api/shift/workflows/{wid}/ask", json=body, cookies=self.cookies)
        self.assertEqual(resp.status_code, 200, resp.text)
        return resp.json()

    def test_recovery_watch_fires_after_the_scheduled_march_9_brief(self):
        with repeatable_read():
            wid = self.activate("A")
            march7 = self.client.get(f"/api/shift/workflows/{wid}/brief", cookies=self.cookies).json()
            p2 = next(r for r in march7["rows"] if r["product_id"] == "P2")
            self.assertEqual(p2["days_remaining"], 20.0)

            self.deliver(wid, "D")
            r8 = self.run_due_slot(wid)
            self.assertEqual(r8["status"], "succeeded", r8)
            march8 = self.client.get(f"/api/shift/workflows/{wid}/brief", cookies=self.cookies).json()
            self.assertEqual(next(r for r in march8["rows"] if r["product_id"] == "P2")["days_remaining"], 5.0)

            proposal = self._ask(wid, {"question": "Tell me when P2 gets back above 7 days."})
            self.assertEqual(proposal["status"], "needs_approval", proposal)
            self.assertEqual(self.state(wid)["watches"], [], "nothing may be saved before approval")
            approve = {"question": "approve", "approve_watch": True, "proposal_id": proposal["proposal"]["proposal_id"]}
            first = self._ask(wid, approve)
            second = self._ask(wid, approve)
            self.assertEqual(len(self.state(wid)["watches"]), 1, "approving twice must create one watch")
            watch = first["watch"]
            self.assertEqual(watch["state"], "below")
            self.assertEqual(watch["last_value"], 5.0)
            self.assertTrue(watch["last_evaluated_at"])

            self.deliver(wid, "E")
            r9 = self.run_due_slot(wid)
            self.assertEqual(r9["status"], "succeeded", r9)
            self.assertEqual(r9["downstream"]["status"], "ok")

        notes = self.client.get(f"/api/shift/workflows/{wid}/notifications", cookies=self.cookies).json()
        self.assertEqual(notes["unread"], 1)
        self.assertEqual(len(notes["notifications"]), 1, notes)
        note = notes["notifications"][0]
        self.assertEqual(note["run_id"], r9["run_id"])
        self.assertEqual((note["previous"], note["current"]), (5.0, 8.75))
        self.assertIn(r9["run_id"], note["brief_url"])
        # reload / another browser session: the live poll and resume both carry it, and replays add nothing
        live = self.client.get(f"/api/shift/workflows/{wid}/live", cookies=self.cookies).json()
        self.assertEqual(len(live["notifications"]), 1)
        self.assertEqual(live["unread_notifications"], 1)
        resume = self.state(wid)
        self.assertEqual(len(resume["notifications"]), 1)
        self.assertEqual(resume["watches"][0]["status"], "triggered")
        read = self.client.post(f"/api/shift/workflows/{wid}/notifications/read", json={}, cookies=self.cookies).json()
        self.assertEqual(read["unread"], 0)
        self.assertEqual(len(read["notifications"]), 1)

    def test_other_accounts_cannot_see_or_change_notifications(self):
        wid = self.activate("A")
        other = _user("shift_rel_other")
        cookies = _cookies(other)
        self.assertEqual(self.client.get(f"/api/shift/workflows/{wid}/notifications", cookies=cookies).status_code, 404)
        self.assertEqual(
            self.client.post(f"/api/shift/workflows/{wid}/notifications/read", json={}, cookies=cookies).status_code, 404
        )


class Reconciliation(ReliabilityBase):
    """The repair utility: dry-run changes nothing, apply repairs exactly the production symptom, genuine failures stay."""

    def _damage(self, wid, run_id, batch_id="b_damaged"):
        """Recreate what the old code left behind for a run whose job had succeeded."""
        db = SessionLocal()
        try:
            wf = shift_tools.get_workflow_for_user(db, wid, self.user.id)
            rules = dict(wf.rules or {})
            sched = dict(rules["schedule"])
            sched.update(claim_status="blocked_malformed", last_error="Run failed", blocked_batch_ids=[batch_id])
            rules["schedule"] = sched
            rules["delivery"] = {**(rules.get("delivery") or {}), "batch_id": batch_id, "status": "blocked", "blocked_reason": "Run failed", "message": "Run failed"}
            rules["last_blocked_attempt"] = {"kind": "malformed_batch", "reason": "Run failed", "run_id": run_id, "batch_id": batch_id, "slot_id": "slot-x"}
            rules["last_schedule_timeline"] = [{"id": "quality", "status": "blocked"}]
            wf.rules = rules
            wf.status = "stale"
            db.commit()
        finally:
            db.close()

    def test_dry_run_changes_nothing_and_apply_repairs_the_false_failure(self):
        import json

        from app.services.shift import reconcile

        with repeatable_read():
            wid = self.activate("A")
            self.deliver(wid, "D")
            res = self.run_due_slot(wid)
        self._damage(wid, res["run_id"])

        db = SessionLocal()
        try:
            wf = shift_tools.get_workflow_for_user(db, wid, self.user.id)
            before = json.dumps(wf.rules, sort_keys=True, default=str)
            plan = reconcile.plan_workflow(db, wf)
            kinds = [a["action"] for a in plan["actions"]]
            self.assertIn("clear_false_failure", kinds)
            db.rollback()
            self.assertEqual(json.dumps(wf.rules, sort_keys=True, default=str), before, "planning must not modify anything")
            self.assertFalse(plan["consistent"])

            done = reconcile.apply_plan(db, wf, plan)
            self.assertTrue(any(d["action"] == "clear_false_failure" and d["result"] == "repaired" for d in done))
            db.refresh(wf)
            rules = wf.rules
            self.assertFalse(rules.get("last_blocked_attempt"))
            self.assertEqual(rules["delivery"]["status"], "consumed")
            self.assertEqual(rules["schedule"]["blocked_batch_ids"], [])
            self.assertEqual(wf.status, "confirmed")
            self.assertTrue(all(s["status"] == "completed" for s in rules["last_schedule_timeline"]))
            self.assertTrue(reconcile.plan_workflow(db, wf)["consistent"], "a second pass must find nothing to do")
            # applying the stale plan again is a no-op
            self.assertEqual([d for d in reconcile.apply_plan(db, wf, plan) if d["action"] == "clear_false_failure"], [])
        finally:
            db.close()

    def test_a_genuinely_failed_run_is_never_repaired(self):
        from app.models.shift import ShiftRun
        from app.services.shift import reconcile

        wid = self.activate("A")
        db = SessionLocal()
        try:
            wf = shift_tools.get_workflow_for_user(db, wid, self.user.id)
            run = db.query(ShiftRun).filter(ShiftRun.workflow_id == wid).first()
            failed = ShiftRun(run_id="failed-run-1", workflow_id=wid, user_id=self.user.id, status="failed", error_message="bad file")
            db.add(failed)
            rules = dict(wf.rules or {})
            rules["last_blocked_attempt"] = {"kind": "malformed_batch", "reason": "bad file", "run_id": "failed-run-1", "batch_id": "b1"}
            wf.rules = rules
            db.commit()
            plan = reconcile.plan_workflow(db, wf)
            self.assertNotIn("clear_false_failure", [a["action"] for a in plan["actions"]])
        finally:
            db.close()


class SchemaUpgrade(unittest.TestCase):
    def test_additive_upgrade_adds_missing_columns_and_is_repeatable(self):
        from sqlalchemy import create_engine, inspect, text

        from app.services.shift.schema import ensure_shift_schema

        old = create_engine("sqlite://")
        with old.begin() as conn:
            conn.execute(text("CREATE TABLE shift_workflows (id INTEGER PRIMARY KEY, workflow_id VARCHAR(36))"))
            conn.execute(text("INSERT INTO shift_workflows (workflow_id) VALUES ('keep-me')"))
            conn.execute(text("CREATE TABLE shift_llm_usage (id INTEGER PRIMARY KEY, event_id VARCHAR(64))"))
        added = ensure_shift_schema(old)
        self.assertEqual(sorted(added), ["shift_llm_usage.blocked_attempts", "shift_llm_usage.occurrences", "shift_workflows.archived_at", "shift_workflows.name"])
        self.assertEqual(ensure_shift_schema(old), [])
        cols = {c["name"] for c in inspect(old).get_columns("shift_workflows")}
        self.assertTrue({"name", "archived_at"} <= cols)
        with old.connect() as conn:
            self.assertEqual(conn.execute(text("SELECT workflow_id FROM shift_workflows")).scalar(), "keep-me")


if __name__ == "__main__":
    unittest.main()
