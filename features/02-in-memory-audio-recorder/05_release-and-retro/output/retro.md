# Retrospective — Feature 1.2: In-Memory Audio Recorder

## 1. What went well
- Applying Feature 1.1's retro lesson paid off immediately: lazily importing `sounddevice` inside `_default_input_stream_factory` and injecting `FakeInputStream` in `tests/test_audio_recorder.py` kept the entire 33-test suite completely headless and fast (`0.43s`).
- Releasing `self._lock` before calling `stream.stop()` and `stream.close()` eliminates callback-thread deadlocks cleanly for upcoming push-to-talk integration.
- The standalone 3-second test block doubles as a live mic + `--transcribe` end-to-end smoke check with zero extra scripts.

## 2. What caused friction or rework
- None — all stages (`intake` -> `spec` -> `design` -> `implement` -> `verify` -> `done`) ran smoothly on the first pass.

## 3. Concrete adjustment for the next feature
- Keep using the same lazy-import + injectable-factory pattern for `pynput` (hotkey listener) and `pyperclip` (clipboard) in the next features so headless `pytest` stays sub-second and deterministic.
