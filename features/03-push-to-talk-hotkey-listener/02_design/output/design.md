# Design — Feature 1.3: Push-to-Talk Hotkey Listener

## 1. Files to Create or Modify

| Path | Action | Purpose |
|---|---|---|
| `src/whisper_app/ptt.py` | Create | `PushToTalkListener` (hold 1.5s to start, tap to stop, key-repeat guard, graceful shutdown) + standalone CLI |
| `src/whisper_app/__init__.py` | Modify | Export `DEFAULT_HOLD_TO_START_SECONDS`, `DEFAULT_HOTKEY_NAME`, `PushToTalkListener` |
| `tests/test_ptt.py` | Create | Headless `pytest` unit tests covering AC-1 through AC-6 with injectable listener/timer/recorder fakes |

No new third-party dependencies are required (`pynput` is already installed in `.venv`).

---

## 2. Module Interfaces & State Machine

### `src/whisper_app/ptt.py`

```python
DEFAULT_HOTKEY_NAME = "ctrl_r"
DEFAULT_HOLD_TO_START_SECONDS = 1.5

class PushToTalkListener:
    def __init__(
        self,
        *,
        recorder: AudioRecorder | Any | None = None,
        hotkey: Any = DEFAULT_HOTKEY_NAME,
        hold_to_start_seconds: float = DEFAULT_HOLD_TO_START_SECONDS,
        min_duration_seconds: float = 0.0,
        on_recording_start: Callable[[], None] | None = None,
        on_recording_complete: Callable[[io.BytesIO], None] | None = None,
        log_fn: Callable[[str], None] = print,
        listener_factory: Callable[..., Any] | None = None,
        timer_factory: Callable[..., Any] | None = None,
    ) -> None: ...

    @property
    def is_recording(self) -> bool: ...
    @property
    def is_running(self) -> bool: ...

    def start(self) -> None: ...
    def stop(self) -> None: ...
    def close(self) -> None: ...
    def join(self) -> None: ...

def main(
    argv: list[str] | None = None,
    *,
    recorder: Any | None = None,
    listener_factory: Callable[..., Any] | None = None,
    timer_factory: Callable[..., Any] | None = None,
    log_fn: Callable[[str], None] = print,
    wait_fn: Callable[[PushToTalkListener], None] | None = None,
) -> int: ...
```

### Lazy `pynput` Default Factory
- `_default_listener_factory(on_press, on_release)` lazily imports `from pynput import keyboard` and returns `keyboard.Listener(on_press=on_press, on_release=on_release)`.
- `_matches_hotkey(key)` matches either exact equality (`key == self._hotkey`) or `getattr(key, "name", None) == self._hotkey` when `self._hotkey` is a string (e.g. `"ctrl_r"`). Real `pynput.keyboard.Key.ctrl_r` has `.name == "ctrl_r"`, while `Key.ctrl_l` has `.name == "ctrl_l"`. This keeps `pynput` out of top-level imports so headless tests never touch OS input hooks.

### State Machine & Concurrency
Protected by `self._lock = threading.Lock()`:
- `_key_is_down: bool` — tracks physical key state to absorb OS key-repeat `on_press` spam.
- `_is_recording: bool` — whether `AudioRecorder` is currently capturing.
- `_arm_timer: Any` — active `threading.Timer` for the 1.5s hold threshold.
- `_timer_token: int` — monotonic generation counter; invalidates any timer callback that races with `on_release` or `stop()`.
- `_stopping: bool` — prevents late callbacks during shutdown.

**Transitions:**
1. **`_on_press(key)`** (when `_matches_hotkey(key)` is `True`):
   - Under `_lock`: if `_stopping` or `_key_is_down`, return immediately (**key-repeat guard**).
   - Set `_key_is_down = True`.
   - If `_is_recording` is `True`: set `_is_recording = False`, bump `_timer_token`, release `_lock`, call `_stop_recording()`.
   - Else if `hold_to_start_seconds == 0`: set `_is_recording = True`, release `_lock`, call `_start_recording()`.
   - Else: bump `_timer_token`, create timer `timer_factory(hold_to_start_seconds, _on_hold_timer_fired, args=(token,))`, store in `_arm_timer`, release `_lock`, call `timer.start()`.
2. **`_on_release(key)`** (when `_matches_hotkey(key)` is `True`):
   - Under `_lock`: set `_key_is_down = False`; if `_arm_timer` is set, detach it and bump `_timer_token`.
   - Outside `_lock`: call `timer.cancel()` if an arming timer was detached.
   - If `_is_recording` is `True`, recording continues uninterrupted; clearing `_key_is_down` arms the next fresh press to stop recording.
3. **`_on_hold_timer_fired(token)`**:
   - Under `_lock`: verify `not _stopping`, `token == _timer_token`, `_key_is_down`, and `not _is_recording`; otherwise return. Clear `_arm_timer`, set `_is_recording = True`, release `_lock`.
   - Outside `_lock`: call `_start_recording()`.
4. **`_start_recording()`**:
   - Calls `recorder.start()`. On `AudioCaptureError` (or any exception), resets `_is_recording = False` under `_lock` and logs error without crashing.
   - Logs `[PTT] Recording started (held 1.5s)... tap Right Ctrl to stop.` and calls `on_recording_start()` (if set).
5. **`_stop_recording()`**:
   - Calls `wav_buffer = recorder.stop()`. On `AudioCaptureError` (or any exception), logs error and returns safely.
   - Computes `size_bytes = len(wav_buffer.getvalue())` (keeping `wav_buffer.seek(0)`).
   - If `min_duration_seconds > 0` and captured WAV duration `< min_duration_seconds`, logs that the clip was discarded as too short and skips `on_recording_complete`.
   - Otherwise logs `[PTT] Recording stopped (buffer: <size_bytes> bytes).` and calls `on_recording_complete(wav_buffer)` (if set).
6. **`stop()` / `close()`**:
   - Marks `_stopping = True`, cancels any pending `_arm_timer`, stops the `pynput` listener, and calls `recorder.close()`. Safe to call multiple times.

### Standalone CLI (`if __name__ == "__main__":`)
- CLI flags: `--hold-seconds` (default `1.5`), `--device` (optional mic index/name).
- Prints startup banner:
  `[PTT] Listening for Right Ctrl (hold 1.5s to start, tap Right Ctrl again to stop). Press Ctrl+C to exit.`
- Keeps main thread responsive to `Ctrl+C` on Windows via a short-interval sleep loop (`time.sleep(0.1)` while `listener.is_running`) because `listener.join()` can swallow `KeyboardInterrupt` on Windows.
- On `KeyboardInterrupt`, calls `listener.stop()`, prints `[PTT] Exiting cleanly.`, and returns `0`.

---

## 3. Error Handling & Edge Cases

| Case | Behavior |
|---|---|
| `hold_to_start_seconds < 0` or `min_duration_seconds < 0` | Raises `ValueError` in `__init__` |
| OS key-repeat `on_press` during 1.5s hold | `_key_is_down` is `True` -> ignored; only one timer ever armed |
| OS key-repeat `on_press` after 1.5s (e.g., holding for 2.5s) | `_key_is_down` is `True` -> ignored; never triggers the 2nd-tap stop |
| Release before 1.5s | Timer cancelled + `_timer_token` incremented; `recorder.start()` never called |
| Timer fires right as `on_release` runs | `_timer_token` mismatch -> stale timer callback is a no-op |
| Left Ctrl (`Key.ctrl_l`) or any other key | `_matches_hotkey` returns `False` -> ignored |
| `AudioCaptureError` on `start()` or `stop()` | Logged cleanly; `_is_recording` reset to `False`; listener stays alive |
| Exception inside user `on_recording_start` / `on_recording_complete` | Logged cleanly; listener thread never crashes |
| `Ctrl+C` while arming or while recording | `stop()` cancels timer, stops `pynput` listener, and calls `recorder.close()` |

---

## 4. Automated Test Plan (`tests/test_ptt.py`)

All tests run headlessly via `.\.venv\Scripts\python.exe -m pytest -v` using `FakeKeyboardListener`, `FakeTimer` (manual `.fire()`), and `FakeRecorder` (zero OS hooks, zero mic, zero real sleeps):

- `test_release_before_hold_threshold_cancels_without_starting` (AC-1): press Right Ctrl -> timer armed for `1.5s` -> release before fire -> timer cancelled, `recorder.start()` not called, `is_recording is False`.
- `test_hold_threshold_starts_recording_and_release_keeps_recording` (AC-1, AC-2): press Right Ctrl -> fire timer -> `recorder.start()` called once, `is_recording is True`, start logged, `on_recording_start` called -> release Right Ctrl -> `is_recording` remains `True`, `recorder.stop()` not called.
- `test_second_tap_stops_recording_logs_buffer_size_and_invokes_callback` (AC-2): after release, press Right Ctrl again -> `recorder.stop()` called once, `is_recording is False`, buffer size logged, `on_recording_complete` receives rewound `io.BytesIO` -> releasing the stop tap does not re-arm.
- `test_key_repeat_spam_ignored_during_arming_and_recording` (AC-3): send 5 repeated `on_press` events before timer fires (still only 1 timer), fire timer (`start()` called once), send 5 more repeated `on_press` events while still held (still recording, `stop()` NOT called).
- `test_ignores_left_ctrl_and_other_keys` (AC-3): press/release `ctrl_l`, `a`, `shift_r` -> no timers created, no recorder calls.
- `test_stale_timer_callback_after_release_is_ignored` (AC-1, AC-3): simulate race where cancelled timer callback still executes -> `recorder.start()` NOT called.
- `test_recorder_errors_are_logged_without_crashing_listener` (AC-4): simulate `AudioCaptureError` on `start()` and on `stop()` -> logged cleanly, `is_recording` resets to `False`, listener remains usable for next cycle.
- `test_stop_cleans_up_timer_listener_and_recorder` (AC-4): call `stop()` while arming and while recording -> pending timer cancelled, `pynput` listener stopped, `recorder.close()` called.
- `test_cli_main_handles_ctrl_c_cleanly` (AC-5): run `ptt.main(["--hold-seconds", "1.5"], ...)` with `wait_fn` raising `KeyboardInterrupt` -> returns `0`, logs startup and clean exit, stops listener and closes recorder.
