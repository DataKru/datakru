"""Lifecycle accounting of model use: preview -> cached interpretation -> activation -> asks -> scheduled runs.

Every provider request must be accounted for exactly once, attributed to the workflow that ends up using it
(or kept at user level if the preview is abandoned), and survive cache expiry and restarts. Providers here
are a local fake HTTP server; nothing is sent to a paid API.
"""

from __future__ import annotations

import os
import shutil
import sys
import threading
import time
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest import mock

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT))
sys.path.insert(0, str(REPO_ROOT / "tests"))

_TEST_DB = REPO_ROOT / "tests" / "_shift_usage_ledger.sqlite"
os.environ["DATABASE_URL"] = f"sqlite:///{_TEST_DB}"
os.environ["SHIFT_SCHEDULER_DISABLED"] = "1"
os.environ["SHIFT_LLM_NO_LOCAL_ENV"] = "1"
os.environ["SHIFT_LLM_BUDGET_SHARED"] = "0"
os.environ["SHIFT_LLM_DISABLED"] = "1"
if _TEST_DB.exists():
    _TEST_DB.unlink()

from fastapi.testclient import TestClient  # noqa: E402

from app.database import Base, SessionLocal, engine  # noqa: E402
from app.main import app  # noqa: E402
from app.models.shift import ShiftLLMUsage, ShiftWorkflow  # noqa: E402
from app.models.user import User  # noqa: E402
from app.services.auth import create_access_token, get_password_hash  # noqa: E402
from app.services.shift import interpretation, llm  # noqa: E402
from app.services.shift import tools as shift_tools  # noqa: E402
from app.services.shift import usage as shift_usage  # noqa: E402
from app.services.shift.scheduler import claim_due_workflows, execute_scheduled_workflow  # noqa: E402
from fake_llm import FakeProvider, Reply, json_reply  # noqa: E402

FIXTURE_DIR = REPO_ROOT / "tests" / "fixtures" / "shift"
PRICES = {
    "SHIFT_LLM_PRICE_INPUT_PER_M": "0.10",
    "SHIFT_LLM_PRICE_OUTPUT_PER_M": "0.50",
    "SHIFT_LLM_PRICE_CACHED_INPUT_PER_M": "0.01",
}
PREVIEW_TOKENS = (200, 30)
ONE_CALL_NANO = round((200 * 0.10 + 30 * 0.50) * 1000)  # 35_000 nano-USD = $0.000035
GOAL = "Every morning at 8:30, check my sales and inventory and tell me which products could run out in the next seven days."


def _interp(**fields) -> dict:
    base = {"intent": "stockout_monitoring", "reason": None, "hour": 8, "minute": 30, "timezone": None, "risk_days": 7, "lookback_days": None, "watch_for_late_data": None}
    base.update(fields)
    return base


def _route(tool, product=None, **extra) -> dict:
    return {"tool": tool, "product_id": product, "target_days": None, "threshold_days": None, "reason": None, **extra}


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


class LedgerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        os.chdir(REPO_ROOT)
        cls.user = _user("shift_ledger_a")
        cls.cookies = {"session_token": create_access_token(data={"sub": cls.user.username})}
        cls.client = TestClient(app)
        cls.seq = 0
        cls._preview_paths = _copy(cls.user.id, "A", "ledger_preview")

    def setUp(self):
        interpretation.clear_cache()
        llm.reset_state()

    # ---- helpers ------------------------------------------------------------------------------------
    def provider(self, responder=None, **env):
        provider = FakeProvider(responder or (lambda req: json_reply(_interp(), usage=PREVIEW_TOKENS))).start()
        self.addCleanup(provider.stop)
        patcher = mock.patch.dict(os.environ, {**provider.env(**PRICES, **env), "SHIFT_LLM_DISABLED": "0"})
        patcher.start()
        self.addCleanup(patcher.stop)
        return provider

    def text(self, hour: int = 8) -> str:
        type(self).seq += 1
        return f"Every morning at {hour}:{30 + self.seq % 20}, check my sales and inventory and flag products that could run out in 7 days. ({self.seq})"

    def paths(self):
        type(self).seq += 1
        return _copy(self.user.id, "A", f"ledger_{self.seq}")

    def preview(self, instruction: str) -> dict:
        sales, inv = self._preview_paths
        r = self.client.post("/api/shift/agent/interpret", json={"instruction": instruction, "sales_path": sales, "inventory_path": inv}, cookies=self.cookies)
        self.assertEqual(r.status_code, 200, r.text)
        return r.json()

    def activate(self, instruction: str, expect: int = 200) -> dict:
        sales, inv = self.paths()
        r = self.client.post(
            "/api/shift/agent/activate",
            json={"instruction": instruction, "sales_path": sales, "inventory_path": inv, "schedule_type": "cron_daily", "hour": 8, "minute": 30, "run_now": False, "run_async": False},
            cookies=self.cookies,
        )
        self.assertEqual(r.status_code, expect, r.text)
        return r.json()

    def usage(self, wid: str) -> dict:
        r = self.client.get(f"/api/shift/workflows/{wid}/llm-usage", cookies=self.cookies)
        self.assertEqual(r.status_code, 200, r.text)
        return r.json()

    def user_usage(self) -> dict:
        r = self.client.get("/api/shift/llm-usage", cookies=self.cookies)
        self.assertEqual(r.status_code, 200, r.text)
        return r.json()

    def rows(self, **filters):
        db = SessionLocal()
        try:
            q = db.query(ShiftLLMUsage).filter(ShiftLLMUsage.user_id == self.user.id)
            for key, value in filters.items():
                q = q.filter(getattr(ShiftLLMUsage, key) == value)
            for row in q.order_by(ShiftLLMUsage.id).all():
                db.expunge(row)
                yield row
        finally:
            db.close()

    def user_totals_since(self, before: dict) -> dict:
        now = self.user_usage()["total"]
        return {k: (now[k] - before[k]) if isinstance(now[k], (int, float)) else now[k] for k in now}

    # ---- A. preview followed by activation -------------------------------------------------------------
    def test_A_preview_then_activation_accounts_one_paid_request_once(self):
        provider = self.provider()
        before = self.user_usage()["total"]
        text = self.text()
        preview = self.preview(text)
        self.assertEqual(preview["interpreter"], "model")
        self.assertFalse(preview["interpreter_meta"].get("cache_hit"))
        act = self.activate(text)
        wid = act["workflow_id"]
        self.assertEqual(len(provider.requests), 1)  # one paid provider request in total
        u = self.usage(wid)
        t = u["total"]
        self.assertEqual((t["provider_requests"], t["prompt_tokens"], t["completion_tokens"], t["live_responses"]), (1, 200, 30, 1))
        self.assertEqual(t["cost_nanousd"], ONE_CALL_NANO)  # exact integer, no float drift
        self.assertEqual(t["cost_usd"], ONE_CALL_NANO / 1e9)
        self.assertEqual((t["model_used"], t["cache_hits"]), (1, 1))  # the paid preview + the cached activation
        self.assertEqual(u["by_task"]["preview"]["live_responses"], 1)
        self.assertEqual(u["by_task"]["interpret"]["cache_hits"], 1)
        self.assertEqual(u["by_task"]["interpret"]["cost_nanousd"], 0)  # the cached response costs nothing
        self.assertEqual(act["interpreter"]["cache_hit"], True)
        self.assertTrue(u["cost_is_complete"])
        # nothing left unattached at user level; the user's delta equals the workflow total
        delta = self.user_totals_since(before)
        self.assertEqual((delta["provider_requests"], delta["cost_nanousd"]), (1, ONE_CALL_NANO))
        # re-reading never changes anything (no hidden consumption of a pending flag)
        self.assertEqual(self.usage(wid)["total"], t)
        self.assertEqual(self.usage(wid)["total"], t)

    # ---- B. repeated identical previews followed by activation -----------------------------------------
    def test_B_repeated_previews_do_not_duplicate_provider_charges(self):
        provider = self.provider()
        text = self.text()
        first = self.preview(text)
        second = self.preview(text)
        third = self.preview(text)
        self.assertFalse(first["interpreter_meta"].get("cache_hit"))
        self.assertTrue(second["interpreter_meta"]["cache_hit"] and third["interpreter_meta"]["cache_hit"])
        # a cached preview reports no tokens or cost of its own
        self.assertEqual(second["interpreter_meta"]["attempts"], 0)
        self.assertEqual(second["interpreter_meta"]["cost_usd"], 0.0)
        wid = self.activate(text)["workflow_id"]
        self.assertEqual(len(provider.requests), 1)
        t = self.usage(wid)["total"]
        self.assertEqual((t["provider_requests"], t["cost_nanousd"], t["cache_hits"]), (1, ONE_CALL_NANO, 3))
        # the cached rows each point at the one paid call
        paid = [r for r in self.rows(task="preview", source="provider") if r.workflow_id == wid]
        self.assertEqual(len(paid), 1)
        cached = [r for r in self.rows(source="cached") if r.origin_event_id == paid[0].event_id]
        self.assertEqual(len(cached), 3)
        self.assertTrue(all(r.cost_nanousd == 0 and (r.attempts or 0) == 0 for r in cached))

    # ---- C. activation without a prior preview ---------------------------------------------------------
    def test_C_activation_without_a_preview_records_its_own_call(self):
        provider = self.provider(lambda req: json_reply(_interp(), usage=(310, 44)))
        wid = self.activate(self.text())["workflow_id"]
        self.assertEqual(len(provider.requests), 1)
        u = self.usage(wid)
        t = u["total"]
        self.assertEqual((t["provider_requests"], t["prompt_tokens"], t["completion_tokens"], t["cache_hits"]), (1, 310, 44, 0))
        self.assertEqual(t["cost_nanousd"], round((310 * 0.10 + 44 * 0.50) * 1000))
        self.assertEqual(u["by_task"]["interpret"]["live_responses"], 1)
        self.assertNotIn("preview", u["by_task"])

    # ---- D. abandoned preview ----------------------------------------------------------------------------
    def test_D_abandoned_preview_keeps_its_real_cost_at_user_level(self):
        provider = self.provider()
        before = self.user_usage()
        self.preview(self.text())
        self.assertEqual(len(provider.requests), 1)
        after = self.user_usage()
        self.assertEqual(after["total"]["provider_requests"] - before["total"]["provider_requests"], 1)
        self.assertEqual(after["total"]["cost_nanousd"] - before["total"]["cost_nanousd"], ONE_CALL_NANO)
        self.assertEqual(
            after["not_attached_to_a_workflow"]["cost_nanousd"] - before["not_attached_to_a_workflow"]["cost_nanousd"],
            ONE_CALL_NANO,
        )
        self.assertEqual(
            after["attributed_to_workflows"]["cost_nanousd"], before["attributed_to_workflows"]["cost_nanousd"]
        )

    # ---- E. multiple Ask Shift questions -------------------------------------------------------------------
    def make_workflow(self) -> str:
        """A workflow built with the model disabled so only the asks below hit the provider."""
        with mock.patch.dict(os.environ, {"SHIFT_LLM_DISABLED": "1"}):
            sales, inv = self.paths()
            r = self.client.post(
                "/api/shift/agent/activate",
                json={"instruction": GOAL, "sales_path": sales, "inventory_path": inv, "schedule_type": "interval", "interval_seconds": 12, "run_now": True, "run_async": False},
                cookies=self.cookies,
            )
        self.assertEqual(r.status_code, 200, r.text)
        return r.json()["workflow_id"]

    def ask(self, wid: str, question: str, **extra) -> dict:
        r = self.client.post(f"/api/shift/workflows/{wid}/ask", json={"question": question, **extra}, cookies=self.cookies)
        self.assertEqual(r.status_code, 200, r.text)
        return r.json()

    def test_E_multiple_asks_total_equals_the_individual_records(self):
        wid = self.make_workflow()
        replies = iter([(150, 20), (210, 25), (333, 41)])
        provider = self.provider(lambda req: json_reply(_route("get_brief_summary"), usage=next(replies)))
        outs = [self.ask(wid, q) for q in ("Which products could run out?", "What is at risk?", "Summarise the brief")]
        self.assertEqual(len(provider.requests), 3)
        events = [r for r in self.rows(workflow_id=wid, task="ask")]
        self.assertEqual(len(events), 3)
        t = self.usage(wid)["total"]
        self.assertEqual(t["provider_requests"], 3)
        self.assertEqual(t["prompt_tokens"], sum(r.prompt_tokens for r in events))
        self.assertEqual(t["completion_tokens"], sum(r.completion_tokens for r in events))
        self.assertEqual(t["cost_nanousd"], sum(r.cost_nanousd for r in events))
        self.assertEqual(t["latency_ms"], sum(r.latency_ms for r in events))
        self.assertEqual((t["prompt_tokens"], t["completion_tokens"]), (693, 86))
        # each response's own cumulative view grows by exactly the call it just made
        self.assertEqual([o["llm_usage"]["total"]["provider_requests"] for o in outs], [1, 2, 3])
        for event in events:
            self.assertTrue(event.response_id and event.model)

    # ---- F. cache expiry, then another request ----------------------------------------------------------------
    def test_F_cache_expiry_makes_a_new_paid_call_and_keeps_the_old_record(self):
        provider = self.provider()
        text = self.text()
        with mock.patch.dict(os.environ, {"SHIFT_LLM_CACHE_SECONDS": "1"}):
            self.preview(text)
            time.sleep(1.3)
            second = self.preview(text)
        self.assertFalse(second["interpreter_meta"].get("cache_hit"))
        self.assertEqual(len(provider.requests), 2)
        paid = [r for r in self.rows(source="provider") if r.instruction_hash == shift_usage.instruction_hash(text)]
        self.assertEqual(len(paid), 2)  # the expired response's cost was not erased
        self.assertEqual(sum(r.cost_nanousd for r in paid), 2 * ONE_CALL_NANO)

    # ---- G. restart and workflow restoration -----------------------------------------------------------------------
    def test_G_usage_and_budget_survive_an_application_restart(self):
        provider = self.provider()
        text = self.text()
        self.preview(text)
        wid = self.activate(text)["workflow_id"]
        before = self.usage(wid)
        # "restart": every in-memory structure is gone; a fresh client reopens the saved workflow
        interpretation.clear_cache()
        llm.reset_state()
        fresh = TestClient(app)
        again = fresh.get(f"/api/shift/workflows/{wid}/llm-usage", cookies=self.cookies).json()
        self.assertEqual(again["total"], before["total"])
        self.assertEqual(again["by_task"], before["by_task"])
        self.assertTrue(again["recent"] and again["recent"][0]["task"] in ("interpret", "preview"))
        resumed = fresh.get(f"/api/shift/workflows/{wid}/resume", cookies=self.cookies)
        self.assertEqual(resumed.status_code, 200)
        self.assertEqual(len(provider.requests), 1)
        # the daily budget is shared through the ledger, so a restart does not reset the cap
        baseline = shift_usage.today_spend_usd() or 0.0  # everything already on today's ledger counts
        budget = f"{baseline + 0.0003:.9f}"  # room for one call's worst-case estimate, not for its real cost
        expensive = self.provider(lambda req: json_reply(_interp(), usage=(2000, 1000)), SHIFT_LLM_DAILY_BUDGET_USD=budget)
        with mock.patch.dict(os.environ, {"SHIFT_LLM_BUDGET_SHARED": "1"}):
            llm.reset_state()
            first = self.preview(self.text())
            self.assertEqual(first["interpreter"], "model")
            self.assertEqual(len(expensive.requests), 1)  # it really cost 7e-4, more than the 3e-4 of headroom
            interpretation.clear_cache()
            llm.reset_state()  # restart
            blocked = self.preview(self.text())
        self.assertEqual(blocked["interpreter"], "rules")
        self.assertEqual(blocked["interpreter_meta"]["fallback_reason"], "budget_exhausted")
        self.assertEqual(len(expensive.requests), 1)  # no further paid request

    # ---- H. simultaneous / repeated activation ------------------------------------------------------------------
    def test_H_concurrent_activations_cannot_duplicate_usage(self):
        provider = self.provider()
        text = self.text()
        self.preview(text)
        results, errors = [], []

        def go():
            try:
                results.append(self.activate(text)["workflow_id"])
            except Exception as exc:  # noqa: BLE001
                errors.append(exc)

        threads = [threading.Thread(target=go) for _ in range(3)]
        [t.start() for t in threads]
        [t.join() for t in threads]
        self.assertEqual(errors, [])
        self.assertEqual(len(set(results)), 3)
        self.assertEqual(len(provider.requests), 1)
        usages = [self.usage(w)["total"] for w in results]
        self.assertEqual(sum(u["provider_requests"] for u in usages), 1)  # the one paid call is on exactly one workflow
        self.assertEqual(sum(u["cost_nanousd"] for u in usages), ONE_CALL_NANO)
        self.assertEqual(sum(1 for u in usages if u["provider_requests"] == 1), 1)
        # the claim itself is atomic and idempotent
        paid = next(r for r in self.rows(source="provider") if r.workflow_id in results)
        db = SessionLocal()
        try:
            self.assertEqual(shift_usage.attribute(db, self.user.id, "another-workflow", [paid.event_id]), 0)
        finally:
            db.close()

    def test_H_identical_concurrent_previews_share_one_provider_request(self):
        provider = self.provider(lambda req: json_reply(_interp(), usage=PREVIEW_TOKENS, delay=0.4))
        text = self.text()
        out = []
        threads = [threading.Thread(target=lambda: out.append(self.preview(text))) for _ in range(4)]
        [t.start() for t in threads]
        [t.join() for t in threads]
        self.assertEqual(len(provider.requests), 1)
        self.assertEqual(sum(1 for o in out if o["interpreter_meta"].get("cache_hit")), 3)

    def test_recording_is_idempotent_on_the_event_id(self):
        meta = {"usage_event_id": "evt-" + "a" * 8, "used_model": True, "attempts": 1, "prompt_tokens": 10, "completion_tokens": 5, "total_tokens": 15, "cost_nanousd": 123, "response_id": "chatcmpl-x", "provider": "openai", "model": "m"}
        db = SessionLocal()
        try:
            for _ in range(3):
                shift_usage.record_event(db, user_id=self.user.id, workflow_id=None, task="ask", meta=dict(meta))
            rows = list(self.rows(event_id=meta["usage_event_id"]))
            self.assertEqual(len(rows), 1)
            shift_usage.record_event(db, user_id=self.user.id, workflow_id="wf-x", task="ask", meta=dict(meta))
            self.assertEqual(list(self.rows(event_id=meta["usage_event_id"]))[0].workflow_id, "wf-x")
        finally:
            db.close()

    # ---- I. disabled model / rules fallback -----------------------------------------------------------------------------
    def test_I_disabled_model_costs_nothing_and_is_labelled_a_rules_fallback(self):
        provider = FakeProvider().start()
        self.addCleanup(provider.stop)
        with mock.patch.dict(os.environ, {**provider.env(**PRICES), "SHIFT_LLM_DISABLED": "1"}):
            text = self.text()
            preview = self.preview(text)
            wid = self.activate(text)["workflow_id"]
        self.assertEqual(len(provider.requests), 0)
        self.assertEqual(preview["interpreter"], "rules")
        self.assertEqual(preview["interpreter_meta"]["fallback_reason"], "disabled")
        t = self.usage(wid)["total"]
        self.assertEqual((t["provider_requests"], t["total_tokens"], t["cost_nanousd"], t["live_responses"], t["model_used"]), (0, 0, 0, 0, 0))
        self.assertEqual(t["rules_answers"], 1)  # the activation's own interpretation
        self.assertGreaterEqual(self.user_usage()["total"]["rules_answers"], 2)  # plus the rules-only preview, user level
        self.assertEqual(t["last_fallback_reason"], "disabled")
        self.assertTrue(self.usage(wid)["cost_is_complete"])
        for event in self.rows(workflow_id=wid):
            self.assertEqual(event.source, "rules")
            self.assertEqual(event.cost_nanousd, 0)

    # ---- J. timeout, retry, malformed response -----------------------------------------------------------------------
    def test_J_timeout_and_retry_are_counted_truthfully_with_unknown_cost(self):
        provider = self.provider(lambda req: Reply(content="{}", delay=2.6), SHIFT_LLM_TIMEOUT_SECONDS="2", SHIFT_LLM_MAX_RETRIES="1")
        wid = self.activate_with_model_failure()
        self.assertGreaterEqual(len(provider.requests), 2)  # first attempt + one retry both reached the server
        events = [r for r in self.rows(workflow_id=wid) if r.source == "failed"]
        self.assertEqual(len(events), 1)
        e = events[0]
        self.assertEqual((e.attempts, e.retries), (2, 1))
        self.assertIsNone(e.cost_nanousd)  # a timeout may or may not have been billed: unknown, not zero
        self.assertEqual(e.fallback_reason, "timeout")
        u = self.usage(wid)
        self.assertFalse(u["cost_is_complete"])
        self.assertEqual(u["total"]["provider_failures"], 1)
        self.assertEqual((u["total"]["provider_requests"], u["total"]["retries"], u["total"]["cost_unknown_interactions"]), (2, 1, 1))
        self.assertEqual(u["total"]["total_tokens"], 0)  # nothing invented

    def activate_with_model_failure(self) -> str:
        return self.activate(self.text())["workflow_id"]

    def test_J_malformed_response_is_billed_for_the_tokens_it_reported(self):
        provider = self.provider(lambda req: Reply(content="this is not json", usage=(120, 12)))
        wid = self.activate(self.text())["workflow_id"]
        self.assertEqual(len(provider.requests), 1)
        e = next(r for r in self.rows(workflow_id=wid) if r.source == "provider")
        self.assertEqual((e.used_model, e.fallback_reason, e.prompt_tokens, e.completion_tokens), (0, "malformed_output", 120, 12))
        self.assertEqual(e.cost_nanousd, round((120 * 0.10 + 12 * 0.50) * 1000))
        u = self.usage(wid)["total"]
        self.assertEqual((u["live_responses"], u["model_used"], u["fallbacks"]), (1, 0, 1))  # paid, but not a model success

    def test_J_rejected_requests_are_not_billed(self):
        provider = self.provider(lambda req: Reply(status=401), SHIFT_LLM_MAX_RETRIES="1")
        wid = self.activate(self.text())["workflow_id"]
        self.assertEqual(len(provider.requests), 1)  # auth failures are never retried
        e = next(r for r in self.rows(workflow_id=wid) if r.source == "failed")
        self.assertEqual((e.attempts, e.cost_nanousd, e.fallback_reason), (1, 0, "auth_failed"))
        self.assertTrue(self.usage(wid)["cost_is_complete"])

    def test_unpriced_model_reports_unknown_cost_not_zero(self):
        provider = FakeProvider(lambda req: json_reply(_interp(), usage=(100, 10))).start()
        self.addCleanup(provider.stop)
        with mock.patch.dict(os.environ, {**provider.env(), "SHIFT_LLM_DISABLED": "0"}):
            wid = self.activate(self.text())["workflow_id"]
        u = self.usage(wid)
        self.assertIsNone(next(r for r in self.rows(workflow_id=wid) if r.source == "provider").cost_nanousd)
        self.assertFalse(u["cost_is_complete"])
        self.assertEqual((u["total"]["prompt_tokens"], u["total"]["cost_unknown_interactions"]), (100, 1))

    # ---- K. scheduled processing ----------------------------------------------------------------------------------------
    def deliver_and_run(self, wid: str, fixture: str) -> dict:
        r = self.client.post(f"/api/shift/workflows/{wid}/deliver-sample?fixture={fixture}", cookies=self.cookies)
        self.assertEqual(r.status_code, 200, r.text)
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

    def test_K_scheduled_processing_makes_no_model_calls_and_is_measured(self):
        wid = self.make_workflow()
        provider = self.provider()  # a live model is configured and reachable
        before = self.usage(wid)
        self.deliver_and_run(wid, "D")
        self.assertEqual(len(provider.requests), 0)
        after = self.usage(wid)
        self.assertEqual(after["scheduled_processing"]["runs_recorded"], before["scheduled_processing"]["runs_recorded"] + 1)
        self.assertEqual(after["scheduled_processing"]["model_calls"], 0)
        self.assertEqual(after["scheduled_processing_model_calls"], 0)
        self.assertEqual(after["total"]["provider_requests"], before["total"]["provider_requests"])
        self.assertTrue(after["scheduled_processing"]["measured"])
        row = [r for r in self.rows(workflow_id=wid, source="scheduled")][-1]
        self.assertEqual((row.attempts, row.cost_nanousd, row.task), (0, 0, "scheduled"))

    def test_K_frequent_scheduled_runs_roll_up_into_one_row_per_day(self):
        wid = self.make_workflow()
        db = SessionLocal()
        try:
            wf = shift_tools.get_workflow_for_user(db, wid, self.user.id)
            errors = []

            def run(n):
                s = SessionLocal()
                try:
                    shift_usage.record_scheduled(s, shift_tools.get_workflow_for_user(s, wid, self.user.id), {"blocked": 0}, "succeeded")
                except Exception as exc:  # pragma: no cover
                    errors.append(exc)
                finally:
                    s.close()

            threads = [threading.Thread(target=run, args=(i,)) for i in range(12)]
            [t.start() for t in threads]
            [t.join() for t in threads]
            self.assertEqual(errors, [])
            rows = [r for r in self.rows(workflow_id=wid, source="scheduled")]
            self.assertEqual(len(rows), 1)  # one row for the day, however many executions
            self.assertEqual(rows[0].occurrences, 12)
            summary = shift_usage.workflow_summary(db, wf)
            self.assertEqual(summary["scheduled_processing"]["runs_recorded"], 12)
            self.assertEqual(summary["scheduled_processing"]["model_calls"], 0)
        finally:
            db.close()

    def test_K_the_guard_blocks_and_counts_any_model_call_inside_scheduled_code(self):
        provider = self.provider()
        with llm.no_model_calls("scheduled_processing") as guard:
            out = llm.call_json("shift_interpret", "s", "u", {"type": "object"})
        self.assertFalse(out.ok)
        self.assertEqual(out.meta["fallback_reason"], "blocked_scheduled")
        self.assertEqual((guard["blocked"], len(provider.requests)), (1, 0))
        wid = self.make_workflow()
        db = SessionLocal()
        try:
            wf = shift_tools.get_workflow_for_user(db, wid, self.user.id)
            shift_usage.record_scheduled(db, wf, guard, "succeeded")
            summary = shift_usage.workflow_summary(db, wf)
        finally:
            db.close()
        self.assertEqual(summary["scheduled_processing"]["blocked_attempts"], 1)
        self.assertEqual(summary["scheduled_processing"]["model_calls"], 0)  # blocked, never sent
        # outside the guard the same call works again
        self.assertTrue(llm.call_json("shift_interpret", "s", "u", {"type": "object"}).meta["attempts"] >= 1)

    # ---- L. explicit approval -----------------------------------------------------------------------------------------------
    def test_L_explicit_watch_approval_makes_no_model_call(self):
        wid = self.make_workflow()
        provider = self.provider(lambda req: json_reply(_route("create_cover_watch", "P2", threshold_days=7), usage=(180, 30)))
        proposal = self.ask(wid, "Tell me when P2 gets back above seven days of cover.")
        self.assertEqual(len(provider.requests), 1)
        self.assertTrue(proposal["proposal"])
        t0 = self.usage(wid)["total"]
        approved = self.ask(
            wid,
            "Tell me when P2 gets back above seven days of cover.",
            approve_watch=True,
            proposal_id=proposal["proposal"]["proposal_id"],
            watch_product_id=proposal["proposal"]["product_id"],
            watch_threshold_days=proposal["proposal"]["threshold_days"],
        )
        self.assertEqual(len(provider.requests), 1)  # the approval did not call the provider
        t1 = approved["llm_usage"]["total"]
        self.assertEqual(t1["provider_requests"], t0["provider_requests"])
        self.assertEqual(t1["cost_nanousd"], t0["cost_nanousd"])
        self.assertEqual(t1["approvals"], t0["approvals"] + 1)
        row = [r for r in self.rows(workflow_id=wid, task="approval")][-1]
        self.assertEqual((row.source, row.attempts, row.cost_nanousd, row.used_model), ("approval", 0, 0, 0))

    # ---- legacy + precision -----------------------------------------------------------------------------------------------------
    def test_legacy_counters_on_old_workflows_are_still_shown(self):
        wid = self.make_workflow()
        db = SessionLocal()
        try:
            wf = db.query(ShiftWorkflow).filter(ShiftWorkflow.workflow_id == wid).first()
            rules = dict(wf.rules or {})
            rules["llm_usage"] = {"total": {"interactions": 4, "model_used": 3, "provider_requests": 3, "prompt_tokens": 600, "completion_tokens": 90, "total_tokens": 690, "cost_usd": 0.0001}, "by_task": {}}
            wf.rules = rules
            db.commit()
        finally:
            db.close()
        t = self.usage(wid)["total"]
        self.assertEqual((t["provider_requests"], t["prompt_tokens"]), (3, 600))
        self.assertAlmostEqual(t["cost_usd"], 0.0001, places=12)

    def test_cost_keeps_nanodollar_precision_internally(self):
        cfg = llm.get_config({"SHIFT_LLM_PROVIDER": "openai", "SHIFT_LLM_API_KEY": "synthetic-test-key-0123456789"})
        spent = llm.cost_usd(cfg, 1000, 100, 400)
        self.assertEqual(round(spent * 1e9), round((600 * 0.10 + 400 * 0.01 + 100 * 0.50) * 1000))
        provider = self.provider(lambda req: json_reply(_interp(), usage=(7, 3)))
        wid = self.activate(self.text())["workflow_id"]
        t = self.usage(wid)["total"]
        self.assertEqual(t["cost_nanousd"], round((7 * 0.10 + 3 * 0.50) * 1000))  # 2_200 nano-USD, not rounded away
        self.assertEqual(t["cost_usd"], t["cost_nanousd"] / 1e9)


if __name__ == "__main__":
    unittest.main()
