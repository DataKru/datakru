import os
import unittest
from unittest.mock import patch

from voice_service.chat_provider import provider_name


class ChatProviderTests(unittest.TestCase):
    def test_default_provider_follows_voice_brain(self):
        with patch.dict(os.environ, {"VOICE_BRAIN": "sarvam", "BRAIN_PROVIDER": ""}, clear=False):
            os.environ.pop("BRAIN_PROVIDER", None)
            self.assertEqual(provider_name(), "sarvam")

    def test_openai_compat_override(self):
        with patch.dict(os.environ, {"BRAIN_PROVIDER": "openai_compat"}, clear=False):
            self.assertEqual(provider_name(), "openai_compat")
