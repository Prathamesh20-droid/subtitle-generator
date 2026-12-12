import os
import unittest
import tempfile
from core.subtitle import format_timestamp, SubtitleGenerator

class TestTimestampFormatting(unittest.TestCase):
    def test_zero_seconds(self):
        self.assertEqual(format_timestamp(0), "00:00:00,000")

    def test_negative_seconds_clamped(self):
        self.assertEqual(format_timestamp(-5.0), "00:00:00,000")

    def test_sub_second_precision(self):
        self.assertEqual(format_timestamp(0.123), "00:00:00,123")
        self.assertEqual(format_timestamp(0.005), "00:00:00,005")

    def test_minute_and_hour_boundaries(self):
        # 1 hr, 2 mins, 3 secs, 456 ms
        seconds = 3600 + (2 * 60) + 3 + 0.456
        self.assertEqual(format_timestamp(seconds), "01:02:03,456")

    def test_millisecond_overflow_cap(self):
        # 0.9999 seconds should not result in 1000ms in output
        res = format_timestamp(0.9999)
        self.assertEqual(res, "00:00:00,999")


class TestSubtitleGenerator(unittest.TestCase):
    def setUp(self):
        self.test_dir = tempfile.mkdtemp()
        self.output_srt = os.path.join(self.test_dir, "test.srt")

    def tearDown(self):
        if os.path.exists(self.output_srt):
            os.remove(self.output_srt)
        if os.path.exists(self.test_dir):
            os.rmdir(self.test_dir)

    def test_empty_segments(self):
        result = {"segments": []}
        out = SubtitleGenerator.create_srt(result, self.output_srt)
        self.assertEqual(out, self.output_srt)
        self.assertTrue(os.path.exists(self.output_srt))
        with open(self.output_srt, "r", encoding="utf-8") as f:
            content = f.read()
        self.assertEqual(content, "")

    def test_word_aligned_subtitles_default_constraints(self):
        aligned_result = {
            "segments": [
                {
                    "start": 0.0,
                    "end": 3.0,
                    "words": [
                        {"word": "Hello", "start": 0.0, "end": 0.4},
                        {"word": "world", "start": 0.5, "end": 0.9},
                        {"word": "this", "start": 1.0, "end": 1.3},
                        {"word": "is", "start": 1.4, "end": 1.6},
                        {"word": "a", "start": 1.7, "end": 1.8},
                        {"word": "test.", "start": 1.9, "end": 2.3},
                    ]
                }
            ]
        }
        SubtitleGenerator.create_srt(
            aligned_result,
            self.output_srt,
            max_lines=1,
            max_words_per_line=6,
            max_chars_per_line=42
        )
        with open(self.output_srt, "r", encoding="utf-8") as f:
            content = f.read().strip()

        self.assertIn("1\n00:00:00,000 --> 00:00:02,300\nHello world this is a test.", content)

    def test_word_limit_splitting(self):
        # 8 words with max_words=4 should produce 2 cues (when max_lines=1)
        words = [
            {"word": f"word{i}", "start": float(i), "end": float(i) + 0.5}
            for i in range(8)
        ]
        aligned_result = {
            "segments": [{"start": 0.0, "end": 8.0, "words": words}]
        }
        SubtitleGenerator.create_srt(
            aligned_result,
            self.output_srt,
            max_lines=1,
            max_words_per_line=4
        )
        with open(self.output_srt, "r", encoding="utf-8") as f:
            content = f.read()

        self.assertIn("1\n", content)
        self.assertIn("2\n", content)
        self.assertIn("word0 word1 word2 word3", content)
        self.assertIn("word4 word5 word6 word7", content)

    def test_multiline_support(self):
        # With max_lines=2 and max_words=3, 6 words spaced closely (e.g. 0.3s apart, total 1.8s)
        # should produce 1 cue with 2 lines: "word0 word1 word2\nword3 word4 word5"
        words = [
            {"word": f"word{i}", "start": float(i) * 0.3, "end": float(i) * 0.3 + 0.25}
            for i in range(6)
        ]
        aligned_result = {
            "segments": [{"start": 0.0, "end": 2.0, "words": words}]
        }
        SubtitleGenerator.create_srt(
            aligned_result,
            self.output_srt,
            max_lines=2,
            max_words_per_line=3
        )
        with open(self.output_srt, "r", encoding="utf-8") as f:
            content = f.read()

        # Should be a single cue with 2 lines: "word0 word1 word2\nword3 word4 word5"
        self.assertIn("word0 word1 word2\nword3 word4 word5", content)

    def test_pause_split(self):
        # Pause greater than max_pause_seconds (1.5s) should trigger a new cue
        aligned_result = {
            "segments": [
                {
                    "start": 0.0,
                    "end": 5.0,
                    "words": [
                        {"word": "First", "start": 0.0, "end": 0.5},
                        {"word": "part", "start": 0.6, "end": 1.0},
                        # 2.0s gap
                        {"word": "Second", "start": 3.0, "end": 3.5},
                        {"word": "part", "start": 3.6, "end": 4.0},
                    ]
                }
            ]
        }
        SubtitleGenerator.create_srt(
            aligned_result,
            self.output_srt,
            max_pause_seconds=1.5
        )
        with open(self.output_srt, "r", encoding="utf-8") as f:
            content = f.read()

        self.assertIn("First part", content)
        self.assertIn("Second part", content)
        self.assertIn("1\n00:00:00,000 --> 00:00:01,000", content)
        self.assertIn("2\n00:00:03,000 --> 00:00:04,000", content)

    def test_fallback_unaligned_segments(self):
        # Segments without 'words' key should fall back to proportional distribution
        unaligned_result = {
            "segments": [
                {
                    "start": 1.0,
                    "end": 3.0,
                    "text": "This is unaligned fallback speech"
                }
            ]
        }
        SubtitleGenerator.create_srt(unaligned_result, self.output_srt)
        with open(self.output_srt, "r", encoding="utf-8") as f:
            content = f.read()

        self.assertIn("This is unaligned fallback speech", content)
        self.assertIn("00:00:01,000 --> 00:00:03,000", content)


if __name__ == "__main__":
    unittest.main()
