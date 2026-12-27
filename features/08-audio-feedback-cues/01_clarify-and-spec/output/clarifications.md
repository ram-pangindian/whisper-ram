# Clarifications - Feature 3.1: Lightweight Audio Feedback Cues

All recommendations were accepted by the user (`accept all`).

1. **Tone synthesis & playback engine**
   - **Decision:** Synthesize soft sine-wave tones in RAM using `numpy` (low volume `0.15` with smooth fade-in/out envelope) and play non-blockingly via lazily imported `sounddevice.play()`, failing safely to a no-op if no output device is available.
2. **Distinct tone signatures for the 3 states**
   - **Decision:**
     - `start` (recording started): Single soft high ping (`880 Hz`, `70 ms`).
     - `success` (transcription copied/saved): Ascending two-note chime (`660 Hz` → `990 Hz`, `60 ms` each, `30 ms` gap).
     - `error` (server unreachable / timeout / capture failure): Low descending two-note tone (`440 Hz` → `330 Hz`, `90 ms` each, `40 ms` gap).
3. **When `error` / `success` cues fire**
   - **Decision:** Play `start` when recording begins; play `success` when a non-empty transcript is copied and/or saved; play `error` on mic capture failure, `whisper-server` connection/timeout/HTTP failure, or total output failure; stay silent on discarded silent/empty recordings.
4. **CLI flags & standalone tone preview**
   - **Decision:** Enable audio cues by default in `ptt.py`, add `--no-sound` to mute them, and include a standalone CLI preview in `feedback.py` (`.\.venv\Scripts\python.exe .\src\whisper_app\feedback.py`) that plays all three cues in sequence.
5. **Non-blocking playback on `start`**
   - **Decision:** Play the short (`70 ms`), low-gain (`0.15`) `start` cue non-blockingly when recording starts so hotkey capture has zero added latency.
