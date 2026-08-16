import unittest

from voice_service.orchestrator import has_session_cookie, process_transcript
from voice_service.schemas import VoiceIntent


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

    async def test_auth_required_without_session_cookie(self):
        result = await process_transcript(
            "show lineage for orders.csv",
            cookie_header="",
            request_id="test-auth-required",
        )
        self.assertFalse(result.ok)
        self.assertEqual(result.error, "auth_required")

    def test_has_session_cookie(self):
        self.assertTrue(has_session_cookie("session_token=abc123"))
        self.assertFalse(has_session_cookie("foo=bar"))


if __name__ == "__main__":
    unittest.main()
