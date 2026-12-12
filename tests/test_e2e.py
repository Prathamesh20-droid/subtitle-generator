import os
import sys
import unittest
import subprocess
import shutil

class TestE2EPipeline(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.project_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
        cls.test_dir = os.path.join(cls.project_dir, "temp", "e2e_test_fixtures")
        os.makedirs(cls.test_dir, exist_ok=True)

        cls.wav_path = os.path.join(cls.test_dir, "tts_sample.wav")
        cls.video_path = os.path.join(cls.test_dir, "e2e_sample_video.mp4")
        cls.output_video = os.path.join(cls.test_dir, "e2e_sample_video cc.mp4")
        cls.python_exe = os.path.join(cls.project_dir, ".venv", "Scripts", "python.exe")

        # 1. Synthesize clear English speech using Windows SAPI TTS
        tts_script = f"""
Add-Type -AssemblyName System.Speech
$synth = New-Object System.Speech.Synthesis.SpeechSynthesizer
$synth.SetOutputToWaveFile('{cls.wav_path}')
$synth.Speak('Welcome to the automatic subtitle generator test video.')
$synth.Dispose()
"""
        res = subprocess.run(["powershell", "-NoProfile", "-Command", tts_script], capture_output=True, text=True)
        assert res.returncode == 0, f"TTS generation failed: {res.stderr}"
        assert os.path.exists(cls.wav_path) and os.path.getsize(cls.wav_path) > 0

        # 2. Get audio duration using ffprobe
        probe_cmd = [
            "ffprobe", "-v", "error",
            "-show_entries", "format=duration",
            "-of", "default=noprint_wrappers=1:nokey=1",
            cls.wav_path
        ]
        duration_str = subprocess.check_output(probe_cmd, text=True).strip()
        duration = float(duration_str) if duration_str else 4.0
        duration_padded = duration + 0.5

        # 3. Combine visual test pattern and speech into an MP4 video
        create_video_cmd = [
            "ffmpeg", "-y",
            "-f", "lavfi", "-i", f"testsrc=duration={duration_padded}:size=640x360:rate=15",
            "-i", cls.wav_path,
            "-c:v", "libx264", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "128k",
            "-shortest",
            cls.video_path
        ]
        res_v = subprocess.run(create_video_cmd, capture_output=True, text=True)
        assert res_v.returncode == 0, f"FFmpeg video creation failed: {res_v.stderr}"
        assert os.path.exists(cls.video_path) and os.path.getsize(cls.video_path) > 0

    @classmethod
    def tearDownClass(cls):
        # Clean up test fixtures directory
        if os.path.exists(cls.test_dir):
            try:
                shutil.rmtree(cls.test_dir, ignore_errors=True)
            except OSError:
                pass

    def test_full_pipeline_run(self):
        original_size = os.path.getsize(self.video_path)
        original_mtime = os.path.getmtime(self.video_path)

        # Run CLI with tiny.en model for speed and English accuracy
        cmd = [
            self.python_exe,
            "app.py",
            self.video_path,
            "--lines", "1",
            "--words", "6",
            "--model", "tiny.en"
        ]
        print(f"Running pipeline command: {' '.join(cmd)}")
        result = subprocess.run(
            cmd,
            cwd=self.project_dir,
            capture_output=True,
            text=True
        )
        print("STDOUT:\n", result.stdout)
        if result.stderr:
            print("STDERR:\n", result.stderr)

        # Invariant 1: CLI should exit with code 0
        self.assertEqual(result.returncode, 0, f"Pipeline failed with stderr: {result.stderr}")
        self.assertIn("Processing Finished Successfully.", result.stdout)

        # Invariant 2: Original video must NEVER be modified or deleted
        self.assertTrue(os.path.exists(self.video_path))
        self.assertEqual(os.path.getsize(self.video_path), original_size)
        self.assertEqual(os.path.getmtime(self.video_path), original_mtime)

        # Invariant 3: Output video must exist and be non-empty
        self.assertTrue(os.path.exists(self.output_video))
        self.assertGreater(os.path.getsize(self.output_video), 0)

        # Invariant 4: Output video must contain video, audio, and subtitle streams
        probe_cmd = [
            "ffprobe", "-v", "error",
            "-show_entries", "stream=codec_type,codec_name",
            "-of", "csv=p=0",
            self.output_video
        ]
        probe_res = subprocess.run(probe_cmd, capture_output=True, text=True)
        self.assertEqual(probe_res.returncode, 0)
        output_streams = probe_res.stdout.lower()
        self.assertIn("video", output_streams)
        self.assertIn("audio", output_streams)
        self.assertIn("subtitle", output_streams)

        # Invariant 5: Subtitle track must be extractable and contain expected words
        dump_srt = os.path.join(self.test_dir, "extracted_subtitles.srt")
        extract_sub_cmd = [
            "ffmpeg", "-y",
            "-i", self.output_video,
            dump_srt
        ]
        sub_extract_res = subprocess.run(extract_sub_cmd, capture_output=True, text=True)
        self.assertEqual(sub_extract_res.returncode, 0)
        self.assertTrue(os.path.exists(dump_srt))

        with open(dump_srt, "r", encoding="utf-8", errors="replace") as f:
            srt_content = f.read().lower()
        print("Extracted Subtitle Content:\n", srt_content)

        # Verify key words from spoken sentence are present in the subtitle stream
        self.assertTrue(any(word in srt_content for word in ["welcome", "automatic", "subtitle", "generator", "video"]))

        # Invariant 6: Temporary job directory was cleaned up
        temp_dir = os.path.join(self.project_dir, "temp")
        job_folders = [d for d in os.listdir(temp_dir) if d.startswith("job_")]
        self.assertEqual(len(job_folders), 0, f"Temporary job folders left behind: {job_folders}")

if __name__ == "__main__":
    unittest.main()
