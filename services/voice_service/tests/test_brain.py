"""Unit tests for Sarvam brain planner (mocked HTTP)."""
import os
import unittest
from unittest.mock import patch

from voice_service.brain import brain_enabled, plan_with_sarvam
from voice_service.schemas import VoiceIntent


class BrainPlannerTests(unittest.TestCase):
    def test_brain_disabled_by_default(self):
        with patch.dict(os.environ, {"VOICE_BRAIN": "off"}, clear=False):
            self.assertFalse(brain_enabled())

    def test_brain_enabled_when_sarvam_and_key(self):
        with patch.dict(
            os.environ,
            {"VOICE_BRAIN": "sarvam", "SARVAM_API_KEY": "sk_test"},
            clear=False,
        ):
            self.assertTrue(brain_enabled())

    def test_plan_maps_tool_call_to_quality(self):
        fake = {
            "choices": [
                {
                    "message": {
                        "content": None,
                        "tool_calls": [
                            {
                                "id": "1",
                                "type": "function",
                                "function": {
                                    "name": "run_quality_checks",
                                    "arguments": '{"file_path": "uploads/sales.csv"}',
                                },
                            }
                        ],
                    }
                }
            ]
        }
        with patch("voice_service.brain.brain_enabled", return_value=True), patch(
            "voice_service.brain.complete_chat", return_value=fake
        ):
            parsed = plan_with_sarvam("ye CSV pe quality check chalao uploads/sales.csv", language="hi")
        self.assertIsNotNone(parsed)
        assert parsed is not None
        self.assertEqual(parsed.intent, VoiceIntent.RUN_QUALITY)
        self.assertEqual(parsed.entities.get("file_path"), "uploads/sales.csv")
        self.assertEqual(parsed.action_name, "run_quality_checks")

    def test_plan_maps_hinglish_analytics_to_eda_without_inventing_path(self):
        fake = {
            "choices": [
                {
                    "message": {
                        "content": "",
                        "tool_calls": [
                            {
                                "id": "2",
                                "type": "function",
                                "function": {
                                    "name": "run_auto_eda",
                                    "arguments": "{}",
                                },
                            }
                        ],
                    }
                }
            ]
        }
        with patch("voice_service.brain.brain_enabled", return_value=True), patch(
            "voice_service.brain.complete_chat", return_value=fake
        ):
            parsed = plan_with_sarvam("mera data analyze karo", language="hi")
        self.assertIsNotNone(parsed)
        assert parsed is not None
        self.assertEqual(parsed.intent, VoiceIntent.EDA_SUMMARY)
        self.assertNotIn("file_path", parsed.entities)
        self.assertTrue(parsed.entities.get("use_latest"))
        self.assertEqual(parsed.missing_entities, [])

    def test_plan_text_only_becomes_unknown_with_reply(self):
        fake = {
            "choices": [
                {
                    "message": {
                        "content": "Please share the file path like uploads/sales.csv.",
                        "tool_calls": [],
                    }
                }
            ]
        }
        with patch("voice_service.brain.brain_enabled", return_value=True), patch(
            "voice_service.brain.complete_chat", return_value=fake
        ):
            parsed = plan_with_sarvam("do something with my file")
        self.assertIsNotNone(parsed)
        assert parsed is not None
        self.assertEqual(parsed.intent, VoiceIntent.UNKNOWN)
        self.assertIn("uploads/sales.csv", parsed.assistant_message)

    def test_plan_maps_two_tools_to_run_plan(self):
        fake = {
            "choices": [
                {
                    "message": {
                        "content": "I will clean then run the pipeline.",
                        "tool_calls": [
                            {
                                "function": {
                                    "name": "run_quality_checks",
                                    "arguments": "{}",
                                }
                            },
                            {
                                "function": {
                                    "name": "run_pipeline",
                                    "arguments": "{}",
                                }
                            },
                        ],
                    }
                }
            ]
        }
        with patch("voice_service.brain.brain_enabled", return_value=True), patch(
            "voice_service.brain.complete_chat", return_value=fake
        ):
            parsed = plan_with_sarvam("clean my latest file then run the pipeline")
        self.assertIsNotNone(parsed)
        assert parsed is not None
        self.assertEqual(parsed.intent, VoiceIntent.RUN_PLAN)
        self.assertEqual(len(parsed.steps), 2)
        self.assertTrue(parsed.entities.get("use_latest"))

    def test_plan_returns_none_on_api_error(self):
        from voice_service.chat_provider import ChatProviderError

        with patch("voice_service.brain.brain_enabled", return_value=True), patch(
            "voice_service.brain.complete_chat",
            side_effect=ChatProviderError("boom"),
        ):
            self.assertIsNone(plan_with_sarvam("help"))


if __name__ == "__main__":
    unittest.main()
