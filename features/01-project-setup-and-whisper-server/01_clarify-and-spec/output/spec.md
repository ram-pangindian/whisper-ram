# Specification — Feature 1.1: Project Setup & Local whisper-server Verification

## Goal
Establish the foundational Whisper project directory structure, an isolated Python virtual environment (`.venv`) with pinned/declared dependencies, step-by-step Windows PowerShell instructions to download and run `whisper-server` with `ggml-small.en-q5_1.bin` bound strictly to `127.0.0.1:8765`, and a quick `curl.exe` + Python transcription verification workflow.

## User Stories / Behavior
1. **Project bootstrap:** As a developer, I have a clean, standard project layout (`src/whisper_app/`, `tests/`, `scripts/`, `docs/`, plus gitignored `.venv/`, `bin/whisper/`, and `models/`) so subsequent push-to-talk features build on a consistent foundation.
2. **Isolated Python environment:** As a developer, I can create and activate `.venv` and install runtime dependencies from `requirements.txt` (`sounddevice`, `numpy`, `pynput`, `requests`, `pyperclip`) and test dependencies from `requirements-dev.txt` (`pytest`) without polluting system Python.
3. **Local `whisper-server` setup & launch:** As a user on Windows, I can follow step-by-step PowerShell commands in `docs/whisper-server-setup.md` to download the prebuilt `whisper.cpp` Windows release binary (`whisper-server.exe`) into `bin/whisper/`, download `ggml-small.en-q5_1.bin` into `models/`, and start `whisper-server` bound strictly to `--host 127.0.0.1 --port 8765` (never `0.0.0.0`).
4. **Quick transcription verification:** As a user, I can confirm `whisper-server` is running and transcribing locally via either:
   - a copy-pasteable `curl.exe` command targeting `http://127.0.0.1:8765/inference`, or
   - a Python CLI verification script (`scripts/test_transcribe.py`) backed by a reusable client module in `src/whisper_app/` that sends a 16 kHz mono WAV clip (either a user-specified `.wav` path or an automatically generated 16 kHz mono WAV sample) and displays the returned transcript text—or a clear, actionable error message if the server is unreachable or returns an error.
5. **Consistent workspace defaults:** Workspace shared docs (`_shared/tech-stack.md`, `_shared/engineering-standards.md`) reflect `http://127.0.0.1:8765` as the standard local inference endpoint.

## Acceptance Criteria
- **AC-1 (Folder structure & `.gitignore`):**
  - Directories `src/whisper_app/`, `tests/`, `scripts/`, and `docs/` exist with appropriate package initialization (`src/whisper_app/__init__.py`).
  - `.gitignore` ignores `.venv/`, `bin/whisper/`, `models/`, `__pycache__/`, `.pytest_cache/`, and temporary audio files so binaries/models/venvs are never committed.
- **AC-2 (Virtual environment & dependencies):**
  - `requirements.txt` lists `sounddevice`, `numpy`, `pynput`, `requests`, and `pyperclip`.
  - `requirements-dev.txt` lists `pytest` (and references/complements `requirements.txt`).
  - `.venv` is created at the workspace root and has all packages from `requirements.txt` and `requirements-dev.txt` installed and importable via `.\.venv\Scripts\python.exe`.
- **AC-3 (`whisper-server` setup guide):**
  - `docs/whisper-server-setup.md` provides complete, copy-pasteable Windows PowerShell commands to:
    1. Download and extract the prebuilt Windows `whisper.cpp` release containing `whisper-server.exe` into `bin/whisper/` (with an optional note for CUDA/GPU builds).
    2. Download `ggml-small.en-q5_1.bin` from Hugging Face (`ggerganov/whisper.cpp`) into `models/ggml-small.en-q5_1.bin`.
    3. Start `whisper-server.exe` bound strictly to `--host 127.0.0.1 --port 8765` with `-m models\ggml-small.en-q5_1.bin`.
    4. Run a `curl.exe` POST test against `http://127.0.0.1:8765/inference` and the Python verification script `scripts/test_transcribe.py`.
- **AC-4 (Reusable Python transcription client & verification script):**
  - A module in `src/whisper_app/` exposes:
    - a function to build/load a 16 kHz mono 16-bit PCM WAV byte buffer (`io.BytesIO` or file path),
    - a function to POST WAV bytes to `http://127.0.0.1:8765/inference` (configurable URL/timeout, defaulting to `http://127.0.0.1:8765/inference`) and parse the JSON `text` field,
    - clear custom exception/error handling for unreachable server (`ConnectionError`), timeouts, non-200 HTTP responses, malformed JSON, and missing audio files.
  - `scripts/test_transcribe.py` accepts an optional `--wav <path>` and `--url <url>` argument, defaults to generating a short 16 kHz mono WAV clip in memory when `--wav` is omitted, invokes the client, prints the transcript on success (exit code 0), and prints a clear error message on failure (non-zero exit code).
- **AC-5 (Localhost-only enforcement & shared docs alignment):**
  - The client validates or defaults strictly to `127.0.0.1:8765` (rejecting non-loopback hosts by default so audio never accidentally leaves the machine).
  - `_shared/tech-stack.md` and `_shared/engineering-standards.md` are updated from `127.0.0.1:8080` to `127.0.0.1:8765`.
- **AC-6 (Automated headless tests):**
  - `tests/` contains `pytest` unit tests covering WAV generation/loading, successful `/inference` transcription parsing, localhost-only URL guard, missing file handling, connection error/timeout/HTTP error handling, and CLI exit codes—all running headlessly via `.\.venv\Scripts\python.exe -m pytest -v` with `requests` mocked (no live `whisper-server` or microphone required).

## Non-Goals
- Global push-to-talk hotkey listener (`pynput` wiring).
- Live microphone recording (`sounddevice` capture loop).
- Clipboard copy (`pyperclip`) or daily Markdown note appending.
- System tray icon (`pystray` / `Pillow`).
- Automatically downloading the ~190 MB `ggml-small.en-q5_1.bin` model or `whisper-server.exe` during automated implementation or tests.

## Constraints
- **Offline & local-only:** All inference requests must target loopback (`127.0.0.1` / `localhost`) only; `whisper-server` launch commands must explicitly bind `--host 127.0.0.1 --port 8765`.
- **Virtual environment isolation:** All Python dependencies must be installed exclusively inside `.venv` at the workspace root.
- **No admin rights required:** All setup commands, `.venv` creation, server execution, and verification scripts must work as a standard Windows desktop user.
- **RAM-first audio handling:** Generated sample audio for verification is built in memory (`io.BytesIO`) without requiring temp files on disk.
