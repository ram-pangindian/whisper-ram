# Implementation Summary — Feature 1.2: In-Memory Audio Recorder

## Files Created / Modified
- `src/whisper_app/audio.py` — Thread-safe, RAM-only 16 kHz mono 16-bit PCM `AudioRecorder` (`start()`, `stop() -> io.BytesIO`, `close()`, `is_recording`), `encode_pcm_to_wav_bytes()`, `inspect_wav_bytes()`, `record_seconds()`, lazy `sounddevice.InputStream` factory, RAM safety cap (`max_duration_seconds=300.0`), and standalone 3-second CLI test block (`--seconds`, `--device`, `--transcribe`, `--url`).
- `src/whisper_app/__init__.py` — Exported `AudioCaptureError`, `AudioRecorder`, `encode_pcm_to_wav_bytes`, `inspect_wav_bytes`, `record_seconds`, and defaults.
- `tests/test_audio_recorder.py` — 10 headless `pytest` unit tests using `FakeInputStream` covering AC-1 through AC-6.

## Dependencies Added
None (reuses `sounddevice`, `numpy`, and stdlib `wave`/`io`/`threading` already installed in `.venv`).

## How to Run Locally
Standalone 3-second microphone capture test (RAM-only, no files written):
```powershell
.\.venv\Scripts\python.exe .\src\whisper_app\audio.py
```
Capture 3 seconds and immediately transcribe via local `whisper-server` on `127.0.0.1:8765`:
```powershell
.\.venv\Scripts\python.exe .\src\whisper_app\audio.py --transcribe
```
Automated test suite:
```powershell
.\.venv\Scripts\python.exe -m pytest -v
```
