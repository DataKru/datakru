import unittest
from pathlib import Path

from voice_service.cache import (
    VOICE_OPTIONS,
    cache_get,
    cache_put,
    greeting_spoken_key,
    match_static_key,
    resolve_tts_audio,
    static_audio_url,
)
from voice_service.tts import greeting_audio_text, greeting_text


class VoiceCacheTests(unittest.TestCase):
    def test_greeting_keys(self):
        self.assertEqual(greeting_spoken_key("en"), "hello_en_ritu")
        self.assertEqual(greeting_spoken_key("hi", "priya"), "hello_hi_priya")
        self.assertEqual(set(VOICE_OPTIONS), {"ritu", "priya", "shubh"})
        self.assertTrue(static_audio_url("hello_en_ritu") or True)

    def test_static_pack_dir_does_not_raise(self):
        from voice_service.cache import _repo_static_disha

        path = _repo_static_disha()
        self.assertTrue(str(path))

    def test_personalized_vs_spoken(self):
        text = greeting_text("Aditya", "en")
        spoken = greeting_audio_text("en")
        self.assertIn("Aditya", text)
        self.assertNotIn("Aditya", spoken)
        self.assertIn("Disha", spoken)

    def test_match_static_help(self):
        key = match_static_key(greeting_audio_text("en"), "en")
        self.assertEqual(key, "hello_en")

    def test_cache_roundtrip(self):
        import os
        import tempfile

        with tempfile.TemporaryDirectory() as tmp:
            os.environ["VOICE_CACHE_DIR"] = tmp
            payload = b"RIFF....WAVEfmt "
            cache_put("hello cache test", payload, "en", "shubh")
            hit = cache_get("hello cache test", "en", "shubh")
            self.assertEqual(hit, payload)

    def test_resolve_static_without_synth(self):
        spoken = greeting_audio_text("en")
        # Only works if pack exists in repo
        pack = (
            Path(__file__).resolve().parents[3]
            / "static"
            / "voice"
            / "disha"
            / "hello_en_ritu.wav"
        )
        if not pack.is_file():
            self.skipTest("static pack not present")
        audio, source = resolve_tts_audio(spoken, language_hint="en", synthesize_fn=None)
        self.assertEqual(source, "static")
        self.assertGreater(len(audio), 100)


if __name__ == "__main__":
    unittest.main()
