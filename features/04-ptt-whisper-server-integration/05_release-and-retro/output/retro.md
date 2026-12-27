# Retrospective — Feature 1.4: Connect PTT to Local whisper-server

## 1. What went well
- Reusing `whisper_app.client.transcribe_wav_bytes` and `PushToTalkListener(on_recording_complete=...)` kept Feature 1.4 tiny, cohesive, and 100% backward-compatible with all 42 existing tests.
- Following Feature 1.3's retro recommendation to dispatch HTTP calls on a daemon worker thread (with an injectable `task_runner`) kept `pynput` non-blocking in production and deterministic in `pytest` (`52 passed in 0.48s`).

## 2. What caused friction or rework
- None — all stages completed cleanly on the first pass.

## 3. Concrete adjustment for the next feature
- The new `on_transcript(text: str)` callback in `create_transcription_handler()` is ready for direct wiring to clipboard (`pyperclip`) and daily Markdown notes in the next feature with zero changes to the HTTP or hotkey state machine.
