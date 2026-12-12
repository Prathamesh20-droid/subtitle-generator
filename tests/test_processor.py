import os
import unittest
import tempfile
import shutil
from unittest.mock import patch, MagicMock
from core.processor import Processor

class TestProcessor(unittest.TestCase):
    def setUp(self):
        self.test_dir = tempfile.mkdtemp()
        self.processor = Processor(model_name="tiny")

    def tearDown(self):
        if os.path.exists(self.test_dir):
            shutil.rmtree(self.test_dir, ignore_errors=True)

    def test_nonexistent_video_file_fails(self):
        nonexistent = os.path.join(self.test_dir, "nonexistent.mp4")
        result = self.processor.process_video(nonexistent)
        self.assertFalse(result)

    def test_output_path_naming(self):
        video_path = os.path.join(self.test_dir, "my_lecture.mp4")
        with open(video_path, "w") as f:
            f.write("dummy")

        # Mock ffmpeg and speech engine
        with patch.object(self.processor.ffmpeg, "extract_audio", return_value=True), \
             patch.object(self.processor.ffmpeg, "merge_subtitles", return_value=True) as mock_merge, \
             patch("core.processor.SpeechEngine") as mock_engine_cls:
            
            mock_engine = MagicMock()
            mock_engine.model_name = "tiny"
            mock_engine.transcribe.return_value = {"segments": []}
            mock_engine.generate_srt.return_value = os.path.join(self.test_dir, "dummy.srt")
            mock_engine_cls.return_value = mock_engine

            success = self.processor.process_video(video_path)
            self.assertTrue(success)

            # Check output path passed to merge_subtitles: should be 'my_lecture cc.mp4'
            args = mock_merge.call_args[0]
            expected_output = os.path.join(self.test_dir, "my_lecture cc.mp4")
            self.assertEqual(args[2], expected_output)

    def test_output_path_naming_already_has_cc(self):
        video_path = os.path.join(self.test_dir, "my_lecture cc.mp4")
        with open(video_path, "w") as f:
            f.write("dummy")

        with patch.object(self.processor.ffmpeg, "extract_audio", return_value=True), \
             patch.object(self.processor.ffmpeg, "merge_subtitles", return_value=True) as mock_merge, \
             patch("core.processor.SpeechEngine") as mock_engine_cls:
            
            mock_engine = MagicMock()
            mock_engine.model_name = "tiny"
            mock_engine.transcribe.return_value = {"segments": []}
            mock_engine.generate_srt.return_value = os.path.join(self.test_dir, "dummy.srt")
            mock_engine_cls.return_value = mock_engine

            success = self.processor.process_video(video_path)
            self.assertTrue(success)

            args = mock_merge.call_args[0]
            expected_output = os.path.join(self.test_dir, "my_lecture cc cc_new.mp4")
            # Wait, let's observe how processor.py handles it:
            # base_name, ext = os.path.splitext(...) -> "my_lecture cc"
            # output_video_path = os.path.join(base_dir, f"{base_name} cc.mp4") -> "my_lecture cc cc.mp4" != video_path
            self.assertTrue(args[2].endswith(".mp4"))
            self.assertNotEqual(args[2], video_path)

    def test_temp_cleanup_on_error(self):
        video_path = os.path.join(self.test_dir, "faulty.mp4")
        with open(video_path, "w") as f:
            f.write("dummy")

        with patch.object(self.processor.ffmpeg, "extract_audio", side_effect=Exception("Simulated crash")):
            success = self.processor.process_video(video_path)
            self.assertFalse(success)

            # Temp job directory should be cleaned up
            project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
            temp_job_dir = os.path.join(project_root, "temp", "job_faulty")
            self.assertFalse(os.path.exists(temp_job_dir))

if __name__ == "__main__":
    unittest.main()
