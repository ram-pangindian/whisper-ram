# Design - Feature 3.1: Lightweight Audio Feedback Cues

## 1. Files to Create or Modify

| File | Action | Purpose |
|---|---|---|
| `src/whisper_app/feedback.py` | Create | Pure-RAM sine-wave tone synthesizer (`synthesize_tone`, `synthesize_cue`), headless `AudioFeedback` player (lazy `sounddevice.play`), and standalone CLI preview (`--cue`, `--volume`) |
| `src/whisper_app/ptt.py` | Modify | Add `on_error` hook to `PushToTalkListener`, `on_success`/`on_error` hooks to `create_transcription_handler()`, wire `AudioFeedback` in `main()`, and add `--no-sound` CLI flag |
| `src/whisper_app/__init__.py` | Modify | Export `AudioFeedback`, `CUE_SPECS`, `DEFAULT_VOLUME`, `synthesize_cue`, `synthesize_tone` |
| `tests/test_feedback.py` | Create | Headless `pytest` suite covering tone synthesis, 3 distinct cue signatures, safe playback failure fallback, `ptt.py` wiring (`start`/`success`/`error`/silent-no-op), `--no-sound`, and standalone `feedback.py` CLI |
| `tests/test_ptt_transcription.py`, `tests/test_output.py`, `tests/test_glossary.py` | Modify | Pass no-op `play_fn` in existing `ptt.main()` tests so headless `pytest` never loads host audio output drivers |

## 2. Module Interfaces & Data Flow

### `src/whisper_app/feedback.py`
```python
DEFAULT_SAMPLE_RATE = 44100
DEFAULT_VOLUME = 0.15

# Each cue is a sequence of (frequency_hz, duration_ms, gap_after_ms)
CUE_SPECS: dict[str, tuple[tuple[float, float, float], ...]] = {
    "start": ((880.0, 70.0, 0.0),),
    "success": ((660.0, 60.0, 30.0), (990.0, 60.0, 0.0)),
    "error": ((440.0, 90.0, 40.0), (330.0, 90.0, 0.0)),
}

def synthesize_tone(
    frequency_hz: float,
    duration_ms: float,
    *,
    sample_rate: int = DEFAULT_SAMPLE_RATE,
    volume: float = DEFAULT_VOLUME,
    fade_ms: float = 8.0,
) -> np.ndarray: ...

def synthesize_cue(
    cue: str,
    *,
    sample_rate: int = DEFAULT_SAMPLE_RATE,
    volume: float = DEFAULT_VOLUME,
) -> np.ndarray: ...

class AudioFeedback:
    def __init__(
        self,
        *,
        enabled: bool = True,
        volume: float = DEFAULT_VOLUME,
        sample_rate: int = DEFAULT_SAMPLE_RATE,
        play_fn: Callable[..., None] | None = None,
        log_fn: Callable[[str], None] | None = None,
    ) -> None: ...
    def play(self, cue: str, *, blocking: bool = False) -> bool: ...
    def play_start(self, *, blocking: bool = False) -> bool: ...
    def play_success(self, *, blocking: bool = False) -> bool: ...
    def play_error(self, *, blocking: bool = False) -> bool: ...
```
- **Tone shaping:** Generates `np.float32` mono sine waves scaled by `volume` with smooth linear fade-in/fade-out envelopes (`min(fade_ms, duration_ms / 2)`) so every tone starts and ends at `0.0` (no speaker pop/click).
- **Lazy playback:** `_default_play_fn()` imports `sounddevice` only when actually invoked at runtime and calls `sd.play(waveform, samplerate=sample_rate, blocking=blocking)`.
- **Safe failure:** Any exception from `play_fn` (e.g., missing audio output device) is caught, optionally logged via `log_fn`, and returns `False` without crashing the caller.
- **Standalone CLI (`main`):** Supports `--cue {all,start,success,error}` (default `all`) and `--volume` (default `0.15`), playing each requested cue with `blocking=True` and a brief pause between cues.

### `src/whisper_app/ptt.py` Integration
- `PushToTalkListener.__init__` adds optional `on_error: Callable[[str], None] | None = None`:
  - Invoked safely if `recorder.start()` or `recorder.stop()` raises.
- `create_transcription_handler()` adds optional `on_success: Callable[[str], None] | None = None` and `on_error: Callable[[str], None] | None = None`:
  - **Silent/muted audio discarded** -> returns early (no cue).
  - **`transcribe_wav_bytes` raises** -> logs error, invokes `on_error(str(exc))`.
  - **Empty / silence-marker transcript** -> logs `<empty>`, returns early (no cue).
  - **Non-empty transcript:**
    - Calls `on_transcript(cleaned)` if provided.
    - If `on_transcript` returns an `OutputResult`:
      - If `result.copied or result.note_path is not None`: invokes `on_success(cleaned)`.
      - Else if `result.clipboard_error or result.note_error`: invokes `on_error(...)`.
    - Otherwise (or if `on_transcript` is `None`): invokes `on_success(cleaned)`.
    - If `on_transcript` raises: logs error and invokes `on_error(str(exc))`.
- `ptt.py` CLI (`_build_parser` & `main`):
  - Adds `--no-sound` flag (`action="store_true"`).
  - `main(..., play_fn: Callable[..., None] | None = None)` creates `AudioFeedback(enabled=not args.no_sound, play_fn=play_fn, log_fn=log_fn)` and wires `play_start`, `play_success`, and `play_error`.

## 3. Threading, Error Handling & Edge Cases
- **Non-blocking:** `AudioFeedback.play(..., blocking=False)` returns immediately so `pynput` hotkey callbacks and background transcription threads never stall.
- **No GUI window:** Pure audio output via `sounddevice.play()`; works headlessly from PowerShell or background execution.
- **Callback isolation:** Exceptions in `on_error` / `on_success` callbacks are caught and logged without crashing the hotkey listener or worker thread.
- **Disabled mode (`--no-sound` / `enabled=False`):** Validates cue name, skips synthesis/playback, and returns `False`.

## 4. Automated Test Plan (`tests/test_feedback.py`)
All tests run headlessly in `.venv` via `pytest` with injected `play_fn` (zero PortAudio calls, zero audio played):
1. **Tone & cue synthesis tests:**
   - `synthesize_tone()` returns `float32` 1D array with expected sample length, peak `<= volume`, and click-free fade-in/out (`waveform[0] == 0.0`, `waveform[-1] == 0.0`).
   - `synthesize_cue()` produces distinct durations/waveforms for `"start"`, `"success"`, and `"error"`; unknown cue raises `ValueError`.
2. **`AudioFeedback` behavior tests:**
   - Enabled player calls `play_fn` with `(waveform, sample_rate, blocking=False)` and returns `True`.
   - Disabled player (`enabled=False`) does not call `play_fn` and returns `False`.
   - Playback exception is caught, logged via `log_fn`, and returns `False` without raising.
3. **`ptt.py` lifecycle wiring tests:**
   - Recording start triggers `start` cue; mic start/stop error triggers `error` cue.
   - Successful transcription + dual output triggers `success` cue.
   - `whisper-server` connection/timeout error triggers `error` cue.
   - Total output failure (both clipboard and note write fail) triggers `error` cue; partial failure (clipboard fails, note succeeds) still triggers `success` cue.
   - Discarded silent audio and `[BLANK_AUDIO]` / empty transcripts play **no** cue.
4. **CLI tests:**
   - `ptt.main()` plays `start` + `success` by default and plays nothing when `--no-sound` is passed.
   - `feedback.main()` plays all 3 cues sequentially for `--cue all` and single cue for `--cue error`, returning exit code `0`.
