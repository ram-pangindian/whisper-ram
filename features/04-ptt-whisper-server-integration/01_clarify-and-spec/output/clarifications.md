# Clarifications — Feature 1.4: Connect PTT to Local whisper-server

## Q1. Non-blocking transcription (background worker thread)
- **Question:** Should HTTP POST transcription run off `pynput`'s key callback thread?
- **Recommendation:** Dispatch transcription on a background worker thread (with an injectable runner/executor for deterministic tests) and log `[PTT] Transcribing...` immediately on stop.
- **Decision:** Accepted recommendation.

## Q2. Default CLI behavior in `ptt.py`
- **Question:** Should `ptt.py` transcribe automatically by default?
- **Recommendation:** Yes — default to `http://127.0.0.1:8765/inference` with `--url`, `--timeout` (default `30.0s`), and optional `--no-transcribe` flag for mic-only debugging.
- **Decision:** Accepted recommendation.

## Q3. Whitespace cleanup & blank audio handling
- **Question:** How should extra whitespace, newlines, and `[BLANK_AUDIO]` / empty transcripts be handled?
- **Recommendation:** Strip leading/trailing whitespace and collapse internal newlines/repeated spaces to single spaces; print `[PTT] Transcript: <text>` for speech and `[PTT] Transcript: <empty>` (skipping `on_transcript`) for empty or `[BLANK_AUDIO]`.
- **Decision:** Accepted recommendation.

## Q4. Downstream `on_transcript` hook
- **Question:** Should we expose an `on_transcript(text: str)` hook for future clipboard and daily Markdown note features?
- **Recommendation:** Yes — accept an optional `on_transcript(text: str)` callback.
- **Decision:** Accepted recommendation.
