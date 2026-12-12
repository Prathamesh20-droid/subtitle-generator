Absolutely. I’ve structured this as the **initial System Design / Software Requirements document** for the project. I’m treating the current decisions as **proposed**, so we can revise them as we test WhisperX, translation, and your hardware.

# Auto Subtitle Generator
## System Design & Software Requirements

**Status:** Proposed / Draft  
**Version:** 0.1  
**Last Updated:** October 6, 2026  
**Platform:** Windows 64-bit — initial target  
**Primary Development Language:** Python  
**Primary User:** Personal / Local use  
**Processing:** Local-first  
**Primary Speech Engine:** WhisperX  
**Target Subtitle Language:** English

---

# 1. Abstract

Auto Subtitle Generator is a local Windows application designed to automate the creation of English subtitles for video files that do not contain subtitles by default.

The application will accept either individual video files or folders containing multiple videos. It will extract the audio, perform speech recognition, detect the source language, transcribe the speech, translate non-English speech into English, generate an English `.srt` subtitle file, and merge the subtitle into a copy of the original video.

The original video must never be modified or deleted by the application.

The generated video will use the naming convention:

`Original Filename cc.mp4`

Intermediate audio and subtitle files will optionally be backed up to a user-selected directory.

After processing, the user will be able to inspect the generated video in an external media player such as VLC and mark the result as **Successful**, **Failed**, or **Retry**.

The application is intended to provide a free, local alternative to online subtitle-generation services that impose subscription requirements, processing limits, video-duration restrictions, or cloud-processing requirements.

---

# 2. Goals and Non-Goals

| Goals | Non-Goals |
|---|---|
| Generate English subtitles from videos without subtitles | Build a general-purpose video editor |
| Support English and multiple foreign languages | Replace professional subtitle-editing software |
| Support batch processing | Perform simultaneous processing of many videos |
| Preserve original videos | Modify or overwrite original videos |
| Generate `.srt` subtitle files | Initially support every subtitle format |
| Merge subtitles into MP4 files | Encode/recompress video unnecessarily |
| Back up audio and SRT files | Automatically delete user originals |
| Allow manual quality verification | Guarantee perfect transcription |
| Work locally where practical | Depend entirely on cloud services |
| Operate on low-end hardware | Optimize specifically for high-end GPUs |
| Provide retry/failure handling | Automatically assume every generated subtitle is correct |
| Potentially support Android as a future processing server | Make Android support part of the first release |

---

# 3. Background and Problem Statement

The current manual workflow is:

1. Extract audio from the video using FFmpeg.
2. Open the extracted audio in Subtitle Edit.
3. Use Speech-to-Text with WhisperX.
4. Generate English subtitles.
5. Save the resulting `.srt`.
6. Use FFmpeg to merge the SRT into a copy of the video.
7. Open the resulting video in VLC.
8. Manually verify subtitle synchronization and quality.

Example audio extraction:

```bash
ffmpeg -i "video.mp4" -vn -acodec copy output.m4a
```

Example subtitle muxing:

```bash
ffmpeg -i input.mp4 -i subtitles.srt -c copy -c:s mov_text output.mp4
```

This workflow works, but requires substantial manual intervention.

The user has already successfully processed multiple videos using this workflow. However, some videos can still produce inaccurate, incorrectly synchronized, or otherwise unsuitable subtitles even after repeated transcription attempts.

The proposed application will automate the repetitive portions while retaining a manual verification stage for quality control.

---

# 4. Primary Requirements

## 4.1 Video Input

The application shall support:

- Selecting a single video.
- Selecting a folder.
- Processing multiple videos sequentially.
- Common video formats, initially with priority given to MP4.
- Drag-and-drop support may be added later.

The application shall not modify the original input file.

---

## 4.2 Language Support

The application shall generate English subtitles from:

- English
- Japanese
- Spanish
- French
- German
- Russian

The architecture should not artificially restrict the application to these languages because Whisper-based systems support a substantially broader range of languages.

Language detection should preferably be automatic.

### English source

```text
English Audio
      ↓
English Transcription
      ↓
English SRT
```

### Non-English source

```text
Foreign Audio
      ↓
Language Detection
      ↓
Transcription
      ↓
Translation → English
      ↓
English SRT
```

The target subtitle language is English.

---

# 5. Speech Recognition

The initial speech-recognition engine will be **WhisperX** because it has already been successfully used by the user through Subtitle Edit.

Initial target configuration:

- Engine: WhisperX
- Model: `tiny.en` where appropriate
- Sequential processing
- CPU-first operation
- No requirement for a dedicated GPU

The application should eventually support alternative engines such as:

- Whisper.cpp
- Faster-Whisper
- Other compatible Whisper engines

This allows the processing engine to be changed without redesigning the GUI.

---

# 6. Hardware Constraints

The initial development machine has:

| Component | Specification |
|---|---|
| CPU | Intel Pentium B950 @ 2.10 GHz |
| CPU Architecture | x64 |
| RAM | 6 GB |
| SSD | ~224 GB |
| HDD | ~466 GB |
| OS | 64-bit Windows |
| GPU | Not intended as a required processing component |

The application must be designed around constrained hardware.

### Resource strategy

The first release shall:

- Process one video at a time.
- Avoid parallel Whisper jobs.
- Avoid loading multiple large models simultaneously.
- Clean temporary files after each completed job.
- Allow the user to choose the temporary/work directory.
- Prefer the SSD for temporary processing when available.
- Allow backups to be stored on the HDD or another selected location.

The application should expose processing-engine/model settings rather than permanently hard-code them.

---

# 7. Processing Pipeline

The proposed pipeline is:

```text
                   INPUT VIDEO
                       │
                       ▼
                Validate File
                       │
                       ▼
                Extract Audio
                       │
                       ▼
             Speech Recognition
                       │
                       ▼
              Detect Source Language
                       │
             ┌─────────┴─────────┐
             │                   │
          English            Non-English
             │                   │
             │              Translate
             │              → English
             │                   │
             └─────────┬─────────┘
                       ▼
                  Generate SRT
                       │
                       ├──────► Backup SRT
                       │
                       ▼
                 Merge with MP4
                       │
                       ▼
                Filename + " cc"
                       │
                       ▼
                  User Review
                       │
              ┌────────┼────────┐
              │        │        │
           SUCCESS   FAILED    RETRY
              │        │        │
              ▼        ▼        ▼
            Keep     Delete   Reprocess
             CC       CC
```

---

# 8. Audio Extraction

FFmpeg will be used for audio extraction.

The extracted audio will be considered an intermediate processing artifact.

The application should automatically generate temporary filenames rather than relying on a fixed name such as `output.m4a`.

Example:

```text
Temporary/
└── job_20261006_001/
    └── audio.m4a
```

This prevents collisions when multiple jobs are processed over time.

---

# 9. Subtitle Generation

The generated subtitle must be a standard `.srt` file.

Example:

```text
1
00:00:02,100 --> 00:00:04,500
This is an example subtitle.

2
00:00:05,000 --> 00:00:08,200
The next subtitle appears here.
```

The subtitle timing generated by the speech-recognition engine should be preserved unless a later synchronization/re-alignment stage modifies it.

---

# 10. Translation Architecture

Translation should be separated from speech recognition.

Proposed architecture:

```text
Speech Recognition
       │
       ▼
Source-language transcript
       │
       ▼
Translation Layer
       │
       ▼
English subtitle text
       │
       ▼
SRT Generator
```

The translation layer should be replaceable.

Potential implementations include:

### Local translation

Advantages:

- No internet requirement.
- No API costs.
- Better privacy.

Disadvantages:

- Additional CPU/RAM requirements.
- Translation models may be too heavy for the initial hardware.

### Online translation

Advantages:

- Lower local resource usage.
- Potentially better translation quality.

Disadvantages:

- Requires internet.
- Possible API costs.
- User data leaves the machine.

### Proposed architecture

The translation layer should be designed as a provider interface so that local and online translation can be added independently.

---

# 11. Output Naming

The original file shall remain unchanged.

Example:

```text
Deeper Suttin - Hot Mess.mp4
```

Generated file:

```text
Deeper Suttin - Hot Mess cc.mp4
```

The application shall prevent accidental repeated suffixes such as:

```text
video cc cc.mp4
```

If a collision occurs, the application should create a safe unique filename.

Example:

```text
video cc.mp4
video cc (1).mp4
```

---

# 12. Backup System

The user shall be able to choose a backup directory.

Recommended structure:

```text
Subtitle Backups/
│
├── Audio/
│   ├── Video 1.m4a
│   ├── Video 2.m4a
│   └── Video 3.m4a
│
└── Subtitles/
    ├── Video 1.srt
    ├── Video 2.srt
    └── Video 3.srt
```

Backups shall be optional.

The original video shall not be considered a backup artifact because it already exists in the user's selected input location.

---

# 13. Review System

After subtitle merging, the application shall provide a review screen.

Example:

```text
Video:
Deeper Suttin - Hot Mess cc.mp4

[ Open in Media Player ]

Result:

[ ✓ SUCCESS ]   [ ✗ FAILED ]   [ ↻ RETRY ]
```

The application should allow the user to open the generated file using the system's default media player or a configured player such as VLC.

The application shall not attempt to determine subtitle quality solely through an automated algorithm in the initial version.

Human verification remains the final quality check.

---

# 14. Success Handling

When the user selects **SUCCESS**:

```text
Original.mp4
Original cc.mp4
Original.srt
Original.m4a
```

shall remain available according to the user's backup configuration.

The original video must never be deleted.

---

# 15. Failure Handling

When the user selects **FAILED**:

```text
Original.mp4       → KEEP
Original cc.mp4    → DELETE
Original.srt       → KEEP if backup enabled
Original.m4a       → KEEP if backup enabled
```

The failed generated video shall be deleted.

The original input shall always remain untouched.

This is a critical safety invariant.

---

# 16. Retry Handling

The application should provide a **RETRY** option.

A retry should eventually support changing processing parameters.

Possible retry strategies:

```text
Attempt 1
WhisperX + tiny

        ↓ failure

Attempt 2
Different model/configuration

        ↓ failure

Attempt 3
Alternative transcription engine
```

The exact retry strategy will be determined after testing on real problematic videos.

The user's known problematic third video will be retained as a **test case** for this functionality.

---

# 17. Batch Processing

When a folder is selected:

```text
Videos/
├── video1.mp4
├── video2.mp4
├── video3.mp4
├── video4.mp4
└── video5.mp4
```

the application shall process:

```text
Video 1
  ↓
Complete
  ↓
Review
  ↓
Video 2
  ↓
Complete
  ↓
Review
  ↓
Video 3
...
```

Processing must be sequential.

The application shall not process all videos simultaneously on the initial hardware.

---

# 18. Processing Queue

The GUI should display the current queue.

Example:

| File | Status | Progress |
|---|---|---:|
| video1.mp4 | Success | 100% |
| video2.mp4 | Success | 100% |
| video3.mp4 | Processing | 67% |
| video4.mp4 | Waiting | — |
| video5.mp4 | Waiting | — |

Possible statuses:

- Waiting
- Extracting Audio
- Transcribing
- Translating
- Generating SRT
- Merging
- Ready for Review
- Successful
- Failed
- Retry
- Cancelled
- Error

---

# 19. GUI Requirements

The initial GUI should be simple and lightweight.

Primary controls:

```text
[ Select Video ]

[ Select Folder ]

Speech Engine: [ WhisperX ▼ ]

Model: [ tiny.en ▼ ]

Target Language: [ English ]

Backup Directory:
[ Browse ]

[ Start Processing ]
[ Pause ]
[ Cancel ]
```

The interface should display:

- Current file.
- Current processing stage.
- Progress where measurable.
- Overall batch progress.
- CPU/RAM information where practical.
- Errors.
- Processing history.

---

# 20. Application Architecture

The application should be divided into independent components.

```text
auto-subtitle-generator/
│
├── app.py
│
├── core/
│   ├── processor.py
│   ├── ffmpeg.py
│   ├── speech.py
│   ├── translation.py
│   ├── subtitle.py
│   ├── merger.py
│   └── review.py
│
├── gui/
│   ├── main_window.py
│   ├── queue_view.py
│   ├── settings_view.py
│   └── review_view.py
│
├── utils/
│   ├── files.py
│   ├── logging.py
│   ├── system.py
│   └── naming.py
│
├── config/
│   └── settings.json
│
├── tests/
│
├── requirements.txt
│
└── README.md
```

The processing engine should remain independent from the GUI.

This allows the processing system to be tested from the command line before the GUI is developed.

---

# 21. Core Components

| Component | Responsibility |
|---|---|
| Processor | Controls the complete video-processing lifecycle |
| FFmpeg Manager | Extracts audio and merges subtitles |
| Speech Engine | Runs Whisper/WhisperX transcription |
| Translation Engine | Converts source transcript to English |
| SRT Generator | Creates/validates SRT files |
| File Manager | Handles input/output/temporary/backup files |
| Queue Manager | Handles sequential batch processing |
| Review Manager | Tracks success/failure/retry decisions |
| Configuration Manager | Stores user settings |
| Logger | Records processing events and errors |
| GUI | Provides user interaction |

---

# 22. Temporary File Management

Temporary files shall be isolated per processing job.

Example:

```text
temp/
└── job_00003/
    ├── audio.m4a
    ├── transcript.json
    ├── translated.json
    └── subtitles.srt
```

After successful processing:

- Temporary files should be deleted unless debugging mode is enabled.
- Backup files should remain if backup is enabled.

After failure:

- Debug artifacts may be retained according to configuration.
- Original video must remain untouched.

---

# 23. Logging

Each processing job should generate logs.

Example:

```text
[18:32:10] Job started
[18:32:12] Input validated
[18:33:04] Audio extraction completed
[18:38:21] Speech recognition completed
[18:39:10] Translation completed
[18:39:11] SRT generated
[18:39:15] Subtitle mux completed
[18:39:16] Ready for review
```

Errors should include:

- File name.
- Processing stage.
- Error message.
- Engine/model configuration.
- Whether retry is possible.

---

# 24. Safety Requirements

The following are mandatory:

### Original file protection

The application must never overwrite the original video.

### Failed output protection

Deleting a failed generated file must never delete the original.

### Backup safety

Backup files must not be deleted automatically unless the user explicitly configures such behavior.

### Cancellation

If processing is cancelled, the application must safely terminate child processes and leave the original input untouched.

### Crash recovery

A crash must not corrupt the original video.

---

# 25. Performance Requirements

The application is not initially expected to provide real-time transcription.

Processing speed will depend on:

- Video duration.
- Audio complexity.
- Whisper model.
- CPU performance.
- Translation method.
- Subtitle alignment requirements.

The priority order is:

1. Correctness.
2. Reliability.
3. Low memory usage.
4. Processing speed.

Parallel processing is explicitly not a first-release priority.

---

# 26. Android Future Architecture

The user's Oppo A15 has:

- MediaTek Helio P35
- 8 CPU cores
- PowerVR GE8320 GPU
- 3 GB RAM
- Approximately 1.5 GB RAM available for normal use
- Android / ColorOS

The phone should **not** be treated as the primary WhisperX processing device in the initial version because of its limited available memory.

However, future versions may support an Android-based server.

Potential architecture:

```text
              Windows Application
                      │
                      │ HTTP / Wi-Fi
                      ▼
              Android Processing Server
                      │
               ┌──────┴──────┐
               │             │
             FFmpeg      Lightweight Tasks
               │
               ▼
            Results
```

Potential future uses:

- Remote file transfer.
- Remote processing control.
- Status API.
- Lightweight FFmpeg processing.
- Storage server.
- Remote GUI.
- Alternative transcription backend if hardware testing proves practical.

Android support is therefore a **future architecture consideration**, not an MVP requirement.

---

# 27. Alternative Solutions Considered

## Subtitle Edit

**Why considered:**  
Already provides speech-to-text, WhisperX integration, SRT generation, and subtitle editing.

**Why build our own:**  
The objective is to automate the complete personal workflow, including batch processing, backups, naming, review, retry, and cleanup.

---

## Online subtitle-generation services

**Advantages:**

- Easy to use.
- Often powerful hardware on the server.
- No local model installation.

**Disadvantages:**

- Paid plans.
- Free-duration limitations.
- Internet dependency.
- Potential privacy concerns.
- Less control over processing.

---

## Completely manual FFmpeg + Subtitle Edit workflow

**Advantages:**

- Already works.
- Maximum control.

**Disadvantages:**

- Repetitive.
- Time-consuming.
- Difficult to batch.
- Requires repeated manual file handling.
- Failed videos require repeated manual work.

---

## Cloud-only architecture

Not selected for the initial design because the application is intended to be local-first and free from mandatory cloud-processing costs.

---

# 28. Development Strategy

Development shall proceed incrementally.

## Milestone 1 — Processing Prototype

Build a command-line application capable of:

```text
MP4
 ↓
FFmpeg
 ↓
Audio
 ↓
WhisperX
 ↓
SRT
 ↓
FFmpeg
 ↓
cc.mp4
```

Test using known working videos.

---

## Milestone 2 — Backup and File Management

Implement:

- Backup directory.
- Temporary directories.
- Safe output naming.
- Original-file protection.
- Cleanup.

---

## Milestone 3 — Batch Processing

Implement:

- Folder selection through CLI.
- Sequential processing.
- Queue.
- Job status.
- Error isolation.

One failed video must not stop the remaining queue.

---

## Milestone 4 — Translation

Implement:

- Language detection.
- English transcription.
- Non-English transcription.
- Translation provider abstraction.
- English SRT generation.

---

## Milestone 5 — Review System

Implement:

- Open generated video.
- Success.
- Failed.
- Retry.
- Failed output deletion.

---

## Milestone 6 — Windows GUI

Implement a PySide6-based GUI around the tested processing engine.

The GUI should not contain the core processing logic.

---

## Milestone 7 — Packaging

Package the application into a Windows executable.

Potential packaging technology:

- PyInstaller or equivalent.

The final goal is:

```text
AutoSubtitleGenerator.exe
```

so the application can be used without manually launching Python.

---

## Milestone 8 — Optimization

Measure actual:

- CPU usage.
- RAM usage.
- Processing time.
- Temporary disk usage.
- Model performance.

Optimization decisions should be based on measurements from the user's hardware rather than assumptions.

---

# 29. Testing Strategy

Testing shall use at least three categories of videos.

### Test A — Known successful English video

Purpose:

- Verify basic transcription.
- Verify SRT timing.
- Verify muxing.

### Test B — Foreign-language video

Purpose:

- Verify language detection.
- Verify transcription.
- Verify English translation.
- Verify final subtitle output.

### Test C — Known problematic video

Purpose:

- Test synchronization problems.
- Test retry behavior.
- Test alternative processing configurations.
- Test failure handling.

The known problematic third video should remain part of the regression test collection.

A software change should not be considered successful if it fixes one video while breaking previously successful cases.

---

# 30. Acceptance Criteria for MVP

The MVP will be considered functional when it can:

- Accept a video file.
- Extract audio automatically.
- Run the selected speech-recognition engine.
- Generate an English SRT.
- Merge the SRT into a new MP4.
- Add `cc` to the output filename.
- Preserve the original.
- Back up audio and SRT when enabled.
- Process multiple videos sequentially.
- Continue after an individual video fails.
- Allow the user to mark a generated video as successful or failed.
- Delete only the failed generated copy.
- Keep the original video intact.
- Log processing errors.
- Run successfully on the target 6 GB RAM laptop for supported configurations.

---

# 31. Open Questions

The following decisions remain intentionally open:

1. Which WhisperX configuration provides the best quality/performance on the Pentium B950?
2. Should `tiny.en` remain the default or should another model be used for multilingual input?
3. Which translation engine should be used?
4. Should translation be local, online, or configurable?
5. How should automatic subtitle-quality detection be implemented?
6. Should synchronization correction be added?
7. Should Whisper.cpp/Faster-Whisper be implemented as fallback engines?
8. Should the user be able to select a different media player?
9. Should the application retain failed SRT/audio artifacts automatically?
10. Should Android processing be implemented after the Windows version is stable?
11. Should the application support formats beyond MP4 in the first release?
12. Should subtitles be soft-muxed only, or should hardcoded/burned subtitles become a future option?

---

# 32. Recommended Initial Technology Stack

| Area | Technology |
|---|---|
| Language | Python |
| GUI | PySide6 |
| Video processing | FFmpeg |
| Speech recognition | WhisperX |
| Initial model | tiny / tiny.en depending on language workflow |
| Subtitle format | SRT |
| Translation | Pluggable provider |
| Configuration | JSON initially |
| Logging | Python logging |
| Packaging | PyInstaller |
| Development assistance | Antigravity CLI |
| Testing | pytest |
| Version control | Git |

---

# 33. Development Principle

The project shall follow this principle:

> **Automate the repetitive work, but keep the user in control of quality decisions.**

The application should not assume that an AI-generated subtitle is correct simply because the model completed successfully.

The processing pipeline therefore ends with:

```text
Generate
   ↓
Merge
   ↓
Review
   ↓
Human decision
```

rather than:

```text
Generate
   ↓
Automatically declare success
```

This is especially important because speech recognition and subtitle synchronization can vary substantially between videos.

---

# 34. Initial Decision

The recommended implementation strategy is:

**Build the processing engine first, then build the GUI around it.**

The first implementation should not attempt to create the complete Windows application.

The first prototype should prove:

```text
One MP4
   ↓
FFmpeg
   ↓
Audio
   ↓
WhisperX
   ↓
English SRT
   ↓
FFmpeg
   ↓
"filename cc.mp4"
```

The prototype should then be tested against:

1. A known successful English video.
2. A non-English video.
3. The known problematic third video.

Only after this pipeline is reliable should batch processing, review controls, and GUI development begin.

This approach minimizes development risk and allows resource usage and subtitle quality to be measured on the actual target hardware.