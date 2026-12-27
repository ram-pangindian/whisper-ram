# Design - Feature 2.2: Silence & Accidental-Tap Guards

## 1. Files to Create or Modify

| File | Action | Purpose |
|---|---|---|
| `docs/whisper-server-setup.md` | Modify | Document downloading Silero VAD model (`models\ggml-silero-v5.1.2.bin`) and launching `whisper-server.exe` with `--host 127.0.0.1 --port 8765 --vad -vm .\models\ggml-silero-v5.1.2.bin --suppress-nst` |
| `scripts/start_whisper_server.ps1` | Create | One-command PowerShell launcher bound strictly to `127.0.0.1:8765` with `--suppress-nst`, automatically enabling `--vad -vm .\models\ggml-silero-v5.1.2.bin` when the VAD model exists (or warning clearly if missing) |
| `src/whisper_app/audio.py` | Modify | Add `is_silent_wav_bytes(wav_buffer: io.BytesIO | bytes) -> bool` using `inspect_wav_bytes()` to detect 0-frame or strictly all-zero PCM WAV buffers |
| `src/whisper_app/ptt.py` | Modify | Expand `clean_transcript()` to filter common Whisper silence/non-speech markers; add `skip_silent_audio: bool = True` guard to `create_transcription_handler()` so all-zero/empty audio is discarded before HTTP POST |
| `src/whisper_app/__init__.py` | Modify | Export `is_silent_wav_bytes` and `SILENCE_MARKERS` |
| `tests/test_silence_guards.py` | Create | Headless `pytest` suite covering `is_silent_wav_bytes()`, expanded `clean_transcript()`, silent-audio skip in `ptt.py`, empty/marker skip leaving clipboard & notes untouched, 1.5s hold-to-start preservation, and VAD docs/launcher assertions |
| `tests/test_ptt_transcription.py` & `tests/test_glossary.py` | Modify | Use non-zero PCM sample WAV buffers in existing HTTP/glossary handler tests now that all-zero WAVs are skipped by default |

## 2. Module Interfaces & Data Flow

### `src/whisper_app/audio.py`
```python
def is_silent_wav_bytes(wav_buffer: io.BytesIO | bytes) -> bool:
    """Return True if the WAV buffer has 0 audio frames or strictly all-zero PCM samples."""
```
- Accepts `io.BytesIO` or `bytes` (wraps `bytes` in `io.BytesIO` and rewinds `BytesIO` after inspection).
- Calls `inspect_wav_bytes()` and returns `True` when `stats["num_frames"] == 0` or `stats["peak"] == 0`.
- If `wav_buffer` is invalid/unparseable WAV bytes, returns `False` so `whisper-server` / client error handling surfaces the real error instead of silently swallowing it.

### `src/whisper_app/ptt.py`
```python
SILENCE_MARKERS = frozenset({
    "[BLANK_AUDIO]",
    "[SILENCE]",
    "(SILENCE)",
    "[NO_SPEECH]",
    "[INAUDIBLE]",
    "(BLANK AUDIO)",
    "(NO AUDIO)",
})

def clean_transcript(text: str) -> str: ...
```
- `clean_transcript(text)` collapses/strips whitespace (`" ".join(text.split())`) and returns `""` when empty or `cleaned.upper() in SILENCE_MARKERS`.
- `DEFAULT_HOLD_TO_START_SECONDS` remains `1.5` (accidental taps shorter than 1.5s cancel cleanly; no `0.4s` recording-duration cutoff added).
- `create_transcription_handler(...)` adds `skip_silent_audio: bool = True`:
  1. When `wav_buffer` arrives in `_handle_recording`:
     - If `skip_silent_audio` is `True` and `is_silent_wav_bytes(raw_bytes)` is `True`:
       - Logs `[PTT] Recording discarded (silent/muted audio).`
       - Returns immediately without spawning an HTTP POST or calling `on_transcript`.
  2. Otherwise logs `[PTT] Transcribing...` and spawns `_worker()` on the background thread as before.
  3. If `clean_transcript(raw_text)` returns `""`:
     - Logs `[PTT] Transcript: <empty>`
     - Skips `on_transcript` so clipboard and `notes/notes_YYYY-MM-DD.md` remain untouched.

### `scripts/start_whisper_server.ps1` & `docs/whisper-server-setup.md`
- `scripts/start_whisper_server.ps1` accepts optional parameters (`-ModelPath`, `-VadModelPath`, `-Port`, `-NoVad`), resolves `whisper-server.exe` under `bin\whisper\Release\` or `bin\whisper\`, enforces `--host 127.0.0.1 --port $Port --suppress-nst`, and appends `--vad -vm $VadModelPath` when the Silero VAD model exists (printing a clear download hint if missing).
- `docs/whisper-server-setup.md` adds Step 3b (downloading `models\ggml-silero-v5.1.2.bin` from `https://huggingface.co/ggml-org/whisper-vad/resolve/main/ggml-silero-v5.1.2.bin`) and updates Step 4 with `--vad -vm .\models\ggml-silero-v5.1.2.bin --suppress-nst` and the `.\scripts\start_whisper_server.ps1` command.

## 3. Threading, Error Handling & Edge Cases
- **Non-blocking:** `is_silent_wav_bytes()` inspects a small in-memory buffer in microseconds; non-silent recordings continue to dispatch HTTP requests on the background daemon thread.
- **No false positives on quiet speech:** Only strictly digital zero (`peak == 0`) or 0-frame buffers are skipped client-side; real-world quiet speech vs. background silence is handled accurately by Silero VAD (`--vad`) + `--suppress-nst` on `whisper-server`.
- **Belt-and-suspenders empty output protection:** Both `ptt.py` (before `on_transcript`) and `output.py` (`deliver_transcript`) guard against empty/whitespace-only transcripts.

## 4. Automated Test Plan (`tests/test_silence_guards.py`)
All tests run headlessly in `.venv` via `pytest`:
1. **`is_silent_wav_bytes()` tests:**
   - 0-frame WAV -> `True`
   - All-zero 16-bit PCM WAV (`BytesIO` and `bytes`) -> `True`
   - WAV with even a single non-zero sample (`peak = 1`) -> `False`
   - Rewinds `BytesIO` position to `0` after inspection.
2. **Digital-mute guard in `create_transcription_handler()`:**
   - Silent WAV skips `http_post` (0 calls), logs `[PTT] Recording discarded (silent/muted audio).`, and does not invoke `on_transcript`.
   - `skip_silent_audio=False` still posts the WAV.
3. **Expanded `clean_transcript()` & empty-output guard:**
   - Parametrized tests for `[BLANK_AUDIO]`, `[SILENCE]`, `(silence)`, `[NO_SPEECH]`, `[INAUDIBLE]`, `(blank audio)`, whitespace, and mixed case -> `""`.
   - End-to-end `ptt` + `deliver_transcript` test confirming silence-marker or whitespace responses from `whisper-server` do **not** call `clipboard_copy` and do **not** create/modify `notes_YYYY-MM-DD.md`.
4. **Accidental-tap guard preservation:**
   - Verify `DEFAULT_HOLD_TO_START_SECONDS == 1.5` and `PushToTalkListener().min_duration_seconds == 0.0`.
5. **VAD docs & launcher verification:**
   - Verify `docs/whisper-server-setup.md` documents `--vad`, `ggml-silero-v5.1.2.bin`, `--suppress-nst`, and `127.0.0.1`.
   - Verify `scripts/start_whisper_server.ps1` exists and contains `--host`, `127.0.0.1`, `--vad`, and `--suppress-nst`.
