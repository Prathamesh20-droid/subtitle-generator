import os
import shutil
from core.ffmpeg import FFmpegManager
from core.speech import SpeechEngine

class Processor:
    """Controls the complete video-processing lifecycle for a single file."""

    def __init__(self, model_name="tiny"):
        self.ffmpeg = FFmpegManager()
        self.model_name = model_name
        self.speech_engine = None # Lazy load to save memory if not processing

    def process_video(
        self,
        video_path,
        max_lines=1,
        max_words=6,
        max_chars=42,
        model_name=None,
        language="auto"
    ):
        if not os.path.isfile(video_path):
            print(f"Error: Video file {video_path} does not exist.")
            return False

        # Prepare filenames
        base_dir = os.path.dirname(video_path)
        base_name, ext = os.path.splitext(os.path.basename(video_path))
        
        # Temp dir - always use project temp on E: to protect C: drive even if video is on C:
        project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        safe_folder_name = "".join(c for c in base_name[:40] if c.isalnum() or c in (' ', '_', '-')).strip()
        temp_dir = os.path.join(project_root, "temp", f"job_{safe_folder_name}")
        os.makedirs(temp_dir, exist_ok=True)
        
        audio_path = os.path.join(temp_dir, f"{base_name}.m4a")

        
        # Output filename: Original Filename cc.mp4
        output_video_path = os.path.join(base_dir, f"{base_name} cc.mp4")
        
        # Ensure we don't overwrite if it already has ' cc' (handled simply for now)
        if output_video_path == video_path:
            output_video_path = os.path.join(base_dir, f"{base_name} cc_new.mp4")

        try:
            # 1. Extract Audio
            success = self.ffmpeg.extract_audio(video_path, audio_path)
            if not success:
                return False

            # 2. Speech Recognition & Translation (Lazy load engine)
            chosen_model = model_name or self.model_name
            if self.speech_engine is None or self.speech_engine.model_name != chosen_model:
                self.speech_engine = SpeechEngine(model_name=chosen_model, device="cpu", compute_type="int8")
            
            result = self.speech_engine.transcribe(audio_path, language=language)
            
            # 3. Generate SRT with customizable formatting
            srt_path = self.speech_engine.generate_srt(
                result, 
                audio_path, 
                temp_dir,
                max_lines=max_lines,
                max_words=max_words,
                max_chars=max_chars
            )



            # 4. Merge with MP4
            success = self.ffmpeg.merge_subtitles(video_path, srt_path, output_video_path)
            if not success:
                return False

            print(f"Successfully generated: {output_video_path}")
            return True

        except Exception as e:
            print(f"An error occurred during processing: {e}")
            return False
            
        finally:
            # Cleanup temp files
            print("Cleaning up temporary files...")
            try:
                if os.path.exists(temp_dir):
                    shutil.rmtree(temp_dir)
            except Exception as e:
                print(f"Failed to cleanup temp dir: {e}")
