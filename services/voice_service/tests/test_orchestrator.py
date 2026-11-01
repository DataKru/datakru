import unittest
from unittest.mock import AsyncMock, patch

from voice_service.orchestrator import execute_parsed_command, has_session_cookie, process_transcript
from voice_service.schemas import ParsedVoiceCommand, VoiceIntent


class VoiceServiceOrchestratorTests(unittest.IsolatedAsyncioTestCase):
    async def test_help_intent_returns_catalog(self):
        result = await process_transcript(
            "help",
            cookie_header="session_token=test",
            request_id="test-help",
        )
        self.assertTrue(result.ok)
        self.assertEqual(result.intent, VoiceIntent.HELP)
        self.assertIn("intent_catalog", result.data)

    async def test_quality_requires_file_path(self):
        result = await process_transcript(
            "run quality checks",
            cookie_header="session_token=test",
            request_id="test-quality-missing",
        )
        self.assertFalse(result.ok)
        self.assertEqual(result.error, "missing_entities")
        self.assertFalse(result.requires_confirmation)

    async def test_preview_uses_action_specific_message(self):
        result = await process_transcript(
            "run pipeline for uploads/input.csv",
            cookie_header="session_token=test",
            request_id="test-pipeline-preview-msg",
        )
        self.assertTrue(result.ok)
        self.assertTrue(result.requires_confirmation)
        self.assertIn("pipeline", result.message.lower())

    async def test_pipeline_requires_confirmation(self):
        result = await process_transcript(
            "run pipeline for uploads/input.csv",
            cookie_header="session_token=test",
            request_id="test-pipeline-confirm",
        )
        self.assertTrue(result.ok)
        self.assertTrue(result.requires_confirmation)
        self.assertEqual(result.data["preview_action"], "run_pipeline")

    async def test_analytics_request_maps_to_auto_eda(self):
        result = await process_transcript(
            "give me automated analytics",
            cookie_header="session_token=test",
            request_id="test-analytics",
        )
        self.assertFalse(result.ok)
        self.assertEqual(result.intent, VoiceIntent.EDA_SUMMARY)
        self.assertEqual(result.error, "missing_entities")
        self.assertIn("file_path", result.missing_entities)
        self.assertFalse(result.requires_confirmation)

    async def test_missing_path_before_auth_for_anonymous(self):
        result = await process_transcript(
            "run quality checks",
            cookie_header="",
            request_id="test-anon-missing",
        )
        self.assertEqual(result.error, "missing_entities")
        self.assertFalse(result.requires_confirmation)

    async def test_auth_required_without_session_cookie(self):
        result = await process_transcript(
            "show lineage for orders.csv",
            cookie_header="",
            request_id="test-auth-required",
        )
        self.assertFalse(result.ok)
        self.assertEqual(result.error, "auth_required")
        self.assertFalse(result.requires_confirmation)

    async def test_sarvam_clarification_unknown_is_ok(self):
        parsed = ParsedVoiceCommand(
            intent=VoiceIntent.UNKNOWN,
            confidence=0.55,
            raw_text="what is the weather",
            normalized_text="what is the weather",
            assistant_message="I can only help with DataKru data tasks.",
        )
        result = await execute_parsed_command(
            parsed,
            cookie_header="session_token=test",
            confirm=False,
            request_id="test-clarify",
            engine="sarvam",
        )
        self.assertTrue(result.ok)
        self.assertIsNone(result.error)
        self.assertFalse(result.requires_confirmation)

    async def test_confirmed_quality_creates_agent_job(self):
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
            result = await process_transcript(
                "run quality on uploads/input.csv",
                cookie_header="session_token=test",
                confirm=True,
                request_id="test-job",
            )
        self.assertTrue(result.ok)
        self.assertFalse(result.requires_confirmation)
        self.assertIn("jobs", result.data)
        client.create_job.assert_awaited()
        args = client.create_job.await_args
        self.assertEqual(args.args[0], "quality")
        self.assertEqual(args.args[1]["file_path"], "uploads/input.csv")

    async def test_quality_then_pipeline_is_one_plan(self):
        result = await process_transcript(
            "run quality then pipeline for uploads/input.csv",
            cookie_header="session_token=test",
            request_id="test-plan",
        )
        self.assertTrue(result.ok)
        self.assertEqual(result.intent, VoiceIntent.RUN_PLAN)
        self.assertTrue(result.requires_confirmation)
        self.assertEqual(len(result.data["plan"]), 2)

    async def test_latest_file_quality_defers_path_until_files_exist(self):
        with patch(
            "voice_service.orchestrator._safe_recent_files",
            new=AsyncMock(return_value=[]),
        ):
            result = await process_transcript(
                "run quality on my latest file",
                cookie_header="session_token=test",
                request_id="test-latest",
            )
        self.assertTrue(result.ok)
        self.assertTrue(result.requires_confirmation)
        self.assertEqual(result.intent, VoiceIntent.RUN_QUALITY)

    def test_has_session_cookie(self):
        self.assertTrue(has_session_cookie("session_token=abc123"))
        self.assertFalse(has_session_cookie("foo=bar"))


if __name__ == "__main__":
    unittest.main()
