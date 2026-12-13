"""Final pre-production polish: unsupported previews, routing, watch semantics, source labels, sample data."""

from __future__ import annotations

import os
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT))
sys.path.insert(0, str(REPO_ROOT / "tests"))

_TEST_DB = REPO_ROOT / "tests" / "_shift_final_polish.sqlite"
os.environ["DATABASE_URL"] = f"sqlite:///{_TEST_DB}"
os.environ["SHIFT_SCHEDULER_DISABLED"] = "1"
os.environ["SHIFT_LLM_NO_LOCAL_ENV"] = "1"
os.environ["SHIFT_LLM_BUDGET_SHARED"] = "0"
os.environ["SHIFT_LLM_DISABLED"] = "1"
if _TEST_DB.exists():
    _TEST_DB.unlink()

from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402
from app.services.auth import create_access_token  # noqa: E402
from app.services.shift import ask, ask_routing, interpretation, llm  # noqa: E402
from app.services.shift import tools as shift_tools  # noqa: E402
from test_shift_usage_ledger import GOAL, PRICES, _copy, _interp, _route, _user  # noqa: E402
from fake_llm import FakeProvider, json_reply  # noqa: E402

KNOWN = ["P1", "P2", "P3", "P4", "P5"]


class PolishTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        os.chdir(REPO_ROOT)
        cls.user = _user("shift_polish_a")
        cls.cookies = {"session_token": create_access_token(data={"sub": cls.user.username})}
        cls.client = TestClient(app)
        cls.sales, cls.inv = _copy(cls.user.id, "A", "polish")
        r = cls.client.post(
            "/api/shift/agent/activate",
            json={"instruction": GOAL, "sales_path": cls.sales, "inventory_path": cls.inv, "schedule_type": "cron_daily", "hour": 8, "minute": 30, "run_now": True, "run_async": False},
            cookies=cls.cookies,
        )
        assert r.status_code == 200, r.text
        cls.wid = r.json()["workflow_id"]

    def setUp(self):
        interpretation.clear_cache()
        llm.reset_state()

    def ask(self, question, **extra):
        r = self.client.post(f"/api/shift/workflows/{self.wid}/ask", json={"question": question, **extra}, cookies=self.cookies)
        self.assertEqual(r.status_code, 200, r.text)
        return r.json()

    # ---- polish 1 -----------------------------------------------------------------------------------
    def test_unsupported_instruction_is_not_presented_as_an_executable_schedule(self):
        r = self.client.post(
            "/api/shift/agent/interpret",
            json={"instruction": "Forecast my revenue next year.", "sales_path": self.sales, "inventory_path": self.inv},
            cookies=self.cookies,
        ).json()
        self.assertFalse(r["supported"])
        self.assertFalse(r["executable"])
        self.assertEqual(r["schedule"]["time_source"], "none")
        self.assertIn("supports one outcome", r["summary"])

    def test_supported_instruction_is_executable(self):
        r = self.client.post(
            "/api/shift/agent/interpret",
            json={"instruction": GOAL, "sales_path": self.sales, "inventory_path": self.inv},
            cookies=self.cookies,
        ).json()
        self.assertTrue(r["executable"])
        self.assertEqual(r["schedule"]["time_source"], "instruction")

    # ---- polish 2 -----------------------------------------------------------------------------------
    def test_cannot_be_explained_routes_to_unassessable_products(self):
        for question in (
            "Which products cannot be explained?",
            "Which products can't be explained?",
            "Which products have no reliable estimate?",
            "Which products can't be forecast?",
            "What products can't you assess?",
            "Which products cannot be assessed because the data is incomplete?",
        ):
            call = ask_routing.rules_route(question, KNOWN)
            self.assertEqual(call.tool, "list_unassessable_products", question)

    def test_ordinary_questions_keep_their_routes(self):
        self.assertEqual(ask_routing.rules_route("Which products are at risk?", KNOWN).tool, "get_brief_summary")
        self.assertEqual(ask_routing.rules_route("Why did P2 become newly at risk?", KNOWN).tool, "compare_product_across_briefs")

    def test_unassessable_answer_names_each_product_and_reason(self):
        out = self.ask("Which products cannot be explained?")
        self.assertEqual(out["tool_calls"][0]["tool"], "list_unassessable_products")
        items = {i["product_id"]: i for i in out["evidence"]["unassessable"]}
        self.assertEqual(sorted(items), ["P4", "P5"])
        self.assertEqual(items["P4"]["sales_status"], "missing")
        self.assertEqual(items["P5"]["sales_status"], "zero")
        for pid in ("P4", "P5"):
            self.assertIn(pid, out["answer"])

    # ---- polish 3 / 5 -------------------------------------------------------------------------------
    def test_rules_answer_is_labelled_and_has_no_raw_internal_url(self):
        out = self.ask("Which products are at risk?")
        self.assertEqual(out["interpreter_meta"]["execution_source"], "rules")
        self.assertEqual(out["interpreter_meta"]["execution_label"], "Rules fallback")
        self.assertTrue(out["brief_url"])
        self.assertNotIn("/tools/shift", out["answer"])
        self.assertNotIn("http", out["answer"])

    def test_live_and_cached_answers_are_labelled_distinctly(self):
        provider = FakeProvider(lambda req: json_reply(_route("get_brief_summary"), usage=(300, 20))).start()
        self.addCleanup(provider.stop)
        patcher = mock.patch.dict(os.environ, {**provider.env(**PRICES), "SHIFT_LLM_DISABLED": "0"})
        patcher.start()
        self.addCleanup(patcher.stop)
        out = self.ask("Which products are at risk right now?")
        self.assertEqual(out["interpreter_meta"]["execution_label"], "Live model response")
        self.assertEqual(len(provider.requests), 1)
        provider.responder = lambda req: json_reply(_interp(hour=7, minute=15), usage=(210, 25))
        body = {"instruction": "Every morning at 7:15 check my inventory and flag stock-outs in 7 days", "sales_path": self.sales, "inventory_path": self.inv}
        first = self.client.post("/api/shift/agent/interpret", json=body, cookies=self.cookies).json()
        second = self.client.post("/api/shift/agent/interpret", json=body, cookies=self.cookies).json()
        self.assertEqual(first["interpreter_meta"]["execution_label"], "Live model response")
        self.assertEqual(second["interpreter_meta"]["execution_label"], "Cached model response")
        self.assertTrue(second["interpreter_meta"]["cache_hit"])
        self.assertEqual(len(provider.requests), 2)  # the repeat made no provider request

    def test_recent_activity_excludes_scheduled_rows_and_names_each_source(self):
        usage = self.client.get(f"/api/shift/workflows/{self.wid}/llm-usage", cookies=self.cookies).json()
        self.assertTrue(all(e["source"] != "scheduled" for e in usage["recent"]))
        for e in usage["recent"]:
            self.assertTrue(e["label"])

    # ---- polish 4 -----------------------------------------------------------------------------------
    def test_sample_data_flag_follows_the_data(self):
        wf = SimpleNamespace(sales_path="uploads/user_1/shift_sample_a_sales.csv", inventory_path="uploads/user_1/shift_sample_a_inventory.csv", rules={})
        self.assertTrue(shift_tools.uses_sample_data(wf))
        wf.rules = {"delivery": {"source": "sample_D"}}
        self.assertTrue(shift_tools.uses_sample_data(wf))
        wf.rules = {"delivery": {"source": "upload"}}  # real data replaced the samples
        self.assertFalse(shift_tools.uses_sample_data(wf))
        wf.rules = {}
        wf.sales_path, wf.inventory_path = "uploads/user_1/my_sales.csv", "uploads/user_1/my_inventory.csv"
        self.assertFalse(shift_tools.uses_sample_data(wf))

    def test_workflow_payload_exposes_sample_flag(self):
        wf = self.client.get(f"/api/shift/workflows/{self.wid}", cookies=self.cookies).json()
        self.assertIs(wf["uses_sample_data"], False)  # these are the user's own copies
        live = self.client.get(f"/api/shift/workflows/{self.wid}/live", cookies=self.cookies).json()
        self.assertIs(live["uses_sample_data"], False)
        samples = self.client.post("/api/shift/samples?fixture=A", cookies=self.cookies).json()
        r = self.client.post(
            "/api/shift/agent/activate",
            json={"instruction": GOAL, "sales_path": samples["sales_path"], "inventory_path": samples["inventory_path"], "schedule_type": "cron_daily", "hour": 8, "minute": 30, "run_now": False, "run_async": False},
            cookies=self.cookies,
        ).json()
        sample_wf = self.client.get(f"/api/shift/workflows/{r['workflow_id']}", cookies=self.cookies).json()
        self.assertIs(sample_wf["uses_sample_data"], True)

    # ---- polish 6 -----------------------------------------------------------------------------------
    def test_strict_wording_is_detected(self):
        for text in ("tell me when P1 is above 7 days", "when P1 gets more than 7 days", "once P1 exceeds 7 days of cover", "back above seven days"):
            self.assertTrue(ask.asks_for_strictly_more(text), text)
        for text in ("tell me when P1 reaches 7 days", "when P1 is at least 7 days", "when P1 is 7 days or more", "when P1 gets back to seven days", "7 days or above"):
            self.assertFalse(ask.asks_for_strictly_more(text), text)

    def test_above_wording_states_the_supported_condition_and_saves_nothing(self):
        before = len(self.client.get(f"/api/shift/workflows/{self.wid}/watches", cookies=self.cookies).json()["watches"])
        out = self.ask("Tell me when P3 is above 7 days of cover.")
        self.assertEqual(out["status"], "needs_approval")
        self.assertEqual(out["proposal"]["comparison"], "at_least")
        self.assertEqual(out["proposal"]["requested_comparison"], "strictly_above")
        self.assertIn("at least 7", out["proposal"]["summary"])
        self.assertIn("cannot test strictly more than", out["answer"])
        after = len(self.client.get(f"/api/shift/workflows/{self.wid}/watches", cookies=self.cookies).json()["watches"])
        self.assertEqual(before, after)  # confirmation is still required

    def test_plain_wording_gets_no_caveat(self):
        out = self.ask("Tell me when P3 reaches 6 days of cover.")
        self.assertEqual(out["status"], "needs_approval")
        self.assertEqual(out["proposal"]["requested_comparison"], "at_least")
        self.assertNotIn("cannot test", out["answer"])


if __name__ == "__main__":
    unittest.main()
