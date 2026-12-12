import os
import sys

# Configure HuggingFace, PyTorch, and Temp directories to E: drive to protect C: drive from filling up
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
CACHE_DIR = os.path.join(BASE_DIR, ".cache")
os.makedirs(os.path.join(CACHE_DIR, "huggingface"), exist_ok=True)
os.makedirs(os.path.join(CACHE_DIR, "torch"), exist_ok=True)
TEMP_DIR = os.path.join(BASE_DIR, "temp")
os.makedirs(TEMP_DIR, exist_ok=True)

os.environ["HF_HOME"] = os.path.join(CACHE_DIR, "huggingface")
os.environ["TORCH_HOME"] = os.path.join(CACHE_DIR, "torch")
os.environ["TEMP"] = TEMP_DIR
os.environ["TMP"] = TEMP_DIR

import tempfile
tempfile.tempdir = TEMP_DIR

import argparse

from core.processor import Processor

def main():
    parser = argparse.ArgumentParser(description="Auto Subtitle Generator CLI (Prototype)")
    parser.add_argument("video", help="Path to the input video file")
    parser.add_argument("--lines", type=int, default=1, help="Max lines per subtitle cue (default: 1)")
    parser.add_argument("--words", type=int, default=6, help="Max words per line (default: 6)")
    parser.add_argument("--chars", type=int, default=42, help="Max characters per line (default: 42)")
    parser.add_argument("--model", type=str, default="tiny", help="Whisper model: tiny (multilingual, default), tiny.en (English-only), base, etc.")
    parser.add_argument("--language", type=str, default="auto", help="Source audio language: auto (auto-detect, default), en, es, ja, fr, de, ru, etc.")
    
    args = parser.parse_args()
    video_path = os.path.abspath(args.video)

    print(f"Starting Auto Subtitle Generator for: {video_path}")
    print(f"Model: {args.model} | Source Language: {args.language}")
    print(f"Subtitle style: max {args.lines} line(s), max {args.words} words/line, max {args.chars} chars/line")
    print(f"Working / Cache Directory set to: {BASE_DIR}")
    print("-" * 50)
    
    processor = Processor(model_name=args.model)
    success = processor.process_video(
        video_path,
        max_lines=args.lines,
        max_words=args.words,
        max_chars=args.chars,
        model_name=args.model,
        language=args.language
    )


    
    print("-" * 50)
    if success:
        print("Processing Finished Successfully.")
    else:
        print("Processing Failed.")
        sys.exit(1)

if __name__ == "__main__":
    main()
