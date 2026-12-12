### 💡 The Basic Idea                                                                                                
                                                                                                                       
  The goal is to build a local-first, automated Windows application that generates English subtitles for videos. It    
  replaces a manual workflow (extracting audio, running Whisper, generating an SRT, and merging) with an automated     
  pipeline.                                                                                                            
                                                                                                                       
  Key Characteristics:                                                                                                 
                                                                                                                       
  • Pipeline: Video Input → Extract Audio (FFmpeg) → Speech-to-Text & Translation (WhisperX) → Generate .srt → Merge   
  into a new video copy ([Filename] cc.mp4).                                                                           
  • Safety First: The original video file must never be modified or deleted.                                           
  • Human-in-the-loop: The app won't assume AI perfection. After generation, it prompts the user to review the video   
  and mark it as Success, Failed (deletes the generated file), or Retry.                                               
  • Hardware-Constrained: It must run locally on a low-end machine (Intel Pentium B950, 6GB RAM, no dedicated GPU).    
  ──────                                                                                                               
  ### 🏗 Proposed Build Plan                                                                                            
                                                                                                                       
  We should follow the incremental development strategy outlined in the document (Section 28), separating the core     
  processing engine from the GUI.                                                                                      
                                                                                                                       
  #### Phase 1: Core Engine (CLI Prototype)                                                                            
                                                                                                                       
  1. Basic Pipeline (Milestone 1): Write a Python script that takes a single hardcoded MP4 path, uses subprocess to    
  call FFmpeg (extract audio), passes the audio to WhisperX (using tiny.en), saves the .srt, and uses FFmpeg again to  
  mux it into a new file.                                                                                              
  2. File & Temp Management (Milestone 2): Implement robust file handling. Create isolated temporary directories for   
  each job (e.g., temp/job_001/) to prevent file collisions, and implement safe naming (cc, cc (1)).                   
  3. Translation Layer (Milestone 4): Create an abstract translation interface. Since the hardware is weak, we should  
  test if Whisper's built-in translation is sufficient, or if we need a lightweight local model (like Argos Translate) 
  or an online API fallback.                                                                                           
                                                                                                                       
  #### Phase 2: Batch & Queue System                                                                                   
                                                                                                                       
  4. Queue Management (Milestone 3): Implement sequential batch processing. Allow the engine to accept a directory,    
  discover videos, and process them one by one. Crucially, if one video fails, the app must catch the error and        
  continue to the next one.                                                                                            
  5. Review Logic (Milestone 5): Build the logic that handles post-processing actions (Keep, Delete, Retry, Backup).   
                                                                                                                       
  #### Phase 3: GUI & Packaging                                                                                        
                                                                                                                       
  6. PySide6 Interface (Milestone 6): Build the graphical user interface. Connect it to the core engine using          
  signals/slots or a background worker thread so the UI doesn't freeze during the heavy Whisper processing.            
  7. Testing & Optimization (Milestone 8): Test against the three specific video types (English, Foreign, Problematic) 
  and measure actual CPU/RAM usage on the target hardware.                                                             
  8. Executable Packaging (Milestone 7): Use PyInstaller to bundle Python, FFmpeg, WhisperX, and all dependencies into 
  a standalone .exe for easy launching.                                                                                
  ──────                                                                                                               
  ### ⚠ Main Issues & Challenges We Will Face                                                                          
                                                                                                                       
  Given the requirements, here are the biggest technical hurdles:                                                      
                                                                                                                       
  1. Severe Hardware Limitations (The Biggest Challenge)                                                               
                                                                                                                       
  • CPU & RAM: The Intel Pentium B950 is a very old, weak dual-core processor, and 6GB of RAM is restrictive. Running  
  AI models (even tiny ones) will be extremely slow. We will need to monitor memory usage closely to prevent the app   
  from crashing the OS.                                                                                                
  • WhisperX on CPU: WhisperX is optimized for GPUs. We need to ensure we can install a CPU-only version of PyTorch and
  CTranslate2 (which WhisperX uses under the hood) that works on this specific CPU architecture.                       
                                                                                                                       
  2. Local Translation Overhead                                                                                        
                                                                                                                       
  • The document requires translating foreign audio to English. Using Whisper's built-in translate task is the most    
  efficient route. If we try to run a separate local translation model (like MarianMT) alongside Whisper, we will      
  likely run out of memory.                                                                                            
                                                                                                                       
  3. Dependency & Packaging Bloat                                                                                      
                                                                                                                       
  • Bundling PyTorch, PySide6, FFmpeg binaries, and Whisper models into a single .exe using PyInstaller will result in 
  a massive file size (easily 2GB+).                                                                                   
  • PyInstaller can sometimes struggle with finding all PyTorch DLLs and dynamically loaded libraries, requiring custom
  .spec file configurations.                                                                                           
                                                                                                                       
  4. Subtitle Synchronization                                                                                          
                                                                                                                       
  • Whisper can sometimes hallucinate text or mess up timestamps during long periods of silence or background noise.   
  While WhisperX includes word-level alignment to fix this, the alignment models (Wav2Vec2) add extra RAM overhead. We 
  may have to disable word-level alignment to save memory, which could impact timing accuracy.                         
                                                                                                                       
  5. Subprocess Management (FFmpeg)                                                                                    
                                                                                                                       
  • Managing FFmpeg through Python subprocess can be tricky. We need to ensure that if the user clicks "Cancel" or     
  closes the app, the FFmpeg processes are cleanly killed and don't remain running as orphaned background tasks eating 
  up CPU.                                                                                                              
                                                                                                                       
  Would you like to start building Milestone 1 (the basic CLI prototype pipeline) as the first step? 