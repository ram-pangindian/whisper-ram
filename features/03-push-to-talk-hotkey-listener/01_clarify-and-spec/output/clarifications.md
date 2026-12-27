# Clarifications — Feature 1.3: Push-to-Talk Hotkey Listener

## Q1. Module location & `AudioRecorder` wiring
- **Question:** Where should `ptt.py` live and should it wire directly to `AudioRecorder` from `src/whisper_app/audio.py`?
- **Recommendation:** Place it at `src/whisper_app/ptt.py` (exported in `src/whisper_app/__init__.py`) and wire it to `AudioRecorder` (injectable for tests).
- **Decision:** Accepted recommendation.

## Q2. Hotkey behavior (Hold-to-Start, Tap-to-Stop) & configurability
- **Question:** How should Right Ctrl trigger recording start and stop, and should the hotkey/hold duration be configurable?
- **Decision:** User specified **Hold-to-Start, Tap-to-Stop** on Right Ctrl (`Key.ctrl_r`, ignoring Left Ctrl and all other keys):
  - Hold Right Ctrl continuously for **1.5 seconds** (default `hold_to_start_seconds=1.5`, configurable via constructor and `--hold-seconds` CLI flag) to start recording.
  - Releasing Right Ctrl before 1.5s cancels the arming timer without starting recording.
  - Releasing Right Ctrl after recording has started does **not** stop recording.
  - A fresh press (even a quick tap) of Right Ctrl while recording stops recording and returns the WAV `BytesIO` buffer.
  - OS key-repeat `on_press` events while Right Ctrl remains held are strictly ignored (cannot arm multiple timers, cannot trigger duplicate starts, and cannot prematurely trigger the 2nd-tap stop).

## Q3. Hooks for downstream features (`on_recording_start` / `on_recording_complete`)
- **Question:** Should `PushToTalkListener` expose callbacks for future transcription/tray features alongside start/stop/buffer-size logging?
- **Recommendation:** Accept optional `on_recording_start()` and `on_recording_complete(wav_buffer: io.BytesIO)` callbacks plus an injectable `log_fn` while always logging start, stop, and WAV buffer size in bytes.
- **Decision:** Accepted recommendation.

## Q4. Accidental ultra-short taps
- **Question:** How should very brief taps be handled?
- **Recommendation:** Support optional `min_duration_seconds: float = 0.0` (default `0.0`); in addition, the 1.5s hold-to-start requirement naturally prevents accidental starts from brief taps.
- **Decision:** Accepted recommendation.

## Q5. Graceful shutdown in standalone mode (`if __name__ == "__main__":`)
- **Question:** How should standalone `ptt.py` exit cleanly?
- **Recommendation:** Print a clear startup banner explaining the 1.5s hold-to-start / tap-to-stop behavior and handle `Ctrl+C` (`KeyboardInterrupt`) by cleanly stopping the `pynput` listener, cancelling any pending arming timer, and closing `AudioRecorder` with zero orphan threads or tracebacks.
- **Decision:** Accepted recommendation.
