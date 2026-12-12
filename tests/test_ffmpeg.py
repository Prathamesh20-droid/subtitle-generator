import os
import unittest
import tempfile
import subprocess
from unittest.mock import patch, MagicMock
from core.ffmpeg import FFmpegManager

class TestFFmpegManager(unittest.TestCase):
    def setUp(self):
        self.test_dir = tempfile.mkdtemp()
        self.sample_video = os.path.join(self.test_dir, "sample.mp4")
        self.sample_audio = os.path.join(self.test_dir, "sample.m4a")
        self.sample_srt = os.path.join(self.test_dir, "sample.srt")
        self.output_video = os.path.join(self.test_dir, "sample cc.mp4")

    def tearDown(self):
        for f in [self.sample_video, self.sample_audio, self.sample_srt, self.output_video]:
            if os.path.exists(f):
                try:
                    os.remove(f)
                except OSError:
                    pass
        if os.path.exists(self.test_dir):
            try:
                os.rmdir(self.test_dir)
            except OSError:
                pass

    @patch("subprocess.run")
    def test_extract_audio_command_args(self, mock_run):
        mock_run.return_value = MagicMock(returncode=0)
        res = FFmpegManager.extract_audio("input.mp4", "output.m4a")
        self.assertTrue(res)
        mock_run.assert_called_once()
        cmd = mock_run.call_args[0][0]
        self.assertEqual(cmd[0], "ffmpeg")
        self.assertIn("-vn", cmd)
        self.assertIn("-acodec", cmd)
        self.assertIn("aac", cmd)
        self.assertIn("input.mp4", cmd)
        self.assertIn("output.m4a", cmd)

    @patch("subprocess.run")
    def test_merge_subtitles_command_args(self, mock_run):
        mock_run.return_value = MagicMock(returncode=0)
        res = FFmpegManager.merge_subtitles("input.mp4", "sub.srt", "out cc.mp4")
        self.assertTrue(res)
        mock_run.assert_called_once()
        cmd = mock_run.call_args[0][0]
        self.assertEqual(cmd[0], "ffmpeg")
        self.assertIn("-c:s", cmd)
        self.assertIn("mov_text", cmd)
        self.assertIn("out cc.mp4", cmd)

    @patch("subprocess.run", side_effect=subprocess.CalledProcessError(1, "ffmpeg", stderr=b"codec error"))
    def test_extract_audio_failure_returns_false(self, mock_run):
        res = FFmpegManager.extract_audio("invalid.mp4", "output.m4a")
        self.assertFalse(res)

    @patch("subprocess.run", side_effect=subprocess.CalledProcessError(1, "ffmpeg", stderr=b"mux error"))
    def test_merge_subtitles_failure_returns_false(self, mock_run):
        res = FFmpegManager.merge_subtitles("input.mp4", "sub.srt", "out.mp4")
        self.assertFalse(res)

    def test_real_ffmpeg_execution(self):
        # Generate a real minimal 1-second video with lavfi sine audio + testsrc
        gen_cmd = [
            "ffmpeg", "-y",
            "-f", "lavfi", "-i", "testsrc=duration=1:size=320x240:rate=10",
            "-f", "lavfi", "-i", "sine=frequency=440:duration=1",
            "-c:v", "libx264", "-c:a", "aac",
            self.sample_video
        ]
        proc = subprocess.run(gen_cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        self.assertEqual(proc.returncode, 0, f"FFmpeg failed to generate test video: {proc.stderr.decode()}")
        self.assertTrue(os.path.exists(self.sample_video))

        # 1. Test real extract_audio
        audio_ok = FFmpegManager.extract_audio(self.sample_video, self.sample_audio)
        self.assertTrue(audio_ok)
        self.assertTrue(os.path.exists(self.sample_audio))
        self.assertGreater(os.path.getsize(self.sample_audio), 0)

        # 2. Create minimal SRT
        with open(self.sample_srt, "w", encoding="utf-8") as f:
            f.write("1\n00:00:00,000 --> 00:00:01,000\nHello Test\n\n")

        # 3. Test real merge_subtitles
        merge_ok = FFmpegManager.merge_subtitles(self.sample_video, self.sample_srt, self.output_video)
        self.assertTrue(merge_ok)
        self.assertTrue(os.path.exists(self.output_video))
        self.assertGreater(os.path.getsize(self.output_video), 0)

        # 4. Verify streams with ffprobe
        probe_cmd = [
            "ffprobe", "-v", "error",
            "-show_entries", "stream=codec_type,codec_name",
            "-of", "csv=p=0",
            self.output_video
        ]
        probe_res = subprocess.run(probe_cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        self.assertEqual(probe_res.returncode, 0)
        output_text = probe_res.stdout.lower()
        self.assertIn("video", output_text)
        self.assertIn("audio", output_text)
        self.assertIn("subtitle", output_text)

if __name__ == "__main__":
    unittest.main()
