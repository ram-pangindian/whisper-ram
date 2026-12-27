# Implementation - Feature 2.2: Silence & Accidental-Tap Guards

## Files Created
- `scripts/start_whisper_server.ps1` — PowerShell launcher that runs `whisper-server.exe` bound strictly to `127.0.0.1:8765` with `--suppress-nst` and automatically enables `--vad -vm .\models\ggml-silero-v5.1.2.bin` when the Silero VAD model is present.
- `tests/test_silence_guards.py` — Headless `pytest` suite covering digital-mute detection (`is_silent_wav_bytes`), silent-audio skip in `ptt.py`, expanded silence-marker filtering, clipboard/Markdown preservation on empty results, 1.5s hold-to-start preservation, and VAD docs/launcher verification.

## Files Modified
- `docs/whisper-server-setup.md` — Added Silero VAD model (`models\ggml-silero-v5.1.2.bin`) download instructions, updated `whisper-server.exe` launch flags with `--vad -vm .\models\ggml-silero-v5.1.2.bin --suppress-nst`, and documented `.\scripts\start_whisper_server.ps1`.
- `src/whisper_app/audio.py` — Added `is_silent_wav_bytes()` to detect 0-frame or strictly all-zero PCM WAV buffers in RAM.
- `src/whisper_app/ptt.py` — Added `SILENCE_MARKERS` and expanded `clean_transcript()` to filter Whisper silence/non-speech markers; added `skip_silent_audio: bool = True` guard to `create_transcription_handler()` while preserving `DEFAULT_HOLD_TO_START_SECONDS = 1.5` (no 0.4s cutoff).
- `src/whisper_app/__init__.py` — Exported `is_silent_wav_bytes` and `SILENCE_MARKERS`.
- `tests/test_ptt_transcription.py` & `tests/test_glossary.py` — Updated existing HTTP/glossary handler test fixtures to use non-zero PCM WAV clips.

## Dependencies Added
- None.

## How to Run Locally
1. Download the ~885 KB Silero VAD model (one-time):
   ```powershell
   Invoke-WebRequest `
     -Uri "https://huggingface.co/ggml-org/whisper-vad/resolve/main/ggml-silero-v5.1.2.bin" `
     -OutFile "models\ggml-silero-v5.1.2.bin"
   ```
2. Start `whisper-server` with VAD + non-speech suppression:
   ```powershell
   .\scripts\start_whisper_server.ps1
   ```
3. Run push-to-talk as usual:
   ```powershell
   .\.venv\Scripts\python.exe .\src\whisper_app\ptt.py
   ```
