import os
import re

def format_timestamp(seconds: float) -> str:
    """Formats seconds into standard SRT timestamp HH:MM:SS,mmm"""
    if seconds < 0:
        seconds = 0
    hours = int(seconds // 3600)
    minutes = int((seconds % 3600) // 60)
    secs = int(seconds % 60)
    millis = int(round((seconds - int(seconds)) * 1000))
    if millis >= 1000:
        millis = 999
    return f"{hours:02d}:{minutes:02d}:{secs:02d},{millis:03d}"

class SubtitleGenerator:
    """
    Generates and formats SRT subtitles with fine-grained control over:
    - max_lines: Maximum number of lines per subtitle cue (e.g., 1 or 2).
    - max_words: Maximum words per line (e.g., 4 to 8).
    - max_chars: Maximum characters per line (e.g., 36 to 45).
    - max_pause: Gap in seconds to trigger a new subtitle cue.
    - max_duration: Maximum duration in seconds for a single subtitle cue.
    """

    @staticmethod
    def create_srt(
        aligned_result: dict,
        output_srt_path: str,
        max_lines: int = 1,
        max_words_per_line: int = 6,
        max_chars_per_line: int = 42,
        max_pause_seconds: float = 1.5,
        max_duration_seconds: float = 5.0
    ):
        # Extract all words with timings from segments
        all_words = []
        segments = aligned_result.get("segments", [])
        
        for seg in segments:
            # If word-level alignment is available
            if "words" in seg and seg["words"]:
                for w in seg["words"]:
                    w_text = w.get("word", "").strip()
                    if not w_text:
                        continue
                    w_start = w.get("start")
                    w_end = w.get("end")
                    all_words.append({
                        "word": w_text,
                        "start": w_start,
                        "end": w_end,
                        "seg_start": seg["start"],
                        "seg_end": seg["end"]
                    })
            else:
                # Fallback: segment text without word timings
                seg_text = seg.get("text", "").strip()
                if not seg_text:
                    continue
                words = seg_text.split()
                if not words:
                    continue
                duration = max(0.5, seg["end"] - seg["start"])
                word_dur = duration / len(words)
                for idx, w_str in enumerate(words):
                    all_words.append({
                        "word": w_str,
                        "start": seg["start"] + idx * word_dur,
                        "end": seg["start"] + (idx + 1) * word_dur,
                        "seg_start": seg["start"],
                        "seg_end": seg["end"]
                    })

        if not all_words:
            print("No words found to generate subtitles.")
            with open(output_srt_path, "w", encoding="utf-8") as f:
                f.write("")
            return output_srt_path

        cues = []
        current_cue_lines = []
        current_line = []
        current_char_count = 0
        cue_start = None
        last_end = None

        def finalize_cue():
            nonlocal current_cue_lines, current_line, current_char_count, cue_start, last_end
            if current_line:
                current_cue_lines.append(" ".join(current_line))
                current_line = []
                current_char_count = 0
            
            if current_cue_lines and cue_start is not None and last_end is not None:
                cue_text = "\n".join(current_cue_lines)
                end_time = max(last_end, cue_start + 0.6) # Minimum duration 0.6s
                cues.append((cue_start, end_time, cue_text))
            
            current_cue_lines = []
            cue_start = None
            last_end = None

        for w in all_words:
            w_text = w["word"]
            w_start = w["start"] if w["start"] is not None else w["seg_start"]
            w_end = w["end"] if w["end"] is not None else w_start + 0.4

            # Check pause gap or max duration
            if cue_start is not None:
                pause = w_start - last_end if last_end is not None else 0
                cue_dur = w_end - cue_start
                if pause > max_pause_seconds or cue_dur > max_duration_seconds:
                    finalize_cue()

            if cue_start is None:
                cue_start = w_start

            # Check if current line exceeds max words or characters
            will_exceed_chars = (current_char_count + len(w_text) + 1) > max_chars_per_line
            will_exceed_words = len(current_line) >= max_words_per_line

            if current_line and (will_exceed_chars or will_exceed_words):
                # We need a new line
                current_cue_lines.append(" ".join(current_line))
                current_line = []
                current_char_count = 0
                
                # If we've reached max lines for this cue, finalize it
                if len(current_cue_lines) >= max_lines:
                    finalize_cue()
                    cue_start = w_start

            current_line.append(w_text)
            current_char_count += len(w_text) + 1
            last_end = w_end

            # Check for sentence end punctuation (. ! ?) to split naturally
            if w_text.endswith(('.', '!', '?')) and len(current_line) >= 2:
                finalize_cue()

        finalize_cue()

        # Write SRT file
        with open(output_srt_path, "w", encoding="utf-8") as f:
            for i, (start_t, end_t, text) in enumerate(cues, start=1):
                start_str = format_timestamp(start_t)
                end_str = format_timestamp(end_t)
                f.write(f"{i}\n{start_str} --> {end_str}\n{text}\n\n")

        print(f"SRT generated with {len(cues)} cues at: {output_srt_path}")
        return output_srt_path
