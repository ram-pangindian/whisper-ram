# Specification — Feature 1.4: Connect PTT to Local whisper-server

## Goal
Connect the push-to-talk hotkey listener (`src/whisper_app/ptt.py`) to the local `whisper-server` at `http://127.0.0.1:8765/inference` so every completed in-memory recording is posted non-blockingly via `requests`, timeouts and connection errors are handled cleanly without crashing the listener, extra whitespace is normalized/stripped, and the resulting transcript is printed in the terminal (and forwarded to an optional `on_transcript` hook).

## User Stories / Behavior
1. **End-to-end push-to-talk transcription:** As a user running `.\.venv\Scripts\python.exe .\src\whisper_app\ptt.py`, when I hold Right Ctrl for 1.5s, speak, and tap Right Ctrl to stop, Whisper immediately logs `[PTT] Transcribing...`, posts the in-memory WAV buffer to `http://127.0.0.1:8765/inference` on a background worker thread, strips/normalizes whitespace, and prints `[PTT] Transcript: <my spoken words>` in the terminal.
2. **Non-blocking hotkey responsiveness:** While `whisper-server` is running CPU inference, the `pynput` keyboard listener thread is never blocked.
3. **Clean timeout & failure handling:** If `whisper-server` is not running (`ConnectionError`), takes too long (`Timeout`), or returns an HTTP/JSON error, `ptt.py` logs a clear error message and stays alive so the next dictation works as soon as the server is available.
4. **Blank audio handling:** If `whisper-server` returns empty text or `[BLANK_AUDIO]`, `ptt.py` logs `[PTT] Transcript: <empty>` and does not fire `on_transcript`.
5. **Extensible output & debug mode:** Future features can pass `on_transcript(text: str)` to consume cleaned transcripts (for clipboard / daily `.md` notes), and users can pass `--no-transcribe` to test mic capture without `whisper-server`.

## Acceptance Criteria
- **AC-1 (WAV buffer posted to local `whisper-server`):**
  - On recording stop (when transcription is enabled), `ptt.py` posts the in-memory `io.BytesIO` WAV buffer to `http://127.0.0.1:8765/inference` (configurable via `server_url` / `--url`, strictly loopback-guarded via `whisper_app.client.transcribe_wav_bytes`).
  - Zero audio files are written to disk.
- **AC-2 (Non-blocking background dispatch):**
  - Transcription is dispatched asynchronously (defaulting to a daemon background worker thread, injectable for deterministic unit tests) so `_stop_recording()` returns immediately after logging `[PTT] Transcribing...`.
- **AC-3 (Whitespace normalization & blank audio filtering):**
  - Leading/trailing whitespace is stripped and internal newlines/consecutive spaces are collapsed to single spaces (`" ".join(text.split())`).
  - Non-empty transcripts (other than `[BLANK_AUDIO]`) are logged as `[PTT] Transcript: <text>` and passed to `on_transcript(text)` if provided.
  - Empty strings and `[BLANK_AUDIO]` (case-insensitive) are logged as `[PTT] Transcript: <empty>` and do not invoke `on_transcript`.
- **AC-4 (Timeout & error resilience):**
  - `requests.Timeout`, `requests.ConnectionError`, HTTP errors, and malformed JSON (surfaced as `TranscriptionError`) are caught, logged cleanly via `log_fn`, and never crash the listener or prevent subsequent recordings.
  - Request timeout is configurable (default `30.0` seconds, exposed via `--timeout`).
- **AC-5 (CLI integration):**
  - `ptt.main()` enables transcription by default (`--url` defaulting to `http://127.0.0.1:8765/inference`, `--timeout` defaulting to `30.0`, and `--no-transcribe` to disable HTTP calls).
  - Startup banner shows the target server URL (or mic-only mode when `--no-transcribe` is set).
- **AC-6 (Automated headless tests):**
  - `tests/test_ptt.py` (or a dedicated `tests/test_ptt_transcription.py`) verifies AC-1 through AC-5 headlessly via `.\.venv\Scripts\python.exe -m pytest -v` with mocked `http_post` and synchronous/fake task runner (no live `whisper-server`, mic, or real keyboard hooks).

## Non-Goals
- Copying transcripts to the clipboard (`pyperclip`).
- Appending transcripts to daily Markdown notes.
- System tray icon (`pystray` / `Pillow`) or glossary prompt injection.

## Constraints
- **Offline & loopback-only:** Reuses `whisper_app.client.transcribe_wav_bytes` so non-loopback URLs are rejected before any HTTP call.
- **Non-blocking listener:** HTTP calls must never run synchronously on `pynput`'s callback thread in production.
- **Backward compatibility:** Existing `PushToTalkListener` unit tests and `on_recording_complete(wav_buffer)` API continue to work without breaking.
