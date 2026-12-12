# Auto Subtitle Generator — Architecture, Use Cases & Oracle Ampere A1 Deployment Guide

This document explains how the **Auto Subtitle Generator** project works in its current state, its practical use cases, and a detailed technical assessment of deploying it on an **Oracle Cloud Infrastructure (OCI) Ampere A1 VPS**.

---

## 1. Project Overview

**Auto Subtitle Generator** is a local-first Python CLI application that automates creating and embedding English closed captions (`.srt` muxed as `mov_text`) into video files without modifying the original video.

It was designed specifically to operate reliably on **CPU-only, memory-constrained hardware** (originally targeting an Intel Pentium B950 dual-core laptop with 6 GB RAM and no GPU) while automating a previously manual workflow involving FFmpeg, WhisperX, Subtitle Edit, and VLC.

### Implementation Status vs. Roadmap

| Component / Feature | Current Status | Notes |
|---|---|---|
| Core CLI (`app.py`) | **Implemented** | Accepts a single video path and subtitle/model options |
| Audio extraction & MP4 muxing (`core/ffmpeg.py`) | **Implemented** | Uses `ffmpeg` CLI (`aac` extraction, stream-copy + `mov_text` mux) |
| Speech recognition & translation (`core/speech.py`) | **Implemented** | Uses `whisperx` on CPU with `int8` quantization and strict GC |
| Word-level SRT formatter (`core/subtitle.py`) | **Implemented** | Enforces line, word, character, pause, and duration limits |
| Translation abstraction (`core/translation.py`) | **Partial** | `BaseTranslator` and `WhisperNativeTranslator` exist; external API/local translators are future work |
| Batch folder queue, backup dir, review UI, PySide6 GUI, `.exe` packaging | **Planned** | Documented in `Docs/System Design  Software Requirements.md` and `Docs/subtitle generator phase.md`, not yet implemented in code |

---

## 2. How the Project Works

### 2.1 High-Level Pipeline

When you run `python app.py "<video_path>" [options]`, `Processor.process_video()` in `core/processor.py` executes the following sequential pipeline:

```text
[Input Video]
     │
     ▼
1. Environment & Temp Setup (app.py, core/processor.py)
     │  • Redirects HF_HOME, TORCH_HOME, TEMP, TMP to project-local .cache/ and temp/
     │  • Creates isolated job directory: temp/job_<sanitized_name>/
     ▼
2. Audio Extraction (core/ffmpeg.py -> FFmpegManager.extract_audio)
     │  • ffmpeg -y -i <video> -vn -acodec aac <job_dir>/<name>.m4a
     ▼
3. Speech Recognition / Translation (core/speech.py -> SpeechEngine.transcribe)
     │  • Loads WhisperX model (device="cpu", compute_type="int8", batch_size=1)
     │  • Detects language (or uses --language / *.en model)
     │  • English audio: transcribes + runs Wav2Vec2 phoneme alignment for word timestamps
     │  • Non-English audio: uses Whisper native task="translate" directly to English
     │  • Explicitly deletes models and runs gc.collect() between stages
     ▼
4. SRT Generation (core/subtitle.py -> SubtitleGenerator.create_srt)
     │  • Builds cues using word-level timestamps (or proportional fallback for translated segments)
     │  • Splits cues by --lines, --words, --chars, pause > 1.5s, duration > 5.0s, and punctuation
     ▼
5. Subtitle Muxing (core/ffmpeg.py -> FFmpegManager.merge_subtitles)
     │  • ffmpeg -y -i <video> -i <srt> -c copy -c:s mov_text "<dir>/<name> cc.mp4"
     │  • Soft-muxes subtitle stream without re-encoding video or audio
     ▼
6. Cleanup (core/processor.py)
        • Deletes temp/job_<sanitized_name>/ in a finally block (even on failure)
        • Leaves the original input video untouched
```

### 2.2 Module Breakdown

- **`app.py` (CLI Entry Point)**
  - Configures `HF_HOME` and `TORCH_HOME` inside `.cache/` and `TEMP`/`TMP`/`tempfile.tempdir` inside `temp/` within the project directory so model downloads and scratch files do not fill the OS boot drive.
  - Parses CLI arguments:
    - `video` (positional): Path to input video.
    - `--lines` (default `1`): Max lines per subtitle cue.
    - `--words` (default `6`): Max words per line.
    - `--chars` (default `42`): Max characters per line.
    - `--model` (default `"tiny"`): Whisper model (`tiny`, `tiny.en`, `base`, `small`, etc.).
    - `--language` (default `"auto"`): Source language code (`en`, `es`, `ja`, `fr`, `de`, `ru`, etc.) or `auto`.
- **`core/processor.py` (`Processor`)**
  - Orchestrates a single video job end-to-end.
  - Lazy-loads `SpeechEngine` only when needed and reuses it if `model_name` hasn't changed.
  - Protects the original file by writing output to `<original_dir>/<base_name> cc.mp4` (and avoiding self-overwrite).
  - Guarantees cleanup of `temp/job_<name>` via `shutil.rmtree` in `finally`.
- **`core/ffmpeg.py` (`FFmpegManager`)**
  - `extract_audio`: Converts the video's audio track to AAC inside an `.m4a` container (`-vn -acodec aac`) for consistent compatibility across input containers/codecs.
  - `merge_subtitles`: Copies video and audio streams untouched (`-c copy`) and embeds the `.srt` file as an MP4 `mov_text` closed-caption track (`-c:s mov_text`). Because there is no video re-encoding, muxing is near-instantaneous and lossless.
- **`core/speech.py` (`SpeechEngine`)**
  - Sets `torch.set_num_threads(2)` to avoid saturating low-core CPUs.
  - Uses `whisperx.load_model(..., device="cpu", compute_type="int8")` (backed by `faster-whisper` and `ctranslate2`).
  - **Two language paths**:
    1. **English (`*.en` model or detected `en`)**: Runs `task="transcribe"`, unloads the Whisper model + `gc.collect()`, then loads `whisperx.load_align_model(language_code="en")` (Wav2Vec2) to produce word-level timestamps, then unloads the alignment model. If alignment fails, it gracefully falls back to Whisper's segment-level timestamps.
    2. **Foreign language (e.g., `es`, `ja`, `fr`, `de`, `ru`, etc.)**: Runs Whisper's built-in `task="translate"` directly into English text and skips English Wav2Vec2 alignment (since cross-lingual phoneme alignment is incompatible), relying on Whisper's VAD segment boundaries instead.
- **`core/subtitle.py` (`SubtitleGenerator`)**
  - Formats timestamps into standard `HH:MM:SS,mmm` SRT syntax.
  - Breaks subtitle cues cleanly around natural speech pauses (`> 1.5s`), max cue duration (`5.0s`), sentence punctuation (`.`, `!`, `?` after at least 2 words), and `--lines` / `--words` / `--chars` budgets, enforcing a minimum cue display duration of `0.6s`.
- **`core/translation.py` (`BaseTranslator`, `WhisperNativeTranslator`)**
  - Defines an abstract interface for future pluggable translators (e.g., local MarianMT/Argos Translate or cloud translation APIs) alongside the zero-overhead `WhisperNativeTranslator` representation.

### 2.3 Memory Management Design

Because `whisperx` loads multiple neural models (Whisper + VAD + Wav2Vec2 alignment), the engine avoids peak RAM spikes by:
1. Using `compute_type="int8"` (halving model RAM vs. FP32/FP16).
2. Running inference with `batch_size=1`.
3. Never holding the Whisper model and Wav2Vec2 alignment model in memory at the same time (`del model; gc.collect()` before loading `model_a`).
4. Processing one file sequentially and deleting temporary audio/SRT files immediately afterward.

---

## 3. Use Cases

### Current CLI Use Cases
1. **Personal Offline Video Subtitling (Privacy-First / Zero API Cost)**
   - Generate English closed captions for lectures, tutorials, recorded meetings, documentaries, or personal video archives completely offline without uploading media to cloud services or paying per-minute transcription fees.
2. **Foreign-Language Video Comprehension**
   - Automatically detect non-English speech (Japanese, Spanish, French, German, Russian, Chinese, Hindi, Arabic, etc.) and embed translated English subtitles directly into MP4 files playable in VLC, mobile players, or smart TVs.
3. **Pacing-Optimized Readability for Fast/Educational Content**
   - Unlike default Whisper SRT dumps (which often create wide, multi-sentence blocks), the `--lines 1 --words 6` defaults produce compact, phrase-by-phrase subtitles so viewers don't read far ahead of the speaker.
4. **Low-Spec Hardware Automation**
   - Suitable for older laptops, mini-PCs, or CPU-only machines where GPU acceleration is unavailable and VRAM/RAM is scarce.
5. **Lossless Soft-Captioning**
   - Because FFmpeg uses `-c copy -c:s mov_text`, users can toggle subtitles on/off in media players without degrading video quality or waiting for slow video re-encoding.

### Future / Extended Use Cases (with Planned Additions)
- **Automated Batch Library Processing**: Subtitling entire folders of courses or downloaded media overnight with per-video error isolation and backup `.srt`/`.m4a` archiving.
- **Self-Hosted Subtitle Microservice**: Wrapping `Processor` in a web API or bot (e.g., FastAPI + task queue, Telegram bot, or Nextcloud/NAS webhook) so multiple client devices—like the low-RAM Android phone noted in the System Design doc—can offload transcription to a central server.

---

## 4. Can It Be Deployed on an Oracle Ampere A1 VPS?

### Short Answer
**Yes — with minor dependency adjustments for Linux ARM64 (`aarch64`) and an API/worker wrapper if you want remote access.**

In fact, this project's architecture (`device="cpu"`, `compute_type="int8"`, sequential model unloading, and FFmpeg stream-copy muxing) aligns very well with an Oracle Ampere A1 VPS.

---

### 4.1 Oracle Ampere A1 (`VM.Standard.A1.Flex`) Hardware Fit

| Specification | Oracle Ampere A1 (Always Free Pool) | Project Requirements / Fit |
|---|---|---|
| **CPU Architecture** | ARM64 (`aarch64`) — Ampere Altra (Neoverse N1) | Supported by Linux FFmpeg, Python, PyTorch CPU, and `ctranslate2` CPU |
| **CPU Cores** | Up to **2 OCPUs** (new Always Free accounts; older accounts may have up to 4 OCPUs) or scalable paid OCPUs; **1 OCPU = 1 physical core** (no SMT) | `SpeechEngine` defaults to 2 threads (`torch.set_num_threads(2)`), matching a 2-OCPU free VM |
| **RAM** | **12 GB** (at 2 OCPUs) or up to 24 GB (legacy 4-OCPU free tier) | **Exceeds** the original 6 GB RAM target; comfortably fits `tiny`, `base`, `small`, and even `medium` (`int8`) |
| **GPU** | None | Not required; project is already hardcoded for `device="cpu"` and `compute_type="int8"` |
| **Storage** | Up to **200 GB** free Block Volume | Plenty of space for models (~150 MB–1.5 GB) + temporary video/audio files |
| **Network** | 10 TB/month free outbound data | Generous for uploading/downloading processed `.mp4` or `.srt` files |

---

### 4.2 Compatibility & Known Gotchas on ARM64 (`aarch64`)

While the Python application code in `app.py` and `core/` has **no Windows-only APIs** (it uses `os.path`, `subprocess`, `shutil`, and `ffmpeg`), deploying on Ubuntu/Debian ARM64 requires handling a few specific items:

#### 1. `whisperx` / `torchcodec` Dependency Resolution on `aarch64`
- `requirements.txt` currently lists only `whisperx`.
- In this project's Windows `.venv`, `whisperx==3.8.6` pulled `pyannote-audio==4.0.7` and `torchcodec==0.7.0`.
- On **Linux `aarch64`**, older `torchcodec` versions (such as `0.7.0`) **do not publish prebuilt PyPI wheels**, which can cause `pip install whisperx` to fail during dependency resolution if `pyannote-audio` attempts to pull `torchcodec`.
- **How to handle it on Ampere A1:**
  - Install CPU PyTorch for ARM64 first, then install `whisperx` using `uv` (which respects architecture markers more reliably) or from source/compatible pins, or use `torchcodec >= 1.0` (which added Linux `aarch64` wheels alongside PyTorch 2.11+).
  - Note that this project **does not use speaker diarization** (`pyannote`), only Whisper transcription (`ctranslate2` / `faster-whisper`) and Wav2Vec2 alignment (`torchaudio` / `transformers`). Both `ctranslate2` and `onnxruntime` provide official Linux `aarch64` CPU wheels.

#### 2. `tests/test_e2e.py` and `tests/test_cli.py` Are Windows-Specific
- `tests/test_e2e.py` generates test speech using PowerShell and Windows SAPI (`System.Speech.Synthesis.SpeechSynthesizer`) and calls `.venv\Scripts\python.exe`.
- `tests/test_cli.py` hardcodes `E:\subtitle-generator\.venv\Scripts\python.exe`.
- These unit/E2E test scripts won't run unmodified on Linux, though `test_processor.py`, `test_ffmpeg.py`, `test_subtitle.py`, and `test_translation.py` are cross-platform (provided `ffmpeg` and `ffprobe` are installed).

#### 3. CPU Performance Expectations (Ampere Altra Neoverse N1)
- Ampere Altra (Neoverse N1) supports ARMv8.2-A NEON + `dotprod`, giving solid `int8` performance with `ctranslate2`, though it lacks newer matrix extensions like ARMv9 `i8mm` or SVE.
- **Expected speed on 2 OCPUs:**
  - `tiny` / `tiny.en` / `base`: Typically faster than real-time or near real-time for standard speech, much faster than the original Pentium B950.
  - `small`: Usable for batch/background jobs (may run around or slower than 1x real-time depending on audio density and alignment).
  - `medium` / `large-v3`: Fits in 12 GB RAM with `int8`, but will be noticeably slow on 2 CPU cores.
- **Optimization tip:** `core/speech.py` currently hardcodes `torch.set_num_threads(2)` and does not pass `threads=` to `whisperx.load_model(...)`. On a 4-OCPU Ampere A1 VM, making thread count configurable (e.g., via CLI flag or `os.cpu_count()`) will improve throughput.

#### 4. No Built-In Web/API Server (CLI-Only Today)
- Right now, `app.py` only runs as a local CLI command on a file already on disk.
- To use an Ampere A1 VPS effectively, you have two deployment patterns:
  1. **Headless CLI / SSH Worker (Zero code changes):** Upload videos via `scp`/`rsync` (or `rclone`), run `python app.py /path/to/video.mp4` inside `tmux`/`screen`, and download the resulting `* cc.mp4` (or just the `.srt` if you modify the cleanup step to keep it).
  2. **Remote Service (Requires small wrapper):** Add a lightweight HTTP API (e.g., FastAPI + a single-worker FIFO queue so concurrent requests don't collide on `temp/` or exceed RAM) or a Telegram/Discord/webhook bot. Note that `temp/job_{safe_folder_name}` is keyed by filename, so concurrent jobs for identically named files would collide without adding a UUID/timestamp to the job folder name.

#### 5. OCI Always Free Provisioning & Disk Caveats
- **Capacity limits:** Oracle's free Ampere A1 instances frequently return *"Out of host capacity"* in popular regions. You may need a retry script or a Pay-As-You-Go account (which still remains free as long as usage stays inside the Always Free limits).
- **Bandwidth vs. SRT-only option:** Uploading and downloading full HD MP4s over the internet takes time. If you only need subtitles on the client side, modifying `Processor` to optionally return just the `.srt` file (and muxing locally with FFmpeg) avoids downloading large MP4 files from the VPS.

---

### 4.3 Example Setup Steps on Oracle Ampere A1 (Ubuntu 22.04 / 24.04 ARM64)

```bash
# 1. Install system dependencies
sudo apt-get update
sudo apt-get install -y python3 python3-venv python3-pip ffmpeg libsndfile1 git

# 2. Clone the project
git clone <your-repo-url> subtitle-generator
cd subtitle-generator

# 3. Create virtual environment
python3 -m venv .venv
source .venv/bin/activate
pip install --upgrade pip wheel setuptools

# 4. Install CPU PyTorch for ARM64 first, then WhisperX
pip install torch torchaudio --index-url https://download.pytorch.org/whl/cpu
pip install uv
uv pip install whisperx --index-url https://download.pytorch.org/whl/cpu
```

*(If `pip`/`uv` still attempts to resolve an incompatible `torchcodec` version for your Python/PyTorch combo on `aarch64`, clone `whisperX` and install with `uv pip install .` or upgrade to a `torch` + `torchcodec >= 1.0` combination that ships `manylinux_2_28_aarch64` wheels.)*

Verify FFmpeg and run a test video:
```bash
ffmpeg -version
python app.py "/path/to/sample.mp4" --model tiny --lines 1 --words 6
```

---

## 5. Summary

- **How it works:** A clean, memory-conscious Python CLI wrapping `ffmpeg` + `whisperx` (`ctranslate2` `int8` on CPU) + custom word-aware `.srt` formatting + lossless `mov_text` soft-muxing, keeping original files untouched.
- **Use cases:** Offline, privacy-preserving, zero-cost English subtitling and foreign-language-to-English subtitle translation with readable pacing, well-suited for low-spec machines or as the core engine for a personal automation pipeline.
- **Oracle Ampere A1 VPS viability:** **Yes.** Its 12 GB+ RAM and ARM64 CPU cores match the project's CPU-only, `int8`, sequential design well—just watch out for `aarch64` `torchcodec` wheel resolution during installation, use a Linux-compatible test workflow, and add a thin API/queue wrapper if you want to submit jobs remotely rather than over SSH.
