import unittest

from voice_service.tts import greeting_text, get_tts_status


class DishaGreetingTests(unittest.TestCase):
    def test_greeting_english(self):
        text = greeting_text("Aditya Padhi", "en")
        self.assertIn("Hello Aditya", text)
        self.assertIn("Disha", text)
        self.assertIn("DataKru", text)

    def test_greeting_hindi(self):
        text = greeting_text("Aditya", "hi")
        self.assertIn("Namaste Aditya", text)
        self.assertIn("Disha", text)

    def test_tts_not_configured_without_key(self):
        status = get_tts_status()
        self.assertIn(status["status"], ("not_configured", "disabled", "sarvam", "static"))


if __name__ == "__main__":
    unittest.main()
