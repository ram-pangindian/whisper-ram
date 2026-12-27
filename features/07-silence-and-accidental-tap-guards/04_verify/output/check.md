pass

Command: `.\.venv\Scripts\python.exe -m pytest -v`
Result: 84 passed in 0.91s (15 new test cases in `tests/test_silence_guards.py`, 69 existing tests).

Acceptance criteria verified:
- `docs/whisper-server-setup.md` documents Silero VAD model download (`models\ggml-silero-v5.1.2.bin`) and `--host 127.0.0.1 --port 8765 --vad -vm .\models\ggml-silero-v5.1.2.bin --suppress-nst`.
- `scripts/start_whisper_server.ps1` exists and launches `whisper-server.exe` bound strictly to `127.0.0.1:8765` with `--vad` and `--suppress-nst`.
- Existing 1.5s hold-to-start accidental-tap guard is preserved (`DEFAULT_HOLD_TO_START_SECONDS == 1.5`, `min_duration_seconds == 0.0`).
- `is_silent_wav_bytes()` detects 0-frame and strictly all-zero PCM WAV buffers, and `create_transcription_handler()` discards silent/muted audio before making an HTTP POST.
- `clean_transcript()` filters whitespace and Whisper silence/non-speech markers (`[BLANK_AUDIO]`, `[SILENCE]`, `(silence)`, `[NO_SPEECH]`, `[INAUDIBLE]`, `(blank audio)`, `(no audio)`), leaving clipboard and daily Markdown notes untouched.
