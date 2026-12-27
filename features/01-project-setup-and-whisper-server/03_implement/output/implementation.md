# Implementation Summary — Feature 1.1: Project Setup & Local whisper-server Verification

## Files Created / Modified
- `.gitignore` — Ignores `.venv/`, `bin/whisper/`, `models/`, Python caches, and temporary artifacts.
- `requirements.txt` — Runtime dependencies (`sounddevice`, `numpy`, `pynput`, `requests`, `pyperclip`).
- `requirements-dev.txt` — Dev/test dependencies (`-r requirements.txt`, `pytest`).
- `pyproject.toml` — Configures `pytest` with `pythonpath = ["src", "."]` and `testpaths = ["tests"]`.
- `src/whisper_app/__init__.py` — Exports client constants, `TranscriptionError`, and WAV/transcription functions.
- `src/whisper_app/client.py` — Loopback-guarded HTTP client targeting `http://127.0.0.1:8765/inference`, in-memory 16 kHz mono WAV generator (`io.BytesIO`), WAV file loader, and structured error handling.
- `scripts/test_transcribe.py` — CLI verification script supporting optional `--wav`, `--url`, and `--timeout`.
- `docs/whisper-server-setup.md` — Step-by-step Windows PowerShell commands to download `whisper-server.exe` and `ggml-small.en-q5_1.bin`, launch strictly bound to `--host 127.0.0.1 --port 8765`, and verify via `curl.exe` or Python.
- `_shared/tech-stack.md` & `_shared/engineering-standards.md` — Aligned local server references to `http://127.0.0.1:8765`.
- `tests/test_project_setup.py` & `tests/test_transcribe_client.py` — Automated headless `pytest` tests covering AC-1 through AC-6.

## Virtual Environment & Dependencies
Created isolated `.venv` at workspace root (`py -m venv .venv`) and installed `requirements-dev.txt` via `.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt`:
- `sounddevice==0.5.6`, `numpy==2.5.5`, `pynput==1.8.2`, `requests==2.34.2`, `pyperclip==1.11.0`, `pytest==9.2.0`.

## How to Run Locally
1. Follow `docs/whisper-server-setup.md` to download `whisper-server.exe` + `ggml-small.en-q5_1.bin` and start `whisper-server` on `127.0.0.1:8765`.
2. Run the quick Python check:
   ```powershell
   .\.venv\Scripts\python.exe .\scripts\test_transcribe.py
   ```
   Or with a specific clip:
   ```powershell
   .\.venv\Scripts\python.exe .\scripts\test_transcribe.py --wav path\to\sample.wav
   ```
3. Run the automated test suite:
   ```powershell
   .\.venv\Scripts\python.exe -m pytest -v
   ```
