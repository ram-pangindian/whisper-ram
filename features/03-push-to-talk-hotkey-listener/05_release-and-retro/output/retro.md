# Retrospective — Feature 1.3: Push-to-Talk Hotkey Listener

## 1. What went well
- The `01_clarify-and-spec` discussion caught the UX preference for Hold-to-Start (1.5s) + Tap-to-Stop before design or coding began, avoiding any rework.
- Using a monotonic `_timer_token` alongside `_key_is_down` and `_is_recording` eliminated both OS key-repeat bugs and timer-cancellation race conditions cleanly.
- Lazy `pynput` import + injectable `listener_factory` / `timer_factory` kept all 42 `pytest` tests completely headless and instant (`0.47s`).

## 2. What caused friction or rework
- None — all stages ran cleanly on the first pass.

## 3. Concrete adjustment for the next feature
- When wiring `on_recording_complete(wav_buffer)` to `whisper_app.client.transcribe_wav_bytes` in the next feature, dispatch HTTP transcription on a worker thread so the `pynput` keyboard listener callback never blocks while `whisper-server` runs inference.
