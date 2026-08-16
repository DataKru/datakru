import unittest

from voice_service.asr import normalize_audio_content_type


class AudioContentTypeTests(unittest.TestCase):
    def test_normalizes_browser_webm_codec_parameter(self):
        self.assertEqual(
            normalize_audio_content_type("audio/webm;codecs=opus"),
            "audio/webm",
        )

    def test_normalizes_case_and_spacing(self):
        self.assertEqual(
            normalize_audio_content_type(" Audio/OGG ; codecs=opus "),
            "audio/ogg",
        )

    def test_preserves_missing_content_type(self):
        self.assertIsNone(normalize_audio_content_type(None))
        self.assertIsNone(normalize_audio_content_type(""))


if __name__ == "__main__":
    unittest.main()
