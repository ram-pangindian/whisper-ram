# Implementation - Feature 3.1: Lightweight Audio Feedback Cues

## Files Created
- `src/whisper_app/feedback.py` — Pure-RAM `numpy` sine-wave cue synthesizer (`synthesize_tone`, `synthesize_cue`), headless `AudioFeedback` player (lazily imported non-blocking `sounddevice.play` with safe fallback), and standalone preview CLI (`--cue {all,start,success,error}`, `--volume`).
- `tests/test_feedback.py` — Headless `pytest` suite covering tone/cue synthesis, error fallback, `ptt.py` start/success/error/silence wiring, `--no-sound`, and standalone `feedback.py` CLI.

## Files Modified
- `src/whisper_app/ptt.py` — Added `on_error` hook to `PushToTalkListener`, `on_success`/`on_error` hooks to `create_transcription_handler()`, wired `AudioFeedback` into `main()` by default, and added `--no-sound` CLI flag.
- `src/whisper_app/__init__.py` — Exported `AudioFeedback`, `CUE_SPECS`, `DEFAULT_VOLUME`, `synthesize_cue`, and `synthesize_tone`.
- `tests/test_ptt_transcription.py`, `tests/test_output.py`, `tests/test_glossary.py` — Passed a no-op `play_fn` in existing `ptt.main()` tests so headless `pytest` never touches host audio output drivers.

## Dependencies Added
- None (`numpy` and `sounddevice` are already in `.venv`).

## How to Run Locally
1. Preview all three audio cues (`start`, `success`, `error`) without starting `whisper-server`:
   ```powershell
   .\.venv\Scripts\python.exe .\src\whisper_app\feedback.py
   ```
2. Run push-to-talk with audio cues enabled (default):
   ```powershell
   .\.venv\Scripts\python.exe .\src\whisper_app\ptt.py
   ```
3. Run push-to-talk muted:
   ```powershell
   .\.venv\Scripts\python.exe .\src\whisper_app\ptt.py --no-sound
   ```
