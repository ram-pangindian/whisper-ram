# Specification — Feature 1.3: Push-to-Talk Hotkey Listener

## Goal
Build a global hotkey listener (`src/whisper_app/ptt.py`) using `pynput` that requires no admin privileges, starts in-memory microphone recording via `AudioRecorder` after Right Ctrl is held continuously for 1.5 seconds, keeps recording after Right Ctrl is released, stops recording on the next Right Ctrl press (even a quick tap), strictly guards against OS key-repeat spam, and logs start/stop/WAV buffer size.

## User Stories / Behavior
1. **Hold 1.5s to start:** As a user, when I hold Right Ctrl continuously for 1.5 seconds, Whisper starts recording microphone audio into RAM and immediately logs that recording has started. If I release Right Ctrl before 1.5 seconds, recording does not start.
2. **Hands-free recording after start:** Once recording has started at 1.5s, releasing Right Ctrl does **not** stop recording, so I don't have to keep holding the key while speaking.
3. **Tap to stop:** When I press Right Ctrl a second time (even a quick tap), recording stops immediately, `AudioRecorder.stop()` returns the in-memory WAV `io.BytesIO` buffer, the listener logs the stop event and WAV buffer size (bytes), and any registered `on_recording_complete(wav_buffer)` callback is invoked.
4. **OS key-repeat spam immunity:** Holding Right Ctrl continuously (before or after the 1.5s threshold) triggers Windows key-repeat `on_press` events; the listener ignores all repeat `on_press` events until Right Ctrl is physically released, ensuring only one timer is armed, `recorder.start()` is called once, and continued holding past 1.5s never triggers an accidental stop.
5. **No admin rights & graceful exit:** Running `.\.venv\Scripts\python.exe .\src\whisper_app\ptt.py` works as a normal Windows user without elevation, ignores Left Ctrl and all other keys, and exits cleanly on `Ctrl+C` without orphan threads or timers.

## Acceptance Criteria
- **AC-1 (Hold 1.5s to start, release early cancels):**
  - Pressing Right Ctrl (`Key.ctrl_r` by default, configurable via `hotkey`) starts an arming timer for `hold_to_start_seconds` (default `1.5`, must be `>= 0`).
  - Releasing Right Ctrl before `hold_to_start_seconds` elapses cancels the timer; `recorder.start()` is NOT called and `is_recording` remains `False`.
  - When `hold_to_start_seconds` elapses while Right Ctrl is still held, `recorder.start()` is called once, `is_recording` becomes `True`, `on_recording_start` (if set) is invoked, and a start log is printed.
- **AC-2 (Release after start keeps recording; 2nd press stops):**
  - Releasing Right Ctrl while `is_recording` is `True` does NOT stop recording (`is_recording` stays `True`), and marks the key as released so the next press will stop recording.
  - The next fresh press of Right Ctrl while `is_recording` is `True` calls `recorder.stop()`, sets `is_recording` to `False`, logs stop + WAV buffer size in bytes, and invokes `on_recording_complete(wav_buffer)` (if set).
  - Subsequent release of that stopping tap does NOT re-arm or cause errors.
- **AC-3 (OS key-repeat spam protection & key filtering):**
  - Repeated `on_press` events for Right Ctrl while the key is already down (both during the 1.5s arming window and after recording starts at 1.5s) are completely ignored: no duplicate timer, no duplicate `recorder.start()`, and no premature `recorder.stop()`.
  - Pressing/releasing Left Ctrl (`Key.ctrl_l`) or any other key has zero effect.
- **AC-4 (Failure handling & graceful shutdown):**
  - If `recorder.start()` or `recorder.stop()` raises `AudioCaptureError`, the listener logs the error cleanly, resets `is_recording` to `False`, and stays alive (never crashes the listener thread).
  - Calling `stop()` / `close()` on `PushToTalkListener` cancels any pending arming timer, stops the `pynput` keyboard listener, and calls `recorder.close()` cleanly without orphan threads.
- **AC-5 (Standalone CLI verification):**
  - Running `.\.venv\Scripts\python.exe .\src\whisper_app\ptt.py` (with optional `--hold-seconds` flag, default `1.5`) starts listening without admin privileges, prints clear startup instructions, logs start/stop/WAV buffer size on each cycle, and exits cleanly with code `0` on `Ctrl+C` (`KeyboardInterrupt`).
- **AC-6 (Automated headless tests):**
  - `tests/test_ptt.py` covers AC-1 through AC-5 headlessly via `.\.venv\Scripts\python.exe -m pytest -v` using injectable `listener_factory`, `timer_factory`, and fake `AudioRecorder` (zero real OS keyboard hooks, zero microphone access, zero real sleep delays).

## Non-Goals
- Sending recorded audio to `whisper-server` (automatic transcription wiring comes in the next feature).
- Copying transcripts to clipboard (`pyperclip`) or writing daily Markdown notes.
- System tray icon (`pystray` / `Pillow`) or audio beep notifications.
- Plain-text config file parsing for custom hotkeys.

## Constraints
- **No admin rights required:** Uses `pynput.keyboard.Listener` standard user-level hooks.
- **Lazy `pynput` import & injectable factories:** `pynput` is imported lazily in the default listener factory so headless `pytest` never touches OS input hooks.
- **Thread safety:** `pynput` callbacks and `threading.Timer` callbacks run on background threads; state transitions (`_key_is_down`, `_is_recording`, `_arm_timer`) must be protected by a `threading.Lock` without holding the lock across external callbacks or stream teardown.
