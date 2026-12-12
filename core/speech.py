import os
import gc
import torch
import whisperx
from whisperx.utils import get_writer

LANGUAGE_NAMES = {
    "en": "English",
    "es": "Spanish",
    "ja": "Japanese",
    "fr": "French",
    "de": "German",
    "ru": "Russian",
    "it": "Italian",
    "pt": "Portuguese",
    "zh": "Chinese",
    "ko": "Korean",
    "hi": "Hindi",
    "ar": "Arabic",
    "nl": "Dutch",
    "tr": "Turkish",
    "pl": "Polish",
    "sv": "Swedish",
    "vi": "Vietnamese"
}

class SpeechEngine:
    """Handles speech recognition and subtitle generation using WhisperX with strict memory management."""
    
    def __init__(self, model_name="tiny", device="cpu", compute_type="int8"):
        self.device = device
        self.model_name = model_name
        self.compute_type = compute_type
        # Set PyTorch thread limit to 2 cores for Pentium CPU
        try:
            torch.set_num_threads(2)
        except Exception:
            pass

    def transcribe(self, audio_path, language="auto"):
        """
        Transcribes or translates audio to English.
        - For English audio: Transcribes and performs phoneme alignment for word-level precision.
        - For foreign audio: Detects language and translates speech directly into English.
        """
        print(f"Loading WhisperX model '{self.model_name}' on {self.device}...")
        model = whisperx.load_model(self.model_name, self.device, compute_type=self.compute_type)
        
        print(f"Loading audio {audio_path}...")
        audio = whisperx.load_audio(audio_path)
        
        is_english_only = self.model_name.endswith(".en")
        
        if is_english_only:
            source_lang = "en"
            task = "transcribe"
            print(f"Model is English-only ({self.model_name}). Transcribing in English...")
            result = model.transcribe(audio, batch_size=1, language="en", task="transcribe")
        else:
            # Multilingual model: detect source language
            if not language or language.lower() == "auto":
                print("Detecting source language...")
                source_lang = model.detect_language(audio)
            else:
                source_lang = language.lower()

            lang_display = LANGUAGE_NAMES.get(source_lang, source_lang)
            print(f"Detected language: {lang_display} ({source_lang})")

            if source_lang == "en":
                task = "transcribe"
                print("Audio is English. Transcribing...")
                result = model.transcribe(audio, batch_size=1, language="en", task="transcribe")
            else:
                task = "translate"
                print(f"Audio is foreign ({lang_display}). Translating speech to English...")
                result = model.transcribe(audio, batch_size=1, language=source_lang, task="translate")

        # Unload Whisper model immediately to free RAM
        print("Unloading transcription model to free RAM...")
        del model
        gc.collect()

        # Phoneme alignment: applicable when source speech matches transcript text language (English -> English)
        if task == "transcribe" and source_lang == "en":
            print(f"Aligning speech with phonemes for precise subtitle timing ({source_lang})...")
            try:
                model_a, metadata = whisperx.load_align_model(language_code="en", device=self.device)
                aligned_result = whisperx.align(
                    result["segments"],
                    model_a,
                    metadata,
                    audio,
                    self.device,
                    return_char_alignments=False
                )
                aligned_result["language"] = "en"
                
                del model_a
                del metadata
                del audio
                gc.collect()
                return aligned_result
            except Exception as e:
                print(f"Warning: Alignment failed ({e}). Falling back to standard segments.")
                del audio
                gc.collect()
                return result
        else:
            # Translated foreign audio: cross-lingual phoneme alignment is not phonetically compatible.
            # We use Whisper's accurate VAD phrase segments.
            print("Translation complete. Using segment boundaries for subtitle generation.")
            del audio
            gc.collect()
            result["language"] = "en"
            return result

    def generate_srt(self, result, audio_path, output_dir, max_lines=1, max_words=6, max_chars=42):
        """Generates an SRT file using SubtitleGenerator with fine-grained line, word, and char limits."""
        from core.subtitle import SubtitleGenerator
        
        base_name = os.path.splitext(os.path.basename(audio_path))[0]
        srt_path = os.path.join(output_dir, f"{base_name}.srt")
        
        print(f"Generating SRT: max {max_lines} line(s), max {max_words} words/line, max {max_chars} chars/line...")
        return SubtitleGenerator.create_srt(
            aligned_result=result,
            output_srt_path=srt_path,
            max_lines=max_lines,
            max_words_per_line=max_words,
            max_chars_per_line=max_chars
        )

