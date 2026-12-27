# Design — Feature 1.4: Connect PTT to Local whisper-server

## 1. Files to Create or Modify

| Path | Action | Purpose |
|---|---|---|
| `src/whisper_app/ptt.py` | Modify | Add `clean_transcript()`, `create_transcription_handler()`, background worker dispatch, and wire default transcription (`--url`, `--timeout`, `--no-transcribe`) into `ptt.main()` |
| `src/whisper_app/__init__.py` | Modify | Export `clean_transcript` and `create_transcription_handler` |
| `tests/test_ptt_transcription.py` | Create | Headless `pytest` suite covering AC-1 through AC-6 with mocked `http_post` and deterministic task runner |

No new third-party dependencies are required (`requests` and `whisper_app.client` are already in `.venv` and `src/`).

---

## 2. Module Interfaces & Data Flow

### Additions to `src/whisper_app/ptt.py`

```python
DEFAULT_TRANSCRIBE_TIMEOUT = 30.0

def clean_transcript(text: str) -> str: ...

def _default_task_runner(fn: Callable[[], None]) -> threading.Thread: ...

def create_transcription_handler(
    *,
    server_url: str = DEFAULT_SERVER_URL,
    timeout: float = DEFAULT_TRANSCRIBE_TIMEOUT,
    on_transcript: Callable[[str], None] | None = None,
    log_fn: Callable[[str], None] = print,
    http_post: Callable[..., Any] | None = None,
    task_runner: Callable[[Callable[[], None]], Any] | None = None,
) -> Callable[[io.BytesIO], None]: ...
```

### Data Flow
1. User holds Right Ctrl for 1.5s -> `PushToTalkListener` starts `AudioRecorder` -> user speaks -> user taps Right Ctrl -> `PushToTalkListener._stop_recording()` calls `recorder.stop()`, logs `[PTT] Recording stopped (buffer: <N> bytes).`, and invokes `on_recording_complete(wav_buffer)`.
2. `create_transcription_handler(...)` returns a callback `handle_recording(wav_buffer)`:
   - Snapshots `raw_bytes = wav_buffer.getvalue()` (so the worker owns immutable bytes in RAM; zero disk I/O).
   - Logs `[PTT] Transcribing...` immediately.
   - Dispatches `_worker()` via `task_runner` (default: daemon `threading.Thread` so `pynput`'s callback thread returns immediately without blocking).
3. Inside `_worker()`:
   - Calls `transcribe_wav_bytes(raw_bytes, server_url=server_url, timeout=timeout, http_post=http_post)`.
   - On `TranscriptionError` (timeout, `ConnectionError`, HTTP error, invalid JSON, or non-loopback URL): logs `[PTT] Transcription error: <exc>` and returns safely.
   - Normalizes text with `clean_transcript(raw_text)`:
     - `" ".join(raw_text.split())` strips leading/trailing whitespace and collapses internal newlines/extra spaces.
     - Treats `""` and `"[BLANK_AUDIO]"` (case-insensitive) as `""`.
   - If empty: logs `[PTT] Transcript: <empty>` and skips `on_transcript`.
   - If non-empty: logs `[PTT] Transcript: <cleaned>` and calls `on_transcript(cleaned)` (catching/logging any callback exception).

### CLI Updates in `ptt.main(...)`
- New CLI flags:
  - `--url` (default `http://127.0.0.1:8765/inference`)
  - `--timeout` (default `30.0` seconds; validated `> 0`)
  - `--no-transcribe` (flag; disables HTTP transcription for mic-only debugging)
- New optional injectable keyword arguments on `main(...)` for headless testing:
  - `http_post`, `task_runner`, `on_transcript`
- Default `main()` wires `on_recording_complete=create_transcription_handler(...)` unless `--no-transcribe` is set, and logs the active mode in the startup banner.

---

## 3. Threading, Error Handling & Edge Cases

| Case | Behavior |
|---|---|
| Slow CPU inference on `whisper-server` | Runs on daemon worker thread; `pynput` hotkey listener remains completely unblocked |
| `requests.Timeout` / `requests.ConnectionError` / HTTP 500 / malformed JSON | Caught as `TranscriptionError`, logged as `[PTT] Transcription error: ...`, listener stays alive for next dictation |
| Non-loopback `--url` (e.g. `http://192.168.1.5:8765/inference`) | Rejected by `transcribe_wav_bytes` loopback guard and logged cleanly as `TranscriptionError` |
| Extra whitespace, leading spaces, or `\n` in server output | Normalized to single-spaced trimmed string by `clean_transcript()` |
| Pure silence (`""`, `"   \n"`, `"[BLANK_AUDIO]"`) | Logs `[PTT] Transcript: <empty>`; `on_transcript` is NOT called |
| Exception inside downstream `on_transcript` callback | Logged cleanly without crashing worker or listener |
| `--timeout <= 0` | Logs error and returns exit code `1` before starting listener |
| Existing `PushToTalkListener` callers/tests | 100% backward-compatible (no breaking signature changes) |

---

## 4. Automated Test Plan (`tests/test_ptt_transcription.py`)

All tests run headlessly via `.\.venv\Scripts\python.exe -m pytest -v` with mocked `http_post` and injectable `task_runner` (no live `whisper-server`, mic, or OS keyboard hooks):

- `test_clean_transcript_strips_whitespace_and_filters_blank_audio` (AC-3): verifies leading/trailing spaces, `\n`/`\t` collapsing, empty string, and `[BLANK_AUDIO]` (case-insensitive).
- `test_ptt_stop_posts_ram_wav_and_prints_trimmed_transcript` (AC-1, AC-3): full `PushToTalkListener` hold -> release -> tap flow wired to `create_transcription_handler`, verifies multipart POST to `http://127.0.0.1:8765/inference`, `[PTT] Transcribing...`, `[PTT] Transcript: hello world`, and `on_transcript("hello world")`.
- `test_blank_audio_logs_empty_and_skips_on_transcript` (AC-3): server returns `{"text": "  [BLANK_AUDIO]\n"}`, asserts `[PTT] Transcript: <empty>` and `on_transcript` not called.
- `test_timeout_and_connection_error_logged_cleanly_and_listener_recovers` (AC-4): first dictation hits `requests.Timeout`, second hits `requests.ConnectionError`, third succeeds — verifies errors logged cleanly and listener keeps working.
- `test_default_task_runner_dispatches_non_blocking_background_thread` (AC-2): uses default `task_runner=None` with a `threading.Event`-gated fake `http_post` to prove `handle_recording()` returns immediately before HTTP finishes, then completes cleanly on the worker thread.
- `test_cli_main_enables_transcription_by_default_and_respects_no_transcribe` (AC-5): verifies `ptt.main(...)` posts to `http://127.0.0.1:8765/inference` with custom `--timeout` by default, skips HTTP when `--no-transcribe` is passed, and returns `1` on `--timeout 0`.
