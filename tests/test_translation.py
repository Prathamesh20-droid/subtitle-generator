import unittest
from core.translation import WhisperNativeTranslator

class TestTranslation(unittest.TestCase):
    def test_whisper_native_translator(self):
        translator = WhisperNativeTranslator()
        sample_segments = [
            {"start": 0.0, "end": 1.5, "text": "Bonjour le monde"},
            {"start": 1.5, "end": 3.0, "text": "Comment allez-vous"}
        ]
        translated = translator.translate_segments(sample_segments, source_lang="fr", target_lang="en")
        self.assertEqual(translated, sample_segments)

if __name__ == "__main__":
    unittest.main()
