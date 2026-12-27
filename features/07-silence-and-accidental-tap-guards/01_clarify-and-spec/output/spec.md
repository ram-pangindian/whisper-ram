# Specification - Feature 2.2: Silence & Accidental-Tap Guards

## Goal
Prevent silence hallucinations and empty/accidental transcription artifacts by enabling Voice Activity Detection (`--vad`) and non-speech suppression (`--suppress-nst`) in `whisper-server` launch documentation/tooling, preserving the 1.5s hold-to-start accidental-tap guard, adding a zero-audio/digital-mute check in `ptt.py`, and ensuring empty, whitespace-only, or silence-marker transcripts never overwrite the clipboard or append to daily Markdown notes.

## User Stories / Behavior
- **As a user running `whisper-server` locally**, I want clear setup steps and a one-command PowerShell launcher that starts `whisper-server.exe` bound strictly to `127.0.0.1:8765` with `--vad -vm .\models\ggml-silero-v5.1.2.bin --suppress-nst` so silent recordings do not produce phantom hallucinations.
- **As a user tapping Right Ctrl accidentally**, I want holds shorter than 1.5s to continue cancelling cleanly without starting audio capture (keeping the existing 1.5s hold-to-start UX, with no 0.4s recording-duration cutoff).
- **As a user with a hardware-muted microphone**, I want recordings containing 0 audio frames or strictly all-zero PCM samples to be discarded locally with a clear log message rather than sent to `whisper-server`.
- **As a user**, I want empty, whitespace-only, or Whisper silence-marker transcripts (`[BLANK_AUDIO]`, `[SILENCE]`, `(silence)`, `[NO_SPEECH]`, `[INAUDIBLE]`) to never overwrite my clipboard or append blank bullets to `notes/notes_YYYY-MM-DD.md`.

## Acceptance Criteria
1. **`whisper-server` VAD setup & launcher:**
   - `docs/whisper-server-setup.md` documents downloading the Silero VAD model (`models\ggml-silero-v5.1.2.bin`) and launching `whisper-server.exe` with `--host 127.0.0.1 --port 8765 --vad -vm .\models\ggml-silero-v5.1.2.bin --suppress-nst`.
   - `scripts/start_whisper_server.ps1` launches `whisper-server.exe` bound strictly to `127.0.0.1:8765` with `--suppress-nst`, automatically enabling `--vad -vm .\models\ggml-silero-v5.1.2.bin` when the VAD model exists (and clearly warning/instructing if the VAD model hasn't been downloaded yet).
2. **Accidental-tap guard preserved (`1.5s` hold-to-start):**
   - `DEFAULT_HOLD_TO_START_SECONDS` remains `1.5` in `ptt.py` (no `0.4s` recording-duration cutoff added; `min_duration_seconds` default remains `0.0`).
   - Key holds shorter than `1.5s` cancel without starting recording or making any HTTP request.
3. **Zero-audio / digital-mute guard (`audio.py` + `ptt.py`):**
   - A helper function (e.g., `is_silent_wav_bytes(wav_buffer)`) inspects a 16-bit PCM WAV buffer in RAM and returns `True` if it has 0 frames or all PCM samples are strictly `0` (digital silence), and `False` if any non-zero sample is present.
   - In `ptt.py` (`create_transcription_handler`), when `is_silent_wav_bytes` returns `True` (and the guard is enabled, default `True`), it skips the HTTP POST to `whisper-server`, logs `[PTT] Recording discarded (silent/muted audio).`, and does not invoke `on_transcript`.
4. **Expanded silence-marker filtering & empty-output guard (`ptt.py` + `output.py`):**
   - `clean_transcript()` trims/collapses whitespace and returns `""` for empty/whitespace strings as well as common case-insensitive Whisper silence/non-speech markers (`[BLANK_AUDIO]`, `[SILENCE]`, `(silence)`, `[NO_SPEECH]`, `[INAUDIBLE]`, `(blank audio)`).
   - When `clean_transcript()` returns `""`, `ptt.py` logs `[PTT] Transcript: <empty>` and does not call `on_transcript`, leaving the system clipboard and daily Markdown file untouched.
   - `deliver_transcript()` in `output.py` continues to no-op on empty/whitespace-only text.
5. **Automated tests pass:**
   - All new and existing `pytest` tests pass headlessly inside `.venv` without a live mic, `whisper-server`, or OS keyboard hook.

## Non-Goals
- No `0.4s` minimum recording duration cutoff (explicitly excluded by user in favor of the existing `1.5s` hold-to-start UX).
- No hardcoded mic-volume / RMS loudness cutoff in Python (Silero VAD on `whisper-server` handles real-world background noise vs. quiet speech).
- No automatic internet download of the VAD model during `pytest` or `ptt.py` startup.

## Constraints
- Offline and local-only: `whisper-server` remains strictly bound to `127.0.0.1:8765`.
- No new third-party Python dependencies (`numpy` and `wave` already in `.venv`).
- Existing tests that pass silent sample WAV buffers into `ptt` transcription tests must remain clean and deterministic (either using a non-zero test WAV clip or an explicit opt-out flag on `create_transcription_handler` where testing HTTP error paths).
