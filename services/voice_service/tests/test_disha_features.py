"""Pytest coverage for every shipped Disha 1.1 feature (rules engine)."""
import asyncio
from unittest.mock import AsyncMock, patch

import pytest

from voice_service.catalog import (
    INTENT_CATALOG,
    extract_entities,
    help_message,
    plan_message,
    summarize_job,
    wants_latest_file,
)
from voice_service.chat_provider import provider_name
from voice_service.orchestrator import (
    execute_parsed_command,
    has_session_cookie,
    parse_command,
    process_transcript,
)
from voice_service.schemas import ParsedVoiceCommand, PlanStep, VoiceIntent
from voice_service import session_store

CONFIRM_INTENTS = {
    VoiceIntent.RUN_QUALITY,
    VoiceIntent.RUN_PIPELINE,
    VoiceIntent.EDA_SUMMARY,
    VoiceIntent.RUN_PLAN,
}
READ_INTENTS = {
    VoiceIntent.HELP,
    VoiceIntent.LIST_FILES,
    VoiceIntent.LIST_JOBS,
    VoiceIntent.GET_JOB_STATUS,
    VoiceIntent.LINEAGE_LOOKUP,
    VoiceIntent.DASHBOARD_OPEN,
}


def _run(coro):
    return asyncio.run(coro)


@pytest.mark.parametrize(
    ("text", "intent"),
    [
        ("help", VoiceIntent.HELP),
        ("what can you do", VoiceIntent.HELP),
        ("what files do I have", VoiceIntent.LIST_FILES),
        ("list my files", VoiceIntent.LIST_FILES),
        ("show my jobs", VoiceIntent.LIST_JOBS),
        ("list jobs", VoiceIntent.LIST_JOBS),
        ("status of job 11111111-1111-1111-1111-111111111111", VoiceIntent.GET_JOB_STATUS),
        ("run quality on uploads/sales.csv", VoiceIntent.RUN_QUALITY),
        ("clean my latest file", VoiceIntent.RUN_QUALITY),
        ("run pipeline for uploads/orders.csv", VoiceIntent.RUN_PIPELINE),
        ("run pipeline on my latest file", VoiceIntent.RUN_PIPELINE),
        ("show lineage for orders.csv", VoiceIntent.LINEAGE_LOOKUP),
        ("run eda on uploads/orders.csv", VoiceIntent.EDA_SUMMARY),
        ("summarize my latest file", VoiceIntent.EDA_SUMMARY),
        ("summarise my latest file", VoiceIntent.EDA_SUMMARY),
        ("mera data analyze karo", VoiceIntent.EDA_SUMMARY),
        ("give me automated analytics", VoiceIntent.EDA_SUMMARY),
        ("profile my latest file", VoiceIntent.EDA_SUMMARY),
        ("open dashboard 12", VoiceIntent.DASHBOARD_OPEN),
        ("show my dashboards", VoiceIntent.DASHBOARD_OPEN),
        ("clean my latest file then run the pipeline", VoiceIntent.RUN_PLAN),
        ("run quality then pipeline for uploads/input.csv", VoiceIntent.RUN_PLAN),
    ],
)
def test_parse_every_catalog_feature(text, intent):
    parsed = parse_command(text)
    assert parsed.intent == intent
    assert parsed.action_name == INTENT_CATALOG[intent]["action_name"]


@pytest.mark.parametrize(
    "text",
    [
        "what is the total units in my latest file?",
        "which city has a missing score?",
        "what is the weather in Mumbai",
        "who is the president",
    ],
)
def test_talk_with_data_and_chitchat_are_unknown(text):
    parsed = parse_command(text)
    assert parsed.intent == VoiceIntent.UNKNOWN
    assert parsed.action_name == ""


def test_catalog_covers_every_intent_except_unknown():
    shipped = set(VoiceIntent) - {VoiceIntent.UNKNOWN}
    assert set(INTENT_CATALOG) == shipped
    for intent, config in INTENT_CATALOG.items():
        assert config["action_name"]
        assert config["requires_confirmation"] is (intent in CONFIRM_INTENTS)


@pytest.mark.parametrize("intent", sorted(CONFIRM_INTENTS, key=lambda item: item.value))
def test_side_effect_intents_require_confirm_in_catalog(intent):
    assert INTENT_CATALOG[intent]["requires_confirmation"] is True


@pytest.mark.parametrize("intent", sorted(READ_INTENTS, key=lambda item: item.value))
def test_read_intents_do_not_require_confirm_in_catalog(intent):
    assert INTENT_CATALOG[intent]["requires_confirmation"] is False


def test_extract_entities_path_name_dashboard_job_latest():
    entities = extract_entities(
        "run quality on uploads/sales.csv and open dashboard 12 "
        "and status of job aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee for my latest file"
    )
    assert entities["file_path"] == "uploads/sales.csv"
    assert entities["file_name"] == "sales.csv"
    assert entities["dashboard_id"] == 12
    assert entities["job_id"] == "aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee"
    assert entities["use_latest"] is True


@pytest.mark.parametrize(
    "text",
    ["latest file", "most recent upload", "my file", "mera file", "mera data", "last upload"],
)
def test_latest_file_phrases(text):
    assert wants_latest_file(text) is True
    assert extract_entities(text).get("use_latest") is True


def test_help_message_english_and_hindi():
    en = help_message("en")
    hi = help_message("hi")
    assert "latest file" in en.lower()
    assert "file" in hi.lower()
    assert en != hi


def test_plan_and_job_summary_are_business_language():
    steps = [
        PlanStep(
            intent=VoiceIntent.RUN_QUALITY,
            action_name="run_quality_checks",
            entities={"file_path": "uploads/a.csv"},
        ),
        PlanStep(
            intent=VoiceIntent.RUN_PIPELINE,
            action_name="run_pipeline",
            entities={"file_path": "uploads/a.csv"},
        ),
    ]
    message = plan_message(steps)
    assert "Confirm" in message
    assert "run_quality_checks" in message
    summary = summarize_job(
        {
            "status": "succeeded",
            "job_type": "quality",
            "result_summary": {"original_rows": 10, "cleaned_rows": 8},
        }
    )
    assert "10" in summary and "8" in summary
    assert "jobs page" in summary.lower()


def test_never_invents_a_file_path():
    parsed = parse_command("clean my latest file")
    assert "file_path" not in parsed.entities
    assert parsed.entities.get("use_latest") is True


def test_help_returns_full_catalog(cookie, session_dir):
    result = _run(process_transcript("help", cookie_header=cookie, request_id="feat-help"))
    assert result.ok
    assert result.intent == VoiceIntent.HELP
    assert set(result.data["intent_catalog"]) == set(INTENT_CATALOG)


def test_list_files_calls_monolith(cookie, session_dir):
    files = [{"name": "sales.csv", "path": "uploads/user_8/sales.csv"}]
    with patch("voice_service.orchestrator.MonolithClient") as client_cls:
        client_cls.return_value.list_recent_files = AsyncMock(return_value={"files": files})
        result = _run(
            process_transcript("what files do I have", cookie_header=cookie, request_id="feat-files")
        )
    assert result.ok
    assert result.intent == VoiceIntent.LIST_FILES
    assert result.requires_confirmation is False
    assert result.data["files"] == files


def test_list_jobs_calls_monolith(cookie, session_dir):
    jobs = [{"job_id": "job-1", "status": "queued", "job_type": "quality"}]
    with patch("voice_service.orchestrator.MonolithClient") as client_cls:
        client_cls.return_value.list_jobs = AsyncMock(return_value={"jobs": jobs})
        result = _run(process_transcript("show my jobs", cookie_header=cookie, request_id="feat-jobs"))
    assert result.ok
    assert result.intent == VoiceIntent.LIST_JOBS
    assert result.requires_confirmation is False
    assert result.data["jobs"] == jobs


def test_job_status_needs_id_then_fetches(cookie, session_dir):
    missing = _run(process_transcript("job status", cookie_header=cookie, request_id="feat-status-miss"))
    assert missing.ok is False
    assert missing.error == "missing_entities"
    assert "job_id" in missing.missing_entities

    job = {
        "job_id": "aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee",
        "status": "succeeded",
        "job_type": "quality",
    }
    with patch("voice_service.orchestrator.MonolithClient") as client_cls:
        client_cls.return_value.get_job = AsyncMock(return_value=job)
        result = _run(
            process_transcript(
                "status of job aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee",
                cookie_header=cookie,
                request_id="feat-status",
            )
        )
    assert result.ok
    assert result.intent == VoiceIntent.GET_JOB_STATUS
    assert result.data["jobs"][0]["job_id"] == job["job_id"]


@pytest.mark.parametrize(
    ("text", "intent", "preview"),
    [
        ("run quality on uploads/sales.csv", VoiceIntent.RUN_QUALITY, "run_quality_checks"),
        ("run pipeline for uploads/orders.csv", VoiceIntent.RUN_PIPELINE, "run_pipeline"),
        ("run eda on uploads/orders.csv", VoiceIntent.EDA_SUMMARY, "run_auto_eda"),
        ("summarize my latest file", VoiceIntent.EDA_SUMMARY, "run_auto_eda"),
    ],
)
def test_side_effects_preview_without_running(text, intent, preview, cookie, session_dir):
    with patch(
        "voice_service.orchestrator._safe_recent_files",
        new=AsyncMock(return_value=[{"path": "uploads/user_8/sales.csv"}]),
    ):
        result = _run(process_transcript(text, cookie_header=cookie, request_id="feat-preview"))
    assert result.ok
    assert result.intent == intent
    assert result.requires_confirmation is True
    assert result.data["preview_action"] == preview


def test_confirm_creates_agent_job(cookie, session_dir):
    job = {
        "job_id": "job-1",
        "status": "succeeded",
        "job_type": "quality",
        "result_summary": {"original_rows": 10, "cleaned_rows": 8},
    }
    with patch("voice_service.orchestrator.MonolithClient") as client_cls:
        client = client_cls.return_value
        client.create_job = AsyncMock(return_value=job)
        client.get_job = AsyncMock(return_value=job)
        result = _run(
            process_transcript(
                "run quality on uploads/input.csv",
                cookie_header=cookie,
                confirm=True,
                request_id="feat-confirm",
            )
        )
    assert result.ok
    assert result.requires_confirmation is False
    assert "10" in result.message
    args = client.create_job.await_args
    assert args.args[0] == "quality"
    assert args.args[1]["file_path"] == "uploads/input.csv"


def test_multi_step_plan_confirms_once(cookie, session_dir):
    result = _run(
        process_transcript(
            "run quality then pipeline for uploads/input.csv",
            cookie_header=cookie,
            request_id="feat-plan",
        )
    )
    assert result.ok
    assert result.intent == VoiceIntent.RUN_PLAN
    assert result.requires_confirmation is True
    assert len(result.data["plan"]) == 2


def test_lineage_and_dashboard(cookie, session_dir):
    with patch("voice_service.orchestrator.MonolithClient") as client_cls:
        client = client_cls.return_value
        client.search_lineage = AsyncMock(return_value={"matches": ["orders.csv"]})
        lineage = _run(
            process_transcript(
                "show lineage for orders.csv",
                cookie_header=cookie,
                request_id="feat-lineage",
            )
        )
        client.list_dashboards = AsyncMock(return_value={"dashboards": [{"id": 12}]})
        listed = _run(
            process_transcript("show my dashboards", cookie_header=cookie, request_id="feat-dash-list")
        )
        client.get_dashboard_embed_url = AsyncMock(return_value={"id": 12, "url": "/embed/12"})
        opened = _run(
            process_transcript("open dashboard 12", cookie_header=cookie, request_id="feat-dash-open")
        )
    assert lineage.ok is True
    assert lineage.requires_confirmation is False
    assert listed.ok and listed.intent == VoiceIntent.DASHBOARD_OPEN
    assert opened.ok and opened.entities.get("dashboard_id") == 12


def test_auth_required_without_cookie(session_dir):
    result = _run(
        process_transcript("show lineage for orders.csv", cookie_header="", request_id="feat-auth")
    )
    assert result.ok is False
    assert result.error == "auth_required"


def test_session_memory_keeps_last_eight_turns(cookie, session_dir):
    for index in range(10):
        _run(process_transcript(f"help turn {index}", cookie_header=cookie, request_id=f"mem-{index}"))
    messages = session_store.recent_messages(cookie)
    assert len(messages) == 8


def test_provider_seam_defaults_and_override(monkeypatch):
    monkeypatch.delenv("BRAIN_PROVIDER", raising=False)
    monkeypatch.setenv("VOICE_BRAIN", "sarvam")
    assert provider_name() == "sarvam"
    monkeypatch.setenv("BRAIN_PROVIDER", "openai_compat")
    assert provider_name() == "openai_compat"
    monkeypatch.setenv("BRAIN_PROVIDER", "ollama")
    assert provider_name() == "ollama"


def test_has_session_cookie():
    assert has_session_cookie("session_token=abc") is True
    assert has_session_cookie("foo=bar") is False


def test_unknown_stays_soft_fail(cookie, session_dir):
    result = _run(
        process_transcript(
            "what is the total units in my latest file?",
            cookie_header=cookie,
            request_id="feat-unknown",
        )
    )
    assert result.intent == VoiceIntent.UNKNOWN
    assert result.requires_confirmation is False
    parsed = ParsedVoiceCommand(
        intent=VoiceIntent.UNKNOWN,
        raw_text="weather",
        assistant_message="I can only help with DataKru data tasks.",
    )
    clarified = _run(
        execute_parsed_command(
            parsed,
            cookie_header=cookie,
            confirm=False,
            request_id="feat-clarify",
            engine="sarvam",
        )
    )
    assert clarified.ok
    assert clarified.error is None
