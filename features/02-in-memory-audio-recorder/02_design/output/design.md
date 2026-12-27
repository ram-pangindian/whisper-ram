# Design — Feature 1.2: In-Memory Audio Recorder

## 1. Files to Create or Modify

| Path | Action | Purpose |
|---|---|---|
| `src/whisper_app/audio.py` | Create | RAM-only 16 kHz mono 16-bit PCM `AudioRecorder`, WAV encoder, `record_seconds()`, WAV stats helper, and standalone 3-second CLI test block |
| `src/whisper_app/__init__.py` | Modify | Export `AudioCaptureError`, `AudioRecorder`, `encode_pcm_to_wav_bytes`, `record_seconds` |
| `tests/test_audio_recorder.py` | Create | Automated headless `pytest` suite covering AC-1 through AC-6 with a fake `InputStream` factory |

No new third-party dependencies are required (`sounddevice`, `numpy`, and stdlib `wave`, `io`, `threading` are already in `.venv`).

---

## 2. Module Interfaces & Data Flow

### `src/whisper_app/audio.py`

```python
DEFAULT_SAMPLE_RATE = 16000
DEFAULT_CHANNELS = 1
DEFAULT_MAX_DURATION_SECONDS = 300.0

class AudioCaptureError(Exception):
    """Raised when microphone capture fails or recorder lifecycle is misused."""

def encode_pcm_to_wav_bytes(
    frames: np.ndarray,
    *,
    sample_rate: int = DEFAULT_SAMPLE_RATE,
    channels: int = DEFAULT_CHANNELS,
) -> io.BytesIO: ...

def inspect_wav_bytes(wav_buffer: io.BytesIO) -> dict[str, float | int]: ...

class AudioRecorder:
    def __init__(
        self,
        *,
        sample_rate: int = DEFAULT_SAMPLE_RATE,
        channels: int = DEFAULT_CHANNELS,
        device: int | str | None = None,
        max_duration_seconds: float | None = DEFAULT_MAX_DURATION_SECONDS,
        stream_factory: Callable[..., Any] | None = None,
    ) -> None: ...

    @property
    def is_recording(self) -> bool: ...
    def start(self) -> None: ...
    def stop(self) -> io.BytesIO: ...
    def close(self) -> None: ...

def record_seconds(
    duration: float = 3.0,
    *,
    sample_rate: int = DEFAULT_SAMPLE_RATE,
    channels: int = DEFAULT_CHANNELS,
    device: int | str | None = None,
    max_duration_seconds: float | None = DEFAULT_MAX_DURATION_SECONDS,
    stream_factory: Callable[..., Any] | None = None,
    sleep_fn: Callable[[float], None] = time.sleep,
) -> io.BytesIO: ...

def main(
    argv: list[str] | None = None,
    *,
    stream_factory: Callable[..., Any] | None = None,
    sleep_fn: Callable[[float], None] = time.sleep,
    http_post: Callable[..., Any] | None = None,
) -> int: ...
```

### Data Flow
1. `AudioRecorder.start()`:
   - Acquires `self._lock`, verifies `not self._recording` (else raises `AudioCaptureError`), clears `self._chunks` and resets `self._buffered_frames = 0`.
   - Creates an input stream via `self._stream_factory` (defaults to a lazy wrapper around `sounddevice.InputStream` so headless unit tests never initialize PortAudio DLLs):
     ```python
     stream_factory(
         samplerate=self.sample_rate,
         channels=self.channels,
         dtype="int16",
         device=self.device,
         callback=self._audio_callback,
     )
     ```
   - Calls `stream.start()` and sets `self._recording = True`. If stream creation or `stream.start()` raises any exception, closes the stream if created, resets state, and raises `AudioCaptureError`.
2. `_audio_callback(indata, frames, time_info, status)`:
   - Runs on PortAudio's audio thread.
   - Acquires `self._lock`. If not recording, returns immediately.
   - Copies `indata` (`np.asarray(indata, dtype=np.int16).copy()`) so PortAudio can safely reuse its native buffer.
   - If `self._max_frames` is set:
     - Computes `remaining = self._max_frames - self._buffered_frames`.
     - If `remaining <= 0`, ignores incoming chunk.
     - Otherwise slices `chunk[:remaining]` if needed, appends to `self._chunks`, and updates `self._buffered_frames`.
3. `AudioRecorder.stop() -> io.BytesIO`:
   - Acquires `self._lock`, verifies `self._recording` (else raises `AudioCaptureError`), grabs `self._stream`, marks `self._recording = False`, and releases the lock before stopping/closing the stream (prevents deadlock if the audio callback is waiting on `self._lock` while `stream.stop()` joins the PortAudio thread!).
   - Calls `stream.stop()` and `stream.close()` inside `try / finally`, wrapping stream teardown errors in `AudioCaptureError`.
   - Concatenates `self._chunks` into a single `int16` `numpy.ndarray` (or empty `int16` array if zero callbacks arrived) and passes it to `encode_pcm_to_wav_bytes(...)`.
   - Returns the rewound (`seek(0)`) `io.BytesIO` WAV buffer.
4. `AudioRecorder.close()`:
   - Safe idempotent shutdown hook for graceful exit: if idle, no-op; if recording, stops and closes the stream and clears buffered chunks without raising.
5. `encode_pcm_to_wav_bytes(frames, sample_rate=16000, channels=1) -> io.BytesIO`:
   - Normalizes `frames` to `np.int16`, opens `wave.open(buffer, "wb")` on an in-memory `io.BytesIO()`, sets `nchannels=channels`, `sampwidth=2`, `framerate=sample_rate`, writes `pcm.tobytes()`, calls `buffer.seek(0)`, and returns `buffer`.
6. Standalone 3-second test (`if __name__ == "__main__":` -> `main()`):
   - Supports `--seconds` (default `3.0`), `--device` (optional), `--transcribe` (optional flag), and `--url` (default `http://127.0.0.1:8765/inference`).
   - Calls `record_seconds(duration=args.seconds, ...)`.
   - Uses `inspect_wav_bytes(wav_buffer)` (re-rewinding `wav_buffer.seek(0)` afterward) to validate 16 kHz / mono / 16-bit PCM and compute byte size, duration, peak amplitude (`0..32767`), and RMS level.
   - Prints a concise summary to `stdout`.
   - If `--transcribe` is passed, calls `whisper_app.client.transcribe_wav_bytes(wav_buffer, server_url=args.url, http_post=http_post)` and prints `Transcript: ...`.
   - On `AudioCaptureError` or `TranscriptionError`, prints to `stderr` and returns exit code `1`.

---

## 3. Threading, Error Handling & Edge Cases

| Case | Behavior |
|---|---|
| Audio callback racing with `stop()` | `stop()` sets `self._recording = False` under `self._lock`, then releases `self._lock` *before* calling `stream.stop()`/`stream.close()` so PortAudio's callback thread can never deadlock against `stop()` |
| Invalid constructor params (`sample_rate <= 0`, `channels <= 0`, `max_duration_seconds <= 0`) | Raises `ValueError` immediately in `__init__` |
| `duration <= 0` in `record_seconds` | Raises `ValueError` immediately |
| Double `start()` or `stop()` while not recording | Raises `AudioCaptureError` |
| Microphone unavailable / PortAudio open failure | Wraps exception in `AudioCaptureError`; ensures stream is closed and `is_recording` remains `False` |
| Exception during `record_seconds` sleep (e.g., `KeyboardInterrupt` or error) | `finally` / `close()` ensures stream is always stopped and released |
| Zero audio frames captured before `stop()` | Returns a valid 44-byte header 16 kHz mono 16-bit PCM WAV `BytesIO` (0 frames) |
| Recording exceeds `max_duration_seconds` | Extra frames are trimmed/dropped in `_audio_callback` so RAM usage never exceeds cap |
| Direct script execution (`.\.venv\Scripts\python.exe .\src\whisper_app\audio.py`) | Inserts `src/` onto `sys.path` if needed so `whisper_app` imports work both as a module and as a standalone script |

---

## 4. Automated Test Plan (`tests/test_audio_recorder.py`)

All tests run headlessly via `.\.venv\Scripts\python.exe -m pytest -v` using a deterministic `FakeInputStream` passed via `stream_factory` (zero microphone access, zero PortAudio DLL load, zero live server).

- `test_encode_pcm_to_wav_bytes_produces_valid_16khz_mono_pcm` (AC-1): verifies `nchannels=1`, `sampwidth=2`, `framerate=16000`, exact frame count, `tell() == 0`, and zero files created in `tmp_path`.
- `test_recorder_start_stop_returns_wav_bytes_in_ram` (AC-1, AC-2): pushes multiple `int16` chunks via fake stream callback, calls `stop()`, verifies stream started/stopped/closed, `is_recording` transitions `False -> True -> False`, and returned `BytesIO` decodes to the exact concatenated PCM samples.
- `test_recorder_invalid_state_transitions_raise` (AC-2): double `start()` raises `AudioCaptureError`; `stop()` when idle raises `AudioCaptureError`.
- `test_recorder_close_is_idempotent_and_cleans_up_active_stream` (AC-2): `close()` when idle is a no-op; `close()` while recording stops & closes the stream and sets `is_recording == False`.
- `test_recorder_enforces_max_duration_safety_cap` (AC-3): configures `max_duration_seconds=0.1` (1600 frames at 16 kHz), feeds 3000 frames across multiple callbacks, asserts output WAV contains exactly 1600 frames.
- `test_recorder_wraps_stream_open_and_start_errors_and_cleans_up` (AC-4): simulates failing `stream_factory` and failing `stream.start()`, verifies `AudioCaptureError`, `is_recording is False`, and cleanup called.
- `test_record_seconds_records_for_requested_duration_and_validates_input` (AC-4): verifies `sleep_fn` called with requested duration, returns valid WAV `BytesIO`, and `duration <= 0` raises `ValueError`.
- `test_cli_main_3s_capture_prints_wav_stats` (AC-5): calls `audio.main([], stream_factory=..., sleep_fn=...)`, asserts exit code `0` and output contains byte size, duration, peak, and RMS.
- `test_cli_main_with_transcribe_flag_posts_ram_buffer` (AC-5): calls `audio.main(["--transcribe"], stream_factory=..., sleep_fn=..., http_post=...)`, verifies mocked `/inference` call receives WAV bytes and prints `Transcript: ...`.
- `test_cli_main_handles_capture_error_cleanly` (AC-5): simulates mic error, asserts exit code `1` and clear error on `stderr`.
