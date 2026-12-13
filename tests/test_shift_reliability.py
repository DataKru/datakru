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
        if conn.info.get("wrote") is False and statement.lstrip().upper().startswith(("INSERT", "UPDATE", "DELETE")):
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


if __name__ == "__main__":
    unittest.main()
