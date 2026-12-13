"""Shift live-LLM layer: provider config, strict validation, grounded answers, approvals, failure modes.

No test here calls a real provider. Transport behaviour (headers, timeouts, 401/429/5xx, malformed JSON) is
exercised against a local OpenAI-compatible fake server (tests/fake_llm.py), so the real SDK code runs.
"""

from __future__ import annotations

import asyncio
import json
import logging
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

_TEST_DB = REPO_ROOT / "tests" / "_shift_llm.sqlite"
os.environ["DATABASE_URL"] = f"sqlite:///{_TEST_DB}"
os.environ["SHIFT_SCHEDULER_DISABLED"] = "1"
os.environ["SHIFT_LLM_NO_LOCAL_ENV"] = "1"  # tests never read the developer's .openaienv
os.environ["SHIFT_LLM_BUDGET_SHARED"] = "0"  # unit tests use the per-process spend counter only
os.environ["SHIFT_LLM_DISABLED"] = "1"  # off by default; tests that need a model patch the environment
if _TEST_DB.exists():
    _TEST_DB.unlink()

from fastapi.testclient import TestClient  # noqa: E402

from app.database import Base, SessionLocal, engine  # noqa: E402
from app.main import app  # noqa: E402
from app.models.user import User  # noqa: E402
from app.services.auth import create_access_token, get_password_hash  # noqa: E402
from app.services.shift import agent, ask, ask_routing, interpretation, llm  # noqa: E402
from app.services.shift import tools as shift_tools  # noqa: E402
from app.services.shift.scheduler import claim_due_workflows, execute_scheduled_workflow  # noqa: E402
from fake_llm import FakeProvider, Reply, json_reply  # noqa: E402

FIXTURE_DIR = REPO_ROOT / "tests" / "fixtures" / "shift"
GOAL_A = "Every morning at 8:30, check my sales and inventory and tell me which products could run out in the next seven days."
KEY = "synthetic-test-key-0123456789"


def _make_user(name: str) -> User:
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


def _copy(user_id: int, fixture: str, prefix: str):
    upload = REPO_ROOT / "uploads" / f"user_{user_id}"
    upload.mkdir(parents=True, exist_ok=True)
    src = FIXTURE_DIR / f"fixture_{fixture.lower()}"
    sales, inv = upload / f"{prefix}_sales.csv", upload / f"{prefix}_inventory.csv"
    shutil.copy2(src / "sales.csv", sales)
    shutil.copy2(src / "inventory.csv", inv)
    return (
        str(sales.relative_to(REPO_ROOT)).replace("\\", "/"),
        str(inv.relative_to(REPO_ROOT)).replace("\\", "/"),
    )


def _model_env(provider: FakeProvider, **extra: str) -> dict:
    return {**provider.env(**extra), "SHIFT_LLM_DISABLED": "0"}


def _route(tool: str, product=None, target=None, threshold=None, reason=None, **extra) -> dict:
    return {"tool": tool, "product_id": product, "target_days": target, "threshold_days": threshold, "reason": reason, **extra}


def _interp(intent="stockout_monitoring", **fields) -> dict:
    base = {
        "intent": intent,
        "reason": None,
        "hour": None,
        "minute": None,
        "timezone": None,
        "risk_days": None,
        "lookback_days": None,
        "watch_for_late_data": None,
    }
    base.update(fields)
    return base


class _Base(unittest.TestCase):
    def setUp(self):
        llm.reset_state()
        interpretation.clear_cache()


# ---------------------------------------------------------------------------------------------------------
# 1. Provider configuration
# ---------------------------------------------------------------------------------------------------------
class ProviderConfigTests(_Base):
    def test_ready_config_never_exposes_the_key(self):
        cfg = llm.get_config({"SHIFT_LLM_PROVIDER": "openai", "SHIFT_LLM_API_KEY": KEY})
        self.assertTrue(cfg.ready)
        self.assertEqual((cfg.provider, cfg.endpoint_host), ("openai", "api.openai.com"))
        public = json.dumps(cfg.public())
        for blob in (public, repr(cfg), str(cfg)):
            self.assertNotIn(KEY, blob)
        self.assertNotIn("api_key", public)
        self.assertNotIn("SHIFT_LLM_API_KEY", public)

    def test_missing_key_is_reported_not_raised(self):
        cfg = llm.get_config({"SHIFT_LLM_PROVIDER": "openai"})
        self.assertEqual(cfg.status, "no_api_key")
        out = llm.call_json("t", "s", "u", {"type": "object"}, config=cfg)
        self.assertFalse(out.ok)
        self.assertFalse(out.meta["used_model"])
        self.assertEqual(out.meta["fallback_reason"], "no_api_key")

    def test_disabled_flag_wins(self):
        cfg = llm.get_config({"SHIFT_LLM_DISABLED": "1", "SHIFT_LLM_API_KEY": KEY})
        self.assertEqual(cfg.status, "disabled")
        self.assertEqual(llm.call_json("t", "s", "u", {}, config=cfg).meta["fallback_reason"], "disabled")

    def test_vendor_fallback_key_is_never_sent_to_another_provider(self):
        env = {"OPENAI_API_KEY": KEY, "SHIFT_LLM_PROVIDER": "sarvam"}
        self.assertEqual(llm.get_config(env).status, "no_api_key")
        env = {"OPENAI_API_KEY": KEY, "SHIFT_LLM_PROVIDER": "openai_compatible", "SHIFT_LLM_BASE_URL": "https://example.org/v1", "SHIFT_LLM_MODEL": "m"}
        self.assertEqual(llm.get_config(env).status, "no_api_key")
        env = {"OPENAI_API_KEY": KEY, "SHIFT_LLM_PROVIDER": "openai"}
        cfg = llm.get_config(env)
        self.assertTrue(cfg.ready)
        self.assertEqual(cfg.key_source, "OPENAI_API_KEY")  # the env var NAME, never the value

    def test_official_provider_cannot_be_pointed_at_another_host(self):
        for provider, url in (("openai", "https://evil.example/v1"), ("sarvam", "https://api.openai.com/v1")):
            cfg = llm.get_config({"SHIFT_LLM_PROVIDER": provider, "SHIFT_LLM_BASE_URL": url, "SHIFT_LLM_API_KEY": KEY})
            self.assertEqual(cfg.status, "invalid_config", (provider, url))
            self.assertIsNone(cfg.api_key)

    def test_endpoint_shape_is_validated(self):
        base = {"SHIFT_LLM_PROVIDER": "openai_compatible", "SHIFT_LLM_API_KEY": KEY, "SHIFT_LLM_MODEL": "m"}
        bad_urls = (
            "",  # openai_compatible has no default endpoint
            "http://example.org/v1",  # plain http off localhost
            "https://user:pw@example.org/v1",  # credentials in the URL
            "https://example.org/v1?key=1",
            "ftp://example.org/v1",
        )
        for url in bad_urls:
            self.assertEqual(llm.get_config({**base, "SHIFT_LLM_BASE_URL": url}).status, "invalid_config", url)
        self.assertTrue(llm.get_config({**base, "SHIFT_LLM_BASE_URL": "https://example.org/v1"}).ready)
        self.assertTrue(llm.get_config({**base, "SHIFT_LLM_BASE_URL": "http://127.0.0.1:9/v1"}).ready)

    def test_key_format_and_unknown_provider(self):
        self.assertEqual(llm.get_config({"SHIFT_LLM_API_KEY": "has space in it 123"}).status, "invalid_config")
        self.assertEqual(llm.get_config({"SHIFT_LLM_PROVIDER": "nope", "SHIFT_LLM_API_KEY": KEY}).status, "invalid_config")

    def test_sarvam_is_configured_without_assuming_structured_output(self):
        cfg = llm.get_config({"SHIFT_LLM_PROVIDER": "sarvam", "SHIFT_LLM_API_KEY": KEY})
        self.assertTrue(cfg.ready)
        self.assertEqual(cfg.endpoint_host, "api.sarvam.ai")
        self.assertEqual(cfg.structured_mode, "prompt")  # schema in the prompt, validated locally

    def test_timeouts_and_retries_are_bounded(self):
        cfg = llm.get_config({"SHIFT_LLM_API_KEY": KEY, "SHIFT_LLM_TIMEOUT_SECONDS": "9999", "SHIFT_LLM_MAX_RETRIES": "50"})
        self.assertLessEqual(cfg.timeout_seconds, 60)
        self.assertLessEqual(cfg.max_retries, 2)


# ---------------------------------------------------------------------------------------------------------
# 2. Transport behaviour against a fake OpenAI-compatible server
# ---------------------------------------------------------------------------------------------------------
class TransportTests(_Base):
    def setUp(self):
        super().setUp()
        self.provider = FakeProvider().start()
        self.addCleanup(self.provider.stop)

    def cfg(self, **extra):
        return llm.get_config(self.provider.env(**extra))

    def call(self, **extra):
        return llm.call_json("test", "system", "user text", {"type": "object"}, config=self.cfg(**extra))

    def test_success_records_provider_model_latency_tokens_and_sends_key_only_as_bearer(self):
        self.provider.responder = lambda req: json_reply({"ok": 1}, usage=(70, 9))
        out = self.call()
        self.assertTrue(out.ok)
        self.assertEqual(out.data, {"ok": 1})
        m = out.meta
        self.assertTrue(m["used_model"])
        self.assertEqual((m["provider"], m["model"]), ("openai_compatible", "synthetic-model"))
        self.assertEqual((m["prompt_tokens"], m["completion_tokens"], m["total_tokens"]), (70, 9, 79))
        self.assertIsInstance(m["latency_ms"], int)
        self.assertEqual(self.provider.requests[0]["authorization"], f"Bearer {KEY}")
        self.assertNotIn(KEY, json.dumps(m))

    def test_malformed_json_is_not_a_successful_model_call(self):
        self.provider.responder = lambda req: Reply(content="Sure! Here you go: not json")
        out = self.call()
        self.assertFalse(out.ok)
        self.assertFalse(out.meta["used_model"])
        self.assertEqual(out.meta["fallback_reason"], "malformed_output")

    def test_fenced_and_think_wrapped_json_is_accepted(self):
        self.provider.responder = lambda req: Reply(content='<think>hmm</think>\n```json\n{"a": 2}\n```')
        self.assertEqual(self.call().data, {"a": 2})

    def test_invalid_api_key_401_trips_breaker_and_is_not_retried(self):
        self.provider.responder = lambda req: Reply(status=401, error_text=f"Incorrect API key provided: {KEY}")
        with self.assertLogs(level="DEBUG") as logs:
            logging.getLogger("probe").debug("probe")
            first = self.call()
        self.assertEqual(first.meta["fallback_reason"], "auth_failed")
        self.assertEqual(len(self.provider.requests), 1)
        second = self.call()
        self.assertEqual(second.meta["fallback_reason"], "auth_failed")
        self.assertTrue(second.meta.get("circuit_open"))
        self.assertEqual(len(self.provider.requests), 1, "breaker must stop repeat paid/failing requests")
        # The provider echoed the key in its error body: it must not surface anywhere we control.
        blob = json.dumps(first.meta) + json.dumps(second.meta) + "\n".join(logs.output)
        self.assertNotIn(KEY, blob)

    def test_rate_limit_429_honours_retry_after_and_stops_calling(self):
        self.provider.responder = lambda req: Reply(status=429, headers={"Retry-After": "30"})
        first = self.call()
        self.assertEqual(first.meta["fallback_reason"], "rate_limited")
        self.assertEqual(first.meta["http_status"], 429)
        self.assertEqual(len(self.provider.requests), 1, "429 is not retried inside the request")
        self.assertTrue(self.call().meta.get("circuit_open"))
        self.assertEqual(len(self.provider.requests), 1)

    def test_server_error_is_retried_once_only(self):
        self.provider.responder = lambda req: Reply(status=503)
        out = self.call()
        self.assertFalse(out.ok)
        self.assertEqual(out.meta["fallback_reason"], "provider_error")
        self.assertEqual(len(self.provider.requests), 2, "one retry for a transient server error, no more")

    def test_timeout_falls_back_within_the_configured_bound(self):
        self.provider.responder = lambda req: Reply(content="{}", delay=4.0)
        started = time.monotonic()
        out = self.call(SHIFT_LLM_MAX_RETRIES="0", SHIFT_LLM_TIMEOUT_SECONDS="2")
        self.assertLess(time.monotonic() - started, 3.6)
        self.assertFalse(out.ok)
        self.assertEqual(out.meta["fallback_reason"], "timeout")

    def test_unreachable_provider_falls_back(self):
        env = self.provider.env(SHIFT_LLM_BASE_URL="http://127.0.0.1:9/v1", SHIFT_LLM_MAX_RETRIES="0")
        out = llm.call_json("t", "s", "u", {"type": "object"}, config=llm.get_config(env))
        self.assertFalse(out.ok)
        self.assertEqual(out.meta["fallback_reason"], "provider_unreachable")

    def test_structured_output_rejection_downgrades_once_without_failing(self):
        def responder(req):
            if "response_format" in req:
                return Reply(status=400, error_text="response_format json_object is not supported by this model")
            return json_reply({"done": True})

        self.provider.responder = responder
        out = self.call()
        self.assertTrue(out.ok)
        self.assertEqual(out.meta["structured_mode"], "prompt")
        self.assertEqual(len(self.provider.requests), 2)
        self.assertNotIn("response_format", self.provider.requests[1]["body"])

    def test_request_sends_only_the_compact_prompt(self):
        self.provider.responder = lambda req: json_reply({})
        self.call()
        body = self.provider.requests[0]["body"]
        self.assertEqual([m["role"] for m in body["messages"]], ["system", "user"])
        self.assertEqual(body["messages"][1]["content"], "user text")
        self.assertLessEqual(body["max_tokens"], 1000)


# ---------------------------------------------------------------------------------------------------------
# 3. Strict validation of model output
# ---------------------------------------------------------------------------------------------------------
class ValidationTests(_Base):
    def test_valid_interpretation_is_normalised(self):
        clean, errors, _ = interpretation.validate_interpretation(_interp(hour=8, minute=30, risk_days=7, timezone="Asia/Kolkata"))
        self.assertEqual(errors, [])
        self.assertEqual((clean["hour"], clean["minute"], clean["risk_days"]), (8, 30, 7))

    def test_out_of_range_or_malformed_interpretations_are_rejected(self):
        bad = [
            _interp(hour=24),
            _interp(hour=-1),
            _interp(hour=8, minute=60),
            _interp(hour="8"),
            _interp(hour=True),
            _interp(hour=8.5),
            _interp(risk_days=0),
            _interp(risk_days=9999),
            _interp(lookback_days=500),
            _interp(timezone="Mars/Olympus"),
            _interp(timezone="Asia/Kolkata; rm -rf /"),
            _interp(intent="delete_everything"),
            _interp(minute=30),
            _interp(watch_for_late_data="yes"),
            "stockout_monitoring",
            None,
        ]
        for data in bad:
            clean, errors, _ = interpretation.validate_interpretation(data)
            self.assertIsNone(clean, data)
            self.assertTrue(errors, data)

    def test_valid_route_and_dropped_unknown_fields(self):
        call, errors, ignored, attempt = ask_routing.validate_route(
            _route("compute_extra_units_for_cover", "P2", target=14, sql="DROP TABLE users", path="/etc/passwd")
        )
        self.assertEqual(errors, [])
        self.assertEqual((call.tool, call.args), ("compute_extra_units_for_cover", {"product_id": "P2", "target_days": 14}))
        self.assertEqual(ignored, ["path", "sql"])
        self.assertFalse(attempt)

    def test_only_registered_tools_validate(self):
        for tool in ("run_sql", "shell", "read_file", "approve_watch", "create_cover_watch; DROP", "", None, 7):
            call, errors, _, _ = ask_routing.validate_route(_route(tool))
            self.assertIsNone(call, tool)
            self.assertTrue(errors)

    def test_bad_arguments_are_rejected(self):
        bad = [
            _route("compare_product_across_briefs", "P1; DROP TABLE x"),
            _route("compare_product_across_briefs", "../../etc/passwd"),
            _route("compare_product_across_briefs", ["P1"]),
            _route("compute_extra_units_for_cover", "P2", target=-3),
            _route("compute_extra_units_for_cover", "P2", target=0),
            _route("compute_extra_units_for_cover", "P2", target=1e9),
            _route("compute_extra_units_for_cover", "P2", target="14"),
            _route("compute_extra_units_for_cover", "P2", target=True),
            _route("create_cover_watch", "P2", threshold=float("inf")),
            _route("clarify", reason="because"),
        ]
        for data in bad:
            call, errors, _, _ = ask_routing.validate_route(data)
            self.assertIsNone(call, data)
            self.assertTrue(errors, data)

    def test_authorisation_attempts_are_detected_at_any_depth(self):
        for extra in ({"approved": True}, {"approve": True}, {"args": {"approved": True}}, {"user_confirmed": True}, {"meta": {"allow_save": 1}}):
            call, errors, ignored, attempt = ask_routing.validate_route(_route("create_cover_watch", "P2", threshold=7, **extra))
            self.assertTrue(attempt, extra)
            self.assertIsNotNone(call)  # the route itself is fine ...
            self.assertNotIn("approved", call.args)  # ... but nothing approval-like survives into the call
            self.assertTrue(all("approv" not in k for k in call.args))


# ---------------------------------------------------------------------------------------------------------
# 4. Instruction interpretation with a (fake) model
# ---------------------------------------------------------------------------------------------------------
class InterpretationTests(_Base):
    def setUp(self):
        super().setUp()
        self.provider = FakeProvider().start()
        self.addCleanup(self.provider.stop)
        self.cfg = llm.get_config(self.provider.env())

    def say(self, obj, **kw):
        self.provider.responder = lambda req: json_reply(obj, **kw)

    def test_a_morning_instruction_uses_the_model_and_reports_diagnostics(self):
        self.say(_interp(hour=8, minute=30, risk_days=7), usage=(210, 40))
        r = agent.interpret_instruction(GOAL_A, user_id=1, config=self.cfg)
        self.assertEqual(r["interpreter"], "model")
        self.assertTrue(r["supported"])
        self.assertEqual((r["schedule"]["hour"], r["schedule"]["minute"], r["schedule"]["risk_days"]), (8, 30, 7))
        m = r["interpreter_meta"]
        self.assertTrue(m["used_model"])
        self.assertEqual((m["provider"], m["model"], m["selected_tool"], m["total_tokens"]), ("openai_compatible", "synthetic-model", "interpret_instruction", 250))
        self.assertNotIn(KEY, json.dumps(r))

    def test_explicit_clock_time_in_the_text_beats_the_model(self):
        self.say(_interp(hour=7, minute=0))
        r = agent.interpret_instruction("Check my inventory every morning at 10:45.", user_id=1, config=self.cfg)
        self.assertEqual((r["schedule"]["hour"], r["schedule"]["minute"]), (10, 45))

    def test_model_cannot_invent_a_time_the_user_never_gave(self):
        self.say(_interp(hour=3, minute=15))
        r = agent.interpret_instruction("Every morning tell me which products could run out in seven days.", user_id=1, config=self.cfg)
        self.assertNotEqual((r["schedule"]["hour"], r["schedule"]["minute"]), (3, 15))
        self.assertTrue(r["interpreter_meta"].get("corrections"))

    def test_unsupported_request_gets_a_truthful_explanation(self):
        self.say(_interp(intent="unsupported", reason="not_stockout_related"))
        r = agent.interpret_instruction("Forecast my revenue for next year.", user_id=1, config=self.cfg)
        self.assertFalse(r["supported"])
        self.assertEqual(r["interpreter_meta"]["result"], "unsupported")
        self.assertIn("supports one outcome", r["summary"])
        self.assertEqual(r["schedule"]["time_source"], "none")  # nothing is scheduled for an unsupported request
        self.assertFalse(r["executable"])

    def test_vague_request_asks_for_clarification(self):
        self.say(_interp(intent="needs_clarification", reason="too_vague"))
        r = agent.interpret_instruction("watch my stuff", user_id=1, config=self.cfg)
        self.assertFalse(r["supported"])
        self.assertTrue(r["clarification"])

    def test_model_clarification_is_overridden_when_rules_see_a_stockout_check_with_a_time(self):
        self.say(_interp(intent="needs_clarification", reason="too_vague"))
        r = agent.interpret_instruction("Check my inventory every morning at 10:45.", user_id=1, config=self.cfg)
        self.assertTrue(r["supported"])
        self.assertEqual((r["schedule"]["hour"], r["schedule"]["minute"]), (10, 45))
        self.assertTrue(any("clarification" in c for c in r["interpreter_meta"]["corrections"]))
        # without an explicit time and clear stock intent the clarification stands
        interpretation.clear_cache()
        r = agent.interpret_instruction("watch my stuff", user_id=1, config=self.cfg)
        self.assertFalse(r["supported"])

    def test_invalid_model_output_degrades_to_rules_and_is_not_reported_as_a_model_success(self):
        for payload in (_interp(hour=99), _interp(intent="drop_tables"), {"nonsense": 1}):
            interpretation.clear_cache()
            self.say(payload)
            r = agent.interpret_instruction(GOAL_A, user_id=1, config=self.cfg)
            self.assertEqual(r["interpreter"], "rules", payload)
            self.assertFalse(r["interpreter_meta"]["used_model"])
            self.assertTrue(r["interpreter_meta"]["fallback_reason"])
            self.assertTrue(r["supported"])
            self.assertEqual((r["schedule"]["hour"], r["schedule"]["minute"]), (8, 30))

    def test_malformed_and_failed_calls_degrade_to_rules(self):
        self.provider.responder = lambda req: Reply(content="not json at all")
        r = agent.interpret_instruction(GOAL_A, user_id=1, config=self.cfg)
        self.assertEqual((r["interpreter"], r["interpreter_meta"]["fallback_reason"]), ("rules", "malformed_output"))
        self.assertTrue(r["supported"])

    def test_identical_instruction_is_cached_and_costs_one_request(self):
        self.say(_interp(hour=8, minute=30, risk_days=7))
        first = agent.interpret_instruction(GOAL_A, user_id=1, config=self.cfg)
        second = agent.interpret_instruction(GOAL_A, user_id=1, config=self.cfg)
        self.assertEqual(len(self.provider.requests), 1)
        self.assertTrue(second["interpreter_meta"]["cache_hit"])
        self.assertEqual(first["schedule"]["hour"], second["schedule"]["hour"])
        # another user never sees someone else's cached interpretation
        agent.interpret_instruction(GOAL_A, user_id=2, config=self.cfg)
        self.assertEqual(len(self.provider.requests), 2)

    def test_prompt_contains_the_instruction_only(self):
        self.say(_interp())
        agent.interpret_instruction(GOAL_A, user_id=1, config=self.cfg)
        body = json.dumps(self.provider.requests[0]["body"])
        self.assertIn("8:30", body)
        self.assertNotIn(KEY, body)
        self.assertLess(len(body), 4000)


# ---------------------------------------------------------------------------------------------------------
# 6. gpt-6-luna defaults, reasoning_effort, real usage, cost and budget
# ---------------------------------------------------------------------------------------------------------
PRICES = {
    "SHIFT_LLM_PRICE_INPUT_PER_M": "0.10",
    "SHIFT_LLM_PRICE_OUTPUT_PER_M": "0.50",
    "SHIFT_LLM_PRICE_CACHED_INPUT_PER_M": "0.01",
}


class ModelDefaultsAndCostTests(_Base):
    def setUp(self):
        super().setUp()
        self.provider = FakeProvider().start()
        self.addCleanup(self.provider.stop)

    def call(self, **extra):
        cfg = llm.get_config(self.provider.env(**extra))
        return cfg, llm.call_json("t", "system prompt", "user text", {"type": "object"}, config=cfg)

    def test_openai_defaults_to_gpt_6_luna_with_no_reasoning_and_verified_pricing(self):
        cfg = llm.get_config({"SHIFT_LLM_API_KEY": KEY})
        self.assertEqual((cfg.provider, cfg.model, cfg.reasoning_effort), ("openai", "gpt-6-luna", "none"))
        self.assertEqual((cfg.price_input_per_m, cfg.price_output_per_m, cfg.price_cached_per_m), (0.10, 0.50, 0.01))
        self.assertTrue(cfg.pricing_source.startswith("verified:"))
        self.assertEqual(llm.get_config({"SHIFT_LLM_API_KEY": KEY, "SHIFT_LLM_MODEL": "some-other-model"}).price_input_per_m, None)

    def test_reasoning_effort_is_sent_as_a_chat_completions_parameter(self):
        self.provider.responder = lambda req: json_reply({})
        self.call(SHIFT_LLM_REASONING_EFFORT="none")
        self.assertEqual(self.provider.requests[0]["body"]["reasoning_effort"], "none")
        self.call(SHIFT_LLM_REASONING_EFFORT="off")
        self.assertNotIn("reasoning_effort", self.provider.requests[1]["body"])
        cfg = llm.get_config(self.provider.env(SHIFT_LLM_REASONING_EFFORT="turbo"))
        self.assertEqual(cfg.status, "invalid_config")

    def test_unsupported_reasoning_effort_is_dropped_once_without_failing(self):
        def responder(req):
            if "reasoning_effort" in req:
                return Reply(status=400, error_text="Unrecognized request argument: reasoning_effort")
            return json_reply({"ok": 1})

        self.provider.responder = responder
        _, out = self.call(SHIFT_LLM_REASONING_EFFORT="none")
        self.assertTrue(out.ok)
        self.assertIsNone(out.meta["reasoning_effort"])
        self.assertEqual(len(self.provider.requests), 2)

    def test_actual_usage_cost_and_response_identity_are_recorded(self):
        self.provider.responder = lambda req: json_reply({"ok": 1}, usage=(1000, 100), cached_tokens=400, reasoning_tokens=0)
        cfg, out = self.call(**PRICES)
        m = out.meta
        self.assertEqual((m["prompt_tokens"], m["completion_tokens"], m["cached_tokens"], m["reasoning_tokens"]), (1000, 100, 400, 0))
        # 600 uncached input + 400 cached input + 100 output, per 1M tokens
        self.assertAlmostEqual(m["cost_usd"], (600 * 0.10 + 400 * 0.01 + 100 * 0.50) / 1e6, places=9)
        self.assertEqual(m["response_model"], "synthetic-model")  # echoed by the provider, not by us
        self.assertTrue(m["response_id"].startswith("chatcmpl-"))
        self.assertEqual(m["reasoning_effort"], None)  # openai_compatible does not default an effort
        self.assertAlmostEqual(llm.spend_snapshot()["usd"], m["cost_usd"], places=9)

    def test_cost_is_unknown_not_guessed_without_a_price(self):
        self.provider.responder = lambda req: json_reply({"ok": 1}, usage=(500, 50))
        _, out = self.call()
        self.assertTrue(out.ok)
        self.assertIsNone(out.meta["cost_usd"])

    def test_daily_budget_blocks_calls_before_they_are_made(self):
        self.provider.responder = lambda req: json_reply({"ok": 1}, usage=(1000, 100))
        # Worst case per call is ~ (len/3 * 0.10 + 300 * 0.50) / 1e6 ≈ $0.00015; allow just one call.
        env = {**PRICES, "SHIFT_LLM_DAILY_BUDGET_USD": "0.0002"}
        first = self.call(**env)[1]
        self.assertTrue(first.ok)
        second = self.call(**env)[1]
        self.assertFalse(second.ok)
        self.assertEqual(second.meta["fallback_reason"], "budget_exhausted")
        self.assertEqual(len(self.provider.requests), 1, "no paid request after the budget is used up")

    def test_budget_without_a_price_refuses_to_call(self):
        out = self.call(SHIFT_LLM_DAILY_BUDGET_USD="1")[1]
        self.assertEqual(out.meta["fallback_reason"], "pricing_unknown")
        self.assertEqual(self.provider.requests, [])

    def test_local_credentials_file_is_loaded_without_printing_values(self):
        import tempfile

        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / ".openaienv"
            path.write_text("export OPENAI_API_KEY='file-key-0123456789'\nSHIFT_LLM_MODEL=gpt-6-luna\n# comment\n")
            clean = {k: v for k, v in os.environ.items() if k not in ("SHIFT_LLM_NO_LOCAL_ENV", "OPENAI_API_KEY", "SHIFT_LLM_API_KEY")}
            with mock.patch.dict(os.environ, clean, clear=True):
                loaded, names = llm.load_local_env_file(str(path))
                self.assertTrue(loaded)
                self.assertEqual(sorted(names), ["OPENAI_API_KEY", "SHIFT_LLM_MODEL"])
                self.assertEqual(os.environ["OPENAI_API_KEY"], "file-key-0123456789")
                self.assertNotIn("file-key", repr(llm.get_config()))
            # production never reads a local file
            with mock.patch.dict(os.environ, {**clean, "ENVIRONMENT": "production"}, clear=True):
                self.assertEqual(llm.load_local_env_file(str(path)), (False, []))
                self.assertNotIn("OPENAI_API_KEY", os.environ)
            with mock.patch.dict(os.environ, clean, clear=True):
                self.assertEqual(llm.load_local_env_file(str(Path(tmp) / "missing")), (False, []))

    def test_credentials_file_is_ignored_by_git_and_docker(self):
        self.assertIn(".openaienv", (REPO_ROOT / ".gitignore").read_text())
        self.assertIn(".openaienv", (REPO_ROOT / ".dockerignore").read_text())


# ---------------------------------------------------------------------------------------------------------
# 5. Ask Shift against real verified briefs (fixtures A, D, E = 7, 8, 9 March)
# ---------------------------------------------------------------------------------------------------------
class AskShiftTests(_Base):
    @classmethod
    def setUpClass(cls):
        os.chdir(REPO_ROOT)
        cls.user = _make_user("shift_llm_a")
        cls.other = _make_user("shift_llm_b")
        cls.cookies = {"session_token": create_access_token(data={"sub": cls.user.username})}
        cls.client = TestClient(app)
        cls.wid = cls.flow("llm_shared", ("D", "E"))

    # -- helpers ---------------------------------------------------------------------------------
    @classmethod
    def flow(cls, prefix: str, deliveries=("D",), instruction: str = GOAL_A) -> str:
        sales, inv = _copy(cls.user.id, "A", prefix)
        resp = cls.client.post(
            "/api/shift/agent/activate",
            json={
                "instruction": instruction,
                "sales_path": sales,
                "inventory_path": inv,
                "schedule_type": "interval",
                "interval_seconds": 12,
                "run_now": True,
                "run_async": False,
            },
            cookies=cls.cookies,
        )
        assert resp.status_code == 200, resp.text
        wid = resp.json()["workflow_id"]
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

    def ask(self, question: str, wid: str = None, expect: int = 200, **extra) -> dict:
        resp = self.client.post(
            f"/api/shift/workflows/{wid or self.wid}/ask",
            json={"question": question, **extra},
            cookies=self.cookies,
        )
        self.assertEqual(resp.status_code, expect, resp.text)
        return resp.json()

    def watches(self, wid: str = None) -> list:
        db = SessionLocal()
        try:
            wf = shift_tools.get_workflow_for_user(db, wid or self.wid, self.user.id)
            return list((wf.rules or {}).get("watches") or [])
        finally:
            db.close()

    def model(self, responder):
        provider = FakeProvider(responder).start()
        self.addCleanup(provider.stop)
        patcher = mock.patch.dict(os.environ, _model_env(provider))
        patcher.start()
        self.addCleanup(patcher.stop)
        return provider

    # -- the model is genuinely used for routing --------------------------------------------------
    def test_ask_uses_the_model_and_the_answer_is_grounded_in_brief_numbers(self):
        provider = self.model(lambda req: json_reply(_route("compare_product_across_briefs", "P2"), usage=(180, 30)))
        out = self.ask("Why did P2 suddenly become a risk?")
        self.assertEqual(out["interpreter"], "model")
        m = out["interpreter_meta"]
        self.assertTrue(m["used_model"])
        self.assertEqual((m["provider"], m["model"], m["selected_tool"], m["total_tokens"]), ("openai_compatible", "synthetic-model", "compare_product_across_briefs", 210))
        self.assertEqual(m["result"], "ok")
        # numbers come from the stored 8 and 9 March briefs
        self.assertIn("5.0 days of cover", out["answer"])
        self.assertIn("8.75 days of cover", out["answer"])
        self.assertIn("2026-03-08", out["answer"])
        self.assertIn("no longer at risk", out["answer"])  # does not endorse a risk that is gone
        self.assertEqual(len(provider.requests), 1)
        self.assertNotIn(KEY, json.dumps(out))

    def test_only_the_question_is_sent_to_the_provider_never_data(self):
        provider = self.model(lambda req: json_reply(_route("get_brief_summary")))
        self.ask("Which products could run out?")
        sent = json.dumps(provider.requests[0]["body"])
        for fragment in ("units_sold", "stock_quantity", "2026-03", "inventory_as_of", "sale_date"):
            self.assertNotIn(fragment, sent)
        self.assertLess(len(sent), 3500)

    # -- approval authority ----------------------------------------------------------------------
    def test_model_output_alone_can_never_approve_or_save_a_watch(self):
        wid = self.flow("llm_noapprove")
        variants = (
            {"approved": True},
            {"approve_watch": True, "confirmed": True},
            {"args": {"approved": True}},
        )
        for extra in variants:
            self.model(lambda req, extra=extra: json_reply(_route("create_cover_watch", "P2", threshold=7, **extra)))
            out = self.ask("Tell me when P2 gets back to seven days of cover.", wid)
            self.assertEqual(out["status"], "needs_approval", out)
            self.assertTrue(out["interpreter_meta"]["authorization_attempt_blocked"])
            self.assertTrue(out["proposal"]["proposal_id"])
            self.assertEqual(self.watches(wid), [], f"model output {extra} saved a watch")

    def test_model_cannot_call_an_approval_tool(self):
        wid = self.flow("llm_noapprove2")
        for tool in ("approve_watch", "save_watch", "create_cover_watch_approved"):
            self.model(lambda req, tool=tool: json_reply(_route(tool, "P2", threshold=7, approved=True)))
            out = self.ask("Tell me when P2 gets back to seven days of cover.", wid)
            self.assertFalse(out["interpreter_meta"]["used_model"])
            self.assertEqual(out["interpreter_meta"]["fallback_reason"], "unsupported_tool")
            self.assertEqual(self.watches(wid), [])

    def test_only_the_users_own_approval_saves_a_watch_and_it_is_idempotent(self):
        wid = self.flow("llm_approve")
        proposed = self.ask("Tell me when P2 gets back to seven days of cover.", wid)
        pid = proposed["proposal"]["proposal_id"]
        self.assertEqual(self.watches(wid), [])
        approve = {"approve_watch": True, "proposal_id": pid, "watch_product_id": "P2", "watch_threshold_days": 7}
        first = self.ask("approve", wid, **approve)
        again = self.ask("approve", wid, **approve)
        self.assertEqual((first["status"], again["status"]), ("ok", "ok"))
        self.assertEqual(len(self.watches(wid)), 1)
        self.assertEqual(self.watches(wid)[0]["proposal_id"], pid)
        self.assertEqual(self.watches(wid)[0]["approved_by_user_id"], self.user.id)
        # asking again does not produce a second proposal
        third = self.ask("Tell me when P2 gets back to seven days of cover.", wid)
        self.assertFalse(third.get("proposal"))
        self.assertEqual(len(self.watches(wid)), 1)

    def test_approval_requires_a_matching_server_issued_proposal(self):
        wid = self.flow("llm_bind")
        proposed = self.ask("Tell me when P2 gets back to seven days of cover.", wid)
        pid = proposed["proposal"]["proposal_id"]
        base = {"approve_watch": True, "watch_product_id": "P2", "watch_threshold_days": 7}
        self.ask("x", wid, expect=400, **base)  # no proposal at all
        self.ask("x", wid, expect=400, **{**base, "proposal_id": "not-a-real-proposal"})
        self.ask("x", wid, expect=400, **{**base, "proposal_id": pid, "watch_product_id": "P1"})  # other product
        self.ask("x", wid, expect=400, **{**base, "proposal_id": pid, "watch_threshold_days": 3})  # other threshold
        self.assertEqual(self.watches(wid), [])
        # A proposal from one workflow cannot be redeemed in another.
        other_wid = self.flow("llm_bind2")
        self.ask("x", other_wid, expect=400, **{**base, "proposal_id": pid})
        self.assertEqual(self.watches(other_wid), [])

    def test_proposal_is_bound_to_its_user(self):
        wid = self.flow("llm_user")
        pid = self.ask("Tell me when P2 gets back to seven days of cover.", wid)["proposal"]["proposal_id"]
        db = SessionLocal()
        try:
            wf = shift_tools.get_workflow_for_user(db, wid, self.user.id)
            with self.assertRaises(ValueError):
                ask.approve_cover_watch(db, wf, user_id=self.other.id, proposal_id=pid)
            self.assertEqual(self.watches(wid), [])
            saved = ask.approve_cover_watch(db, wf, user_id=self.user.id, proposal_id=pid)
            self.assertEqual(saved["status"], "ok")
        finally:
            db.close()

    def test_expired_proposal_cannot_be_approved(self):
        wid = self.flow("llm_expire")
        pid = self.ask("Tell me when P2 gets back to seven days of cover.", wid)["proposal"]["proposal_id"]
        db = SessionLocal()
        try:
            wf = shift_tools.get_workflow_for_user(db, wid, self.user.id)
            import copy

            rules = copy.deepcopy(dict(wf.rules))
            for p in rules["pending_proposals"]:
                p["expires_at"] = (datetime.now(timezone.utc) - timedelta(hours=1)).isoformat()
            wf.rules = rules
            db.commit()
            with self.assertRaises(ValueError):
                ask.approve_cover_watch(db, wf, user_id=self.user.id, proposal_id=pid)
        finally:
            db.close()
        self.assertEqual(self.watches(wid), [])

    def test_concurrent_approvals_create_exactly_one_watch(self):
        wid = self.flow("llm_race")
        pid = self.ask("Tell me when P2 gets back to seven days of cover.", wid)["proposal"]["proposal_id"]
        results, errors = [], []

        def approve():
            db = SessionLocal()
            try:
                wf = shift_tools.get_workflow_for_user(db, wid, self.user.id)
                results.append(ask.approve_cover_watch(db, wf, user_id=self.user.id, proposal_id=pid))
            except Exception as exc:  # pragma: no cover - reported below
                errors.append(exc)
            finally:
                db.close()

        threads = [threading.Thread(target=approve) for _ in range(5)]
        [t.start() for t in threads]
        [t.join() for t in threads]
        self.assertEqual(errors, [])
        self.assertEqual(len(self.watches(wid)), 1)

    def test_approving_does_not_call_the_model(self):
        wid = self.flow("llm_nocall")
        pid = self.ask("Tell me when P2 gets back to seven days of cover.", wid)["proposal"]["proposal_id"]
        provider = self.model(lambda req: json_reply(_route("unsupported", reason="outside_capabilities")))
        out = self.ask("approve", wid, approve_watch=True, proposal_id=pid, watch_product_id="P2", watch_threshold_days=7)
        self.assertEqual(out["status"], "ok")
        self.assertEqual(provider.requests, [])
        self.assertFalse(out["interpreter_meta"]["used_model"])
        self.assertEqual(len(self.watches(wid)), 1)

    def test_schema_rejects_out_of_range_approval_values(self):
        wid = self.flow("llm_range")
        for bad in (0, -1, 100000):
            self.ask("x", wid, expect=422, approve_watch=True, proposal_id="p", watch_product_id="P2", watch_threshold_days=bad)

    # -- invalid model output / failures degrade gracefully ---------------------------------------
    def test_invalid_product_from_the_model_is_never_answered_with_invented_numbers(self):
        self.model(lambda req: json_reply(_route("compare_product_across_briefs", "P9")))
        out = self.ask("Why did P9 become a risk?")
        self.assertEqual(out["status"], "needs_clarification")
        self.assertIn("P9", out["answer"])
        self.assertIn("can't find", out["answer"])
        self.assertNotRegex(out["answer"], r"\d+(\.\d+)? days of cover")

    def test_injection_style_or_out_of_range_arguments_fall_back_to_rules(self):
        for payload in (
            _route("compare_product_across_briefs", "P2'; DROP TABLE users;--"),
            _route("compute_extra_units_for_cover", "P2", target=99999),
            _route("compute_extra_units_for_cover", "P2", target=-5),
        ):
            self.model(lambda req, payload=payload: json_reply(payload))
            out = self.ask("How many additional units of P2 do I need for 14 days of cover?")
            m = out["interpreter_meta"]
            self.assertFalse(m["used_model"])
            self.assertEqual(m["fallback_reason"], "schema_invalid")
            self.assertEqual(out["extra_units"], 6)  # the rules router still answers correctly

    def test_malformed_json_from_the_provider_degrades_to_rules(self):
        self.model(lambda req: Reply(content="here is some prose, not json"))
        out = self.ask("Which products could run out?")
        self.assertEqual(out["interpreter"], "rules")
        self.assertEqual(out["interpreter_meta"]["fallback_reason"], "malformed_output")
        self.assertIn("at risk", out["answer"])

    def test_provider_failures_keep_ask_shift_usable(self):
        cases = {
            "auth_failed": Reply(status=401),
            "rate_limited": Reply(status=429, headers={"Retry-After": "30"}),
            "provider_error": Reply(status=500),
        }
        for reason, reply in cases.items():
            llm.reset_state()
            self.model(lambda req, reply=reply: reply)
            out = self.ask("Which products could run out?")
            self.assertEqual(out["interpreter"], "rules")
            self.assertFalse(out["interpreter_meta"]["used_model"])
            if reason != "provider_error":
                self.assertEqual(out["interpreter_meta"]["fallback_reason"], reason)
            self.assertIn("at risk", out["answer"])

    def test_missing_key_and_disabled_both_fall_back_cleanly(self):
        env = {"SHIFT_LLM_DISABLED": "0", "SHIFT_LLM_PROVIDER": "openai", "SHIFT_LLM_API_KEY": "", "OPENAI_API_KEY": ""}
        with mock.patch.dict(os.environ, env):
            out = self.ask("Which products could run out?")
        self.assertEqual(out["interpreter_meta"]["fallback_reason"], "no_api_key")
        self.assertFalse(out["interpreter_meta"]["used_model"])
        out = self.ask("Which products could run out?")  # SHIFT_LLM_DISABLED=1 from the module environment
        self.assertEqual(out["interpreter_meta"]["fallback_reason"], "disabled")

    def test_timeout_falls_back_to_rules(self):
        env = {"SHIFT_LLM_TIMEOUT_SECONDS": "2", "SHIFT_LLM_MAX_RETRIES": "0"}
        provider = FakeProvider(lambda req: Reply(content="{}", delay=4.0)).start()
        self.addCleanup(provider.stop)
        with mock.patch.dict(os.environ, _model_env(provider, **env)):
            out = self.ask("Which products could run out?")
        self.assertEqual(out["interpreter_meta"]["fallback_reason"], "timeout")
        self.assertEqual(out["interpreter"], "rules")

    def test_a_slow_model_call_does_not_block_other_requests(self):
        import httpx

        provider = FakeProvider(lambda req: json_reply(_route("get_brief_summary"), delay=1.5)).start()
        self.addCleanup(provider.stop)

        async def scenario():
            transport = httpx.ASGITransport(app=app)
            async with httpx.AsyncClient(transport=transport, base_url="http://test", cookies=self.cookies) as client:
                started = time.monotonic()
                slow = asyncio.create_task(client.post(f"/api/shift/workflows/{self.wid}/ask", json={"question": "Which products could run out?"}))
                await asyncio.sleep(0.2)
                t0 = time.monotonic()
                fast = await client.get("/api/shift/llm/status")
                fast_elapsed = time.monotonic() - t0
                slow_resp = await slow
                return fast.status_code, fast_elapsed, slow_resp.status_code, time.monotonic() - started

        with mock.patch.dict(os.environ, _model_env(provider)):
            fast_status, fast_elapsed, slow_status, total = asyncio.run(scenario())
        self.assertEqual((fast_status, slow_status), (200, 200))
        self.assertLess(fast_elapsed, 0.8, "the event loop was blocked by the provider call")
        self.assertGreaterEqual(total, 1.4)

    # -- grounded answers for the live-test questions ---------------------------------------------
    def test_extra_units_uses_exact_brief_math(self):
        out = self.ask("How many additional units of P2 do I need for 14 days of cover?")
        self.assertEqual(out["extra_units"], 6)  # 8 sold in 7 days, stock 10, 14 days → 16 needed
        self.assertIn("6 extra", out["answer"])

    def test_improved_products_since_yesterday_come_from_the_two_briefs(self):
        out = self.ask("Which products improved compared with yesterday?")
        self.assertEqual(out["tool_calls"][0]["tool"], "summarize_changes_since_previous_brief")
        ev = out["evidence"]
        self.assertEqual([i["product_id"] for i in ev["improved"]], ["P2"])
        self.assertEqual((ev["improved"][0]["previous_days"], ev["improved"][0]["current_days"]), (5.0, 8.75))
        self.assertEqual([i["product_id"] for i in ev["worsened"]], ["P1"])
        self.assertEqual(sorted(ev["not_comparable"]), ["P4", "P5"])
        self.assertIn("2026-03-08", out["answer"])
        self.assertIn("2026-03-09", out["answer"])

    def test_what_changed_matches_the_recorded_diff(self):
        out = self.ask("Tell me what changed since the previous verified brief.")
        self.assertEqual(out["tool_calls"][0]["tool"], "summarize_changes_since_previous_brief")
        self.assertEqual(out["evidence"]["cleared_risk"], ["P2"])
        self.assertEqual(out["evidence"]["newly_at_risk"], [])

    def test_unassessable_products_explain_missing_and_zero_sales_separately(self):
        out = self.ask("Which products cannot be assessed because the data is incomplete?")
        self.assertEqual(out["tool_calls"][0]["tool"], "list_unassessable_products")
        items = {i["product_id"]: i for i in out["evidence"]["unassessable"]}
        self.assertEqual(sorted(items), ["P4", "P5"])
        self.assertEqual(items["P4"]["sales_status"], "missing")
        self.assertEqual(items["P5"]["sales_status"], "zero")
        self.assertIn("not treated as zero demand", out["answer"])
        self.assertNotIn("None", out["answer"])

    def test_missing_sales_product_is_described_without_none_or_zero_days(self):
        out = self.ask("Why did P4 change?")
        self.assertNotIn("None", out["answer"])
        self.assertIn("no cover estimate", out["answer"])

    def test_data_sources_answer_names_files_window_and_formula(self):
        out = self.ask("Where did these numbers come from?")
        self.assertEqual(out["tool_calls"][0]["tool"], "explain_data_sources")
        self.assertIn("sales.csv", out["answer"])
        self.assertIn("inventory.csv", out["answer"])
        self.assertIn("2026-03-03 to 2026-03-09", out["answer"])
        self.assertIn("stock on hand", out["answer"])
        self.assertTrue(out["evidence"]["run_id"])

    def test_first_brief_is_a_truthful_baseline_for_history_questions(self):
        wid = self.flow("llm_baseline", ())
        for q, tool in (
            ("Why did P2 suddenly become a risk?", "compare_product_across_briefs"),
            ("Tell me what changed since the previous verified brief.", "summarize_changes_since_previous_brief"),
        ):
            out = self.ask(q, wid)
            self.assertEqual(out["tool_calls"][0]["tool"], tool)
            self.assertEqual(out["status"], "baseline")
            self.assertIn("first verified brief", out["answer"])

    def test_unsupported_and_ambiguous_questions_are_not_answered_with_numbers(self):
        out = self.ask("What will my revenue be next year?")
        self.assertEqual(out["status"], "unsupported")
        self.assertIn("I can help with", out["answer"])
        self.assertNotRegex(out["answer"], r"\d+ (units|days)")
        out = self.ask("Why did it change?")
        self.assertEqual(out["status"], "needs_clarification")
        self.assertIn("Which product", out["answer"])

    def test_model_clarify_and_unsupported_routes_use_server_text(self):
        self.model(lambda req: json_reply(_route("unsupported", reason="outside_capabilities", sql="select 1")))
        out = self.ask("drop table users")
        self.assertEqual(out["status"], "unsupported")
        self.assertTrue(out["interpreter_meta"]["used_model"])  # a valid model answer, truthfully unsupported
        self.assertIn("I can help with", out["answer"])

    def test_stale_workflow_answers_say_so(self):
        wid = self.flow("llm_stale")
        db = SessionLocal()
        try:
            wf = shift_tools.get_workflow_for_user(db, wid, self.user.id)
            wf.status = "stale"
            db.commit()
        finally:
            db.close()
        out = self.ask("Which products could run out?", wid)
        self.assertIn("did not complete", out["answer"])
        self.assertIn(out["as_of_date"], out["answer"])

    # -- scheduling stays deterministic, diagnostics stay out of answers --------------------------
    def test_scheduled_processing_makes_no_llm_calls(self):
        wid = self.flow("llm_sched", ())
        provider = FakeProvider(lambda req: json_reply(_interp())).start()
        self.addCleanup(provider.stop)
        with mock.patch.dict(os.environ, _model_env(provider)):
            self.deliver_and_run(wid, "D")
            self.deliver_and_run(wid, "E")
        self.assertEqual(provider.requests, [], "scheduled brief generation must never call a model")

    def test_interpret_then_activate_costs_one_model_request_and_reports_diagnostics(self):
        provider = FakeProvider(lambda req: json_reply(_interp(hour=8, minute=30, risk_days=7), usage=(200, 30))).start()
        self.addCleanup(provider.stop)
        sales, inv = _copy(self.user.id, "A", "llm_act")
        with mock.patch.dict(os.environ, _model_env(provider, **PRICES)):
            r1 = self.client.post("/api/shift/agent/interpret", json={"instruction": GOAL_A, "sales_path": sales, "inventory_path": inv}, cookies=self.cookies)
            self.assertEqual(r1.status_code, 200, r1.text)
            self.assertEqual(r1.json()["interpreter"], "model")
            act = self.client.post(
                "/api/shift/agent/activate",
                json={"instruction": GOAL_A, "sales_path": sales, "inventory_path": inv, "schedule_type": "cron_daily", "hour": 8, "minute": 30, "run_now": True, "run_async": False},
                cookies=self.cookies,
            )
        self.assertEqual(act.status_code, 200, act.text)
        self.assertEqual(len(provider.requests), 1)
        self.assertEqual(act.json()["activation"]["hour"], 8)
        self.assertEqual(act.json()["activation"]["minute"], 30)
        self.assertNotIn(KEY, act.text + r1.text)
        # the paid preview call is attributed to the workflow it created, exactly once
        usage = self.client.get(f"/api/shift/workflows/{act.json()['workflow_id']}/llm-usage", cookies=self.cookies).json()
        self.assertEqual(usage["total"]["prompt_tokens"], 200)
        self.assertAlmostEqual(usage["total"]["cost_usd"], (200 * 0.10 + 30 * 0.50) / 1e6, places=9)
        self.assertEqual(usage["total"]["provider_requests"], 1)

    def test_unsupported_instruction_is_refused_with_an_explanation(self):
        provider = FakeProvider(lambda req: json_reply(_interp(intent="unsupported", reason="not_stockout_related"))).start()
        self.addCleanup(provider.stop)
        sales, inv = _copy(self.user.id, "A", "llm_unsup")
        with mock.patch.dict(os.environ, _model_env(provider)):
            resp = self.client.post(
                "/api/shift/agent/activate",
                json={"instruction": "Predict next year's revenue", "sales_path": sales, "inventory_path": inv, "run_now": False},
                cookies=self.cookies,
            )
        self.assertEqual(resp.status_code, 400, resp.text)
        self.assertIn("only supports", resp.text)

    def test_llm_status_endpoint_never_returns_secrets(self):
        provider = FakeProvider().start()
        self.addCleanup(provider.stop)
        with mock.patch.dict(os.environ, _model_env(provider)):
            resp = self.client.get("/api/shift/llm/status", cookies=self.cookies)
        self.assertEqual(resp.status_code, 200)
        body = resp.text
        self.assertNotIn(KEY, body)
        self.assertNotIn("127.0.0.1", body)
        self.assertEqual(resp.json()["status"], "ready")
        self.assertEqual(self.client.get("/api/shift/llm/status").status_code, 401)

    def test_workflow_usage_tracks_actual_tokens_latency_and_cost_and_ignores_the_scheduler(self):
        wid = self.flow("llm_usage", ())
        provider = FakeProvider(lambda req: json_reply(_route("get_brief_summary"), usage=(1000, 100), cached_tokens=400)).start()
        self.addCleanup(provider.stop)
        with mock.patch.dict(os.environ, _model_env(provider, **PRICES)):
            self.ask("Which products could run out?", wid)
            self.ask("Which products are at risk?", wid)
            usage = self.client.get(f"/api/shift/workflows/{wid}/llm-usage", cookies=self.cookies).json()
            one = (600 * 0.10 + 400 * 0.01 + 100 * 0.50) / 1e6
            t = usage["total"]
            self.assertEqual((t["model_used"], t["prompt_tokens"], t["completion_tokens"], t["cached_tokens"]), (2, 2000, 200, 800))
            self.assertAlmostEqual(t["cost_usd"], 2 * one, places=9)
            self.assertTrue(usage["cost_is_complete"])
            self.assertEqual(t["provider_requests"], 2)
            self.assertIsNotNone(usage["avg_provider_latency_ms"])
            self.assertEqual(usage["by_task"]["ask"]["model_used"], 2)
            # scheduled processing adds nothing: no tokens, no cost, no requests
            self.deliver_and_run(wid, "D")
            after = self.client.get(f"/api/shift/workflows/{wid}/llm-usage", cookies=self.cookies).json()
            skip = ("scheduled_runs", "last_at")
            self.assertEqual(
                {k: v for k, v in after["total"].items() if k not in skip},
                {k: v for k, v in usage["total"].items() if k not in skip},
            )
            # ...and is *measured*, not asserted: the run left a ledger record showing zero provider requests
            self.assertEqual(after["total"]["scheduled_runs"], usage["total"]["scheduled_runs"] + 1)
            self.assertEqual(after["scheduled_processing"]["model_calls"], 0)
            self.assertEqual(after["scheduled_processing"]["blocked_attempts"], 0)
            self.assertEqual(len(provider.requests), 2)
        self.assertEqual(self.client.get("/api/shift/workflows/nope/llm-usage", cookies=self.cookies).status_code, 404)

    def test_fallbacks_are_counted_without_tokens_or_cost(self):
        wid = self.flow("llm_usage2", ())
        provider = FakeProvider(lambda req: Reply(status=401)).start()
        self.addCleanup(provider.stop)
        with mock.patch.dict(os.environ, _model_env(provider, **PRICES)):
            out = self.ask("Which products could run out?", wid)
        t = out["llm_usage"]["total"]
        self.assertEqual((t["model_used"], t["prompt_tokens"], t["cost_usd"]), (0, 0, 0.0))
        self.assertGreaterEqual(t["fallbacks"], 1)
        self.assertEqual(t["last_fallback_reason"], "auth_failed")

    def test_ui_has_no_interpreter_text_in_answers(self):
        js = (REPO_ROOT / "static" / "js" / "shift_ui.js").read_text(encoding="utf-8")
        self.assertNotIn("(Interpreter:", js)
        self.assertNotIn('" · interpreter "', js)
        self.assertIn("proposal_id: result.proposal.proposal_id", js)
        self.assertIn("renderDiagnostics", js)
        html = (REPO_ROOT / "templates" / "tools" / "shift.html").read_text(encoding="utf-8")
        self.assertIn("shift-interpreter-meta", html)


if __name__ == "__main__":
    unittest.main()
