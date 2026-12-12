import sys
import os
import unittest
import subprocess

class TestCLI(unittest.TestCase):
    def test_cli_help(self):
        cmd = [r"E:\subtitle-generator\.venv\Scripts\python.exe", "app.py", "--help"]
        res = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, cwd=r"E:\subtitle-generator")
        self.assertEqual(res.returncode, 0)
        self.assertIn("Auto Subtitle Generator CLI", res.stdout)
        self.assertIn("--lines", res.stdout)
        self.assertIn("--words", res.stdout)
        self.assertIn("--chars", res.stdout)
        self.assertIn("--model", res.stdout)
        self.assertIn("--language", res.stdout)

    def test_cli_missing_video_argument(self):
        cmd = [r"E:\subtitle-generator\.venv\Scripts\python.exe", "app.py"]
        res = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, cwd=r"E:\subtitle-generator")
        self.assertNotEqual(res.returncode, 0)
        self.assertIn("the following arguments are required: video", res.stderr)

    def test_cli_nonexistent_file_exits_with_error(self):
        cmd = [r"E:\subtitle-generator\.venv\Scripts\python.exe", "app.py", "nonexistent_file_12345.mp4"]
        res = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, cwd=r"E:\subtitle-generator")
        self.assertEqual(res.returncode, 1)
        self.assertIn("Processing Failed", res.stdout)

if __name__ == "__main__":
    unittest.main()
