import subprocess
import os

class FFmpegManager:
    """Handles audio extraction and subtitle merging using FFmpeg."""

    @staticmethod
    def extract_audio(video_path, output_audio_path):
        """
        Extracts audio from a video file.
        Uses a compatible audio format conversion to ensure it works for all input types.
        """
        print(f"Extracting audio from {video_path} to {output_audio_path}...")
        command = [
            "ffmpeg",
            "-y", # Overwrite output files without asking
            "-i", video_path,
            "-vn", # Disable video
            "-acodec", "aac", # Re-encode to AAC to avoid codec mismatch issues with m4a container
            output_audio_path
        ]
        
        try:
            result = subprocess.run(command, check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            print("Audio extraction successful.")
            return True
        except subprocess.CalledProcessError as e:
            print(f"Error during audio extraction: {e.stderr.decode('utf-8')}")
            return False

    @staticmethod
    def merge_subtitles(video_path, srt_path, output_video_path):
        """
        Merges an SRT subtitle file into a copy of the video.
        """
        print(f"Merging subtitles into {output_video_path}...")
        command = [
            "ffmpeg",
            "-y",
            "-i", video_path,
            "-i", srt_path,
            "-c", "copy",
            "-c:s", "mov_text",
            output_video_path
        ]
        
        try:
            result = subprocess.run(command, check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            print("Subtitle merging successful.")
            return True
        except subprocess.CalledProcessError as e:
            print(f"Error during subtitle merging: {e.stderr.decode('utf-8')}")
            return False
