# Clarifications - Feature 2.2: Silence & Accidental-Tap Guards

1. **Accidental-tap / 0.4s hold guard (`ptt.py`)**
   - **Decision:** Ignore the 0.4s duration cutoff and keep the existing **1.5s hold-to-start** UX (`DEFAULT_HOLD_TO_START_SECONDS = 1.5`) as the accidental-tap guard (key holds shorter than 1.5s cancel cleanly without starting recording).
2. **`whisper-server` `--vad` launch flags & Silero VAD model**
   - **Decision:** Update `docs/whisper-server-setup.md` with the download command for `models\ggml-silero-v5.1.2.bin` and the updated launch flags (`--vad -vm .\models\ggml-silero-v5.1.2.bin --suppress-nst` bound strictly to `127.0.0.1:8765`), and add a `scripts/start_whisper_server.ps1` launcher script.
3. **Empty & non-speech marker filtering before clipboard/Markdown output**
   - **Decision:** Keep the existing skip-on-empty/whitespace guards in `ptt.py` and `output.py`, and expand `clean_transcript()` to treat common Whisper silence/non-speech markers (`[BLANK_AUDIO]`, `[SILENCE]`, `(silence)`, `[NO_SPEECH]`, `[INAUDIBLE]`) as empty `""` so clipboard and daily Markdown notes are never touched.
4. **Silence detection layers (without a 0.4s cutoff)**
   - **Decision:** Combine all four zero-false-positive layers:
     1. Server-side Silero VAD (`--vad -vm .\models\ggml-silero-v5.1.2.bin`)
     2. Server-side non-speech token suppression (`--suppress-nst`)
     3. Client-side digital-mute / zero-audio guard in `ptt.py` (skip HTTP POST when captured WAV has 0 frames or strictly all-zero PCM samples)
     4. Expanded empty/marker filtering in `clean_transcript()` + skip clipboard/Markdown updates on empty output.
