# Changelog

All notable changes to Whisper are documented here. Updated during stage `05_release-and-retro` of each completed feature.

## Unreleased

- **Feature 1.4 (PTT -> Local `whisper-server` Integration):** Connected `src/whisper_app/ptt.py` to `http://127.0.0.1:8765/inference` via non-blocking background worker threads (`create_transcription_handler`), added whitespace normalization and `[BLANK_AUDIO]` filtering (`clean_transcript`), clean timeout/connection error handling, optional `on_transcript` hook, CLI flags (`--url`, `--timeout`, `--no-transcribe`), and 10 headless `pytest` test cases.
- **Feature 1.3 (Push-to-Talk Hotkey Listener):** Added `src/whisper_app/ptt.py` with `PushToTalkListener` (hold Right Ctrl for 1.5s to start recording into RAM, release to keep recording hands-free, tap Right Ctrl again to stop and log WAV buffer size), OS key-repeat spam protection, lazy `pynput` loading without admin privileges, graceful `Ctrl+C` shutdown, and 9 headless `pytest` unit tests.
- **Feature 1.2 (In-Memory Audio Recorder):** Added `src/whisper_app/audio.py` with thread-safe, RAM-only `AudioRecorder` (`start()` / `stop() -> io.BytesIO` / `close()`), 16 kHz mono 16-bit PCM WAV encoding (`encode_pcm_to_wav_bytes`), `record_seconds()` helper, 5-minute RAM safety cap, standalone 3-second mic capture CLI (with optional `--transcribe`), and 10 headless `pytest` unit tests.
- **Feature 1.1 (Project Setup & Local `whisper-server` Verification):** Added project structure (`src/whisper_app/`, `tests/`, `scripts/`, `docs/`), `.gitignore`, isolated `.venv` with `requirements.txt` (`sounddevice`, `numpy`, `pynput`, `requests`, `pyperclip`) and `requirements-dev.txt` (`pytest`), Windows PowerShell setup/run guide for `whisper-server` with `ggml-small.en-q5_1.bin` bound strictly to `127.0.0.1:8765`, loopback-guarded Python transcription client + `scripts/test_transcribe.py` verification CLI, and 23 headless `pytest` tests.
- Initialized ICM Agile SDLC workspace structure.
