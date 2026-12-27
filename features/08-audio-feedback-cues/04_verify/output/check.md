pass

Command: `.\.venv\Scripts\python.exe -m pytest -v`
Result: 91 passed in 1.54s (7 new tests in `tests/test_feedback.py`, 84 existing tests).

Acceptance criteria verified:
- `synthesize_tone()` and `synthesize_cue()` generate click-free float32 mono waveforms in RAM for three distinct cues (`start`, `success`, `error`) and reject unknown cues with `ValueError`.
- `AudioFeedback` plays non-blockingly via lazily imported `sounddevice.play()`, respects `enabled=False`, and handles playback errors safely without crashing.
- `ptt.py` wires `start` on recording start, `success` on delivered transcript (including partial output success), `error` on mic/server/total-output failure, and stays silent on discarded/empty recordings.
- `ptt.py` supports `--no-sound` and `feedback.py` provides a standalone CLI preview (`--cue {all,start,success,error}`, `--volume`).
