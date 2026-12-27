# Implementation Summary — Feature 1.4: Connect PTT to Local whisper-server

## Files Created / Modified
- `src/whisper_app/ptt.py` — Added `clean_transcript()`, `create_transcription_handler()` (non-blocking daemon worker thread posting in-memory WAV bytes to `http://127.0.0.1:8765/inference` via `whisper_app.client.transcribe_wav_bytes`, handling timeouts/connection errors cleanly, stripping/normalizing whitespace, filtering `[BLANK_AUDIO]`, and forwarding to optional `on_transcript`), and enabled transcription by default in `ptt.main()` with `--url`, `--timeout`, and `--no-transcribe`.
- `src/whisper_app/__init__.py` — Exported `DEFAULT_TRANSCRIBE_TIMEOUT`, `clean_transcript`, and `create_transcription_handler`.
- `tests/test_ptt_transcription.py` — 6 headless `pytest` tests covering AC-1 through AC-6 (whitespace/blank filtering, end-to-end hold->release->tap->POST flow, timeout/connection recovery, non-blocking background thread dispatch, and CLI flags).

## Dependencies Added
None (reuses `requests` and `whisper_app.client` already in `.venv` and `src/`).

## How to Run Locally
1. Ensure `whisper-server.exe` is running on `127.0.0.1:8765`:
   ```powershell
   .\bin\whisper\Release\whisper-server.exe -m .\models\ggml-small.en-q5_1.bin --host 127.0.0.1 --port 8765
   ```
2. Start Whisper push-to-talk with live transcription:
   ```powershell
   .\.venv\Scripts\python.exe .\src\whisper_app\ptt.py
   ```
   - Hold Right Ctrl for **1.5s** -> speak -> tap Right Ctrl to stop -> transcript prints in the terminal.
   - Optional flags: `--timeout 30`, `--hold-seconds 1.5`, `--no-transcribe`.
3. Run automated tests:
   ```powershell
   .\.venv\Scripts\python.exe -m pytest -v
   ```
