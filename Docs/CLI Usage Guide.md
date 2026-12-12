# Auto Subtitle Generator — CLI Usage Guide

This guide explains how to use the command-line interface (`app.py`) for the Auto Subtitle Generator.

---

## 1. Overview

The Auto Subtitle Generator processes video files locally to create and embed synchronized English subtitles into a new copy of the video.

- **Output Convention:** Saves a new video alongside the original named `[Original Filename] cc.mp4`.
- **Safety Invariant:** The original video is **never** modified or deleted.
- **Resource Management:** Audio extraction and temporary subtitle files are stored safely on the `E:` drive and cleaned up automatically once processing is complete.

---

## 2. Prerequisites & Activation

Before running the command, ensure your Python virtual environment is activated:

```powershell
# Navigate to the project directory
cd E:\subtitle-generator

# Activate the virtual environment
.venv\Scripts\activate
```

> **Note:** FFmpeg must be installed and accessible in your system's `PATH`.

---

## 3. Command Syntax

```powershell
python app.py "<path_to_video>" [options]
```

### Options & Flags

| Flag | Type | Default | Description |
|---|---|---|---|
| `video` | Positional | *(Required)* | Full path to the input video file (wrap in quotes if it contains spaces). |
| `--lines` | Integer | `1` | Maximum number of subtitle lines displayed on screen at once. |
| `--words` | Integer | `6` | Maximum number of words per line. |
| `--chars` | Integer | `42` | Maximum character length per line to prevent text overflow. |
| `--model` | String | `tiny` | Whisper model: `tiny` (multilingual, default), `tiny.en` (English-only, faster), `base`, `small`. |
| `--language` | String | `auto` | Source language: `auto` (auto-detect, default), or 2-letter code (`en`, `es`, `ja`, `fr`, `de`, `ru`, etc.). |


## 4. Recommended Settings

> **Recommended Configuration:**  
> `--lines 1 --words 6` *(This is also the built-in default!)*

### Why 1 Line & 6 Words?
- **Pacing & Readability:** Displaying only 1 line with ~6 words prevents viewers from reading ahead of the speaker.
- **Dynamic Synchronization:** Subtitle cues update cleanly phrase-by-phrase or sentence-by-sentence, matching both fast and slow speakers without screen clutter.
- **Natural Boundaries:** Automatically breaks on punctuation marks (`.`, `!`, `?`) and audio pauses greater than 1.5 seconds.

---

## 5. Usage Examples

### 1. Recommended / Default Run
Because the defaults are already configured to `--lines 1 --words 6`, you can simply run:

```powershell
python app.py "E:\Filse\my_video.mp4"
```

Or explicitly specify the settings:
```powershell
python app.py "E:\Filse\my_video.mp4" --lines 1 --words 6
```

---

### 2. Fast Speech / Rapid Dialogue
For videos where speakers talk very quickly and you want short, punchy 3–4 word cues:

```powershell
python app.py "E:\Filse\my_video.mp4" --lines 1 --words 4
```

---

### 3. Slow Dialogue / Traditional 2-Line Cinema Style
For documentary-style videos or when you prefer traditional 2-line movie subtitles:

```powershell
python app.py "E:\Filse\my_video.mp4" --lines 2 --words 8
```

---

### 4. Foreign Language Video (Automatic Translation to English)
The default `tiny` model automatically identifies foreign speech (Spanish, Japanese, French, Russian, etc.) and translates it into English subtitles:

```powershell
python app.py "E:\Filse\spanish_movie.mp4"
```

Or provide an explicit language hint if desired:
```powershell
python app.py "E:\Filse\japanese_clip.mp4" --language ja
```

---

### 5. Pure English Videos (Fast Mode)
If you know the video is 100% English and want faster processing with slightly less overhead:

```powershell
python app.py "E:\Filse\english_lecture.mp4" --model tiny.en
```

---

## 6. How the Pipeline Works

When you trigger `app.py`, the following steps execute sequentially:

```text
[Input Video]
     │
     ▼
[FFmpeg] ─────────────► Extracts audio track (.m4a)
     │
     ▼
[WhisperX] ───────────► Transcribes speech to text
     │                  (Unloads Whisper model immediately to free RAM)
     ▼
[Phoneme Alignment] ──► Uses wav2vec2 forced alignment to find exact word timestamps
     │                  (Unloads alignment model immediately to free RAM)
     ▼
[Subtitle Generator] ─► Generates .srt obeying --lines, --words, and pause rules
     │
     ▼
[FFmpeg Muxer] ───────► Merges subtitles into copy: "[Original Filename] cc.mp4"
     │
     ▼
[Cleanup] ────────────► Removes temporary files from disk
```

---

## 7. Tips & Troubleshooting

- **Paths with Spaces:** Always wrap file paths in double quotes (e.g., `"E:\My Folder\video 01.mp4"`).
- **Drive Space Protection:** Caches for Hugging Face and PyTorch models, as well as temporary audio files, are automatically redirected to `E:\subtitle-generator\.cache` and `E:\subtitle-generator\temp` to prevent filling up the `C:` drive.
- **Checking Help:** You can check all available options anytime with:
  ```powershell
  python app.py --help
  ```
