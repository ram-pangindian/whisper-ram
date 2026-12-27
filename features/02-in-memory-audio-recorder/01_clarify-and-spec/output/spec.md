# Specification — Feature 1.2: In-Memory Audio Recorder

## Goal
Build a thread-safe, RAM-only microphone recording module (`src/whisper_app/audio.py`) using `sounddevice`, `numpy`, `wave`, and `io.BytesIO` that captures 16 kHz mono 16-bit PCM audio directly into memory and returns a valid WAV `BytesIO` buffer without writing any audio files to disk, complete with a standalone 3-second mic verification entrypoint.

## User Stories / Behavior
1. **Non-blocking push-to-talk capture:** As a developer integrating push-to-talk hotkeys, I can call `recorder.start()` on key press to begin streaming 16 kHz mono 16-bit PCM mic audio into RAM without blocking the caller, and call `recorder.stop()` on key release to close the stream cleanly and receive a rewound `io.BytesIO` WAV buffer ready for `whisper_app.client.transcribe_wav_bytes`.
2. **Fixed-duration capture helper:** As a developer or tester, I can call `record_seconds(duration=3.0)` to capture a fixed-duration clip directly into RAM and receive a `io.BytesIO` WAV buffer.
3. **Standalone 3-second microphone test:** As a user on Windows, I can run `.\.venv\Scripts\python.exe .\src\whisper_app\audio.py` to record 3 seconds from my default microphone into RAM, verify the WAV format (16 kHz, mono, 16-bit PCM), and inspect byte size, duration, and peak/RMS audio levels—optionally passing `--transcribe` to immediately transcribe the RAM buffer via `http://127.0.0.1:8765/inference`.
4. **Safe failure & resource cleanup:** If no microphone is available, the stream fails to open, or `start()`/`stop()` are called out of order, the module raises a clear `AudioCaptureError` without leaving dangling audio streams or crashing the host process.

## Acceptance Criteria
- **AC-1 (In-memory 16 kHz mono 16-bit PCM WAV output):**
  - `src/whisper_app/audio.py` encodes captured `int16` PCM audio chunks into an `io.BytesIO` WAV buffer (rewound to offset `0`) with `nchannels=1`, `sampwidth=2` (16-bit), and `framerate=16000`.
  - Zero temporary or output audio files are written to disk during capture or WAV encoding.
- **AC-2 (`AudioRecorder` non-blocking lifecycle):**
  - `AudioRecorder` supports `start()`, `stop() -> io.BytesIO`, `close()`, and `is_recording` property.
  - `start()` opens a `sounddevice.InputStream` (defaulting to `device=None`, overridable) with a thread-safe callback appending `int16` chunks into RAM.
  - `stop()` stops and closes the stream (even if encoding fails), resets recording state, and returns a valid rewound `io.BytesIO` WAV buffer containing all captured frames.
  - Calling `start()` while already recording or `stop()` while not recording raises `AudioCaptureError`.
  - Calling `close()` when idle is a safe no-op; calling `close()` while recording stops and releases the stream cleanly (graceful shutdown support).
- **AC-3 (RAM safety cap):**
  - `AudioRecorder` accepts `max_duration_seconds: float | None = 300.0` (must be `> 0` if set, otherwise `ValueError`).
  - Once buffered frames reach `int(max_duration_seconds * sample_rate)`, additional callback frames are trimmed/ignored so memory stays bounded.
- **AC-4 (Fixed-duration helper & error handling):**
  - `record_seconds(duration: float = 3.0, *, sample_rate: int = 16000, device: int | str | None = None, ...)` validates `duration > 0` (`ValueError` otherwise), records for `duration` seconds using `AudioRecorder`, and returns the `io.BytesIO` WAV buffer.
  - Any `sounddevice` / PortAudio errors on stream open, start, or stop are wrapped in `AudioCaptureError` with an actionable message, and the stream is always cleaned up.
- **AC-5 (Standalone 3-second test block):**
  - Running `src/whisper_app/audio.py` as `__main__` (and via a testable `main(argv)` function) records 3 seconds into RAM (configurable via `--seconds`), validates the WAV header in memory, and prints WAV size (bytes), duration (seconds), and peak/RMS level.
  - Passing `--transcribe` sends the in-memory WAV buffer to `http://127.0.0.1:8765/inference` via `whisper_app.client.transcribe_wav_bytes` and prints the transcript.
  - Errors (`AudioCaptureError`, `TranscriptionError`) print cleanly to `stderr` and return exit code `1`.
- **AC-6 (Automated headless tests):**
  - `tests/test_audio_recorder.py` verifies AC-1 through AC-5 headlessly via `.\.venv\Scripts\python.exe -m pytest -v` by injecting a fake/mock `InputStream` factory (no physical microphone, PortAudio DLL init, or live `whisper-server` required).

## Non-Goals
- Global hotkey listener wiring (`pynput`).
- Clipboard output (`pyperclip`) or daily Markdown note writing.
- System tray icon (`pystray` / `Pillow`).
- Voice activity detection (VAD), silence trimming, or noise suppression.
- Writing `.wav` recordings to disk.

## Constraints
- **RAM-first capture:** All audio frames and WAV encoding stay in memory (`numpy` arrays + `io.BytesIO`); never write temp audio files to disk.
- **Headless testability:** `sounddevice.InputStream` must be injectable/mockable so `pytest` runs deterministically without a microphone or loading PortAudio hardware sessions.
- **Thread safety:** Audio callbacks run on a PortAudio background thread while `start()`/`stop()`/`close()` run on caller threads; shared chunk buffers and state must be protected by a `threading.Lock`.
- **No admin rights required:** Works as a standard Windows desktop user inside `.venv`.
