# Specification - Feature 2.1: Dynamic Tech Glossary Biasing

## Goal
Improve transcription accuracy for technical jargon, acronyms, and domain-specific terms by shipping a starter `glossary.txt` (<150 words) at the project root, reading it fresh from disk on every transcription request (zero restart required), and passing its normalized contents in the `prompt` form field to local `whisper-server`.

## User Stories / Behavior
- **As a developer dictating technical notes**, I want `whisper-server` to receive a curated list of IT/software engineering terms in the `prompt` form field so acronyms like `K8s`, `FastAPI`, `OAuth`, `CI/CD`, and `pytest` are transcribed accurately.
- **As a user running `ptt.py` in the background**, I want edits saved to `glossary.txt` to take effect on the very next push-to-talk transcription without restarting `ptt.py` or `whisper-server`.
- **As a user organizing my glossary**, I want to use `#` comment lines and blank lines in `glossary.txt` without those comments being sent as prompt text.
- **As a user**, I want missing, empty, or temporarily unreadable `glossary.txt` files to never block or break dictation, and I want a non-blocking warning if my glossary grows past 150 words.
- **As a CLI user**, I want `--glossary <path>` and `--no-glossary` flags on `ptt.py` so I can point to a custom glossary file or disable glossary biasing for a session.

## Acceptance Criteria
1. **Starter `glossary.txt` exists and is under 150 words:**
   - A UTF-8 `glossary.txt` file exists at the project root containing common IT/software engineering terms and acronyms.
   - Its parsed prompt content is non-empty and strictly under 150 words (target ~90–110 words).
2. **Glossary parsing (`#` comments, blank lines, whitespace):**
   - Reading `glossary.txt` ignores empty/whitespace-only lines and lines whose first non-whitespace character is `#`.
   - Remaining lines are trimmed and joined cleanly into a single-line prompt string (collapsing redundant internal whitespace).
3. **Fresh read on every transcription request (hot reload):**
   - When `glossary.txt` is modified between two consecutive transcription requests in the same running session, the second request sends the updated contents in `data["prompt"]` without restarting the listener or recreating the handler.
4. **HTTP form field integration (`client.py`):**
   - `transcribe_wav_bytes()` (and `transcribe_wav_file()`) accepts an optional `prompt: str | None = None` keyword argument.
   - When `prompt` is non-empty after stripping, the HTTP POST `data` dictionary includes `"prompt": prompt.strip()` alongside `"response_format"`.
   - When `prompt` is `None` or whitespace-only, `"prompt"` is omitted from the `data` dictionary.
5. **Word-count warning (>150 words):**
   - If the parsed glossary prompt exceeds 150 words, a non-blocking warning is logged (via `log_fn`), and transcription still proceeds with the prompt attached.
6. **Graceful fallback on missing, empty, or unreadable file:**
   - If `glossary.txt` does not exist or contains only comments/whitespace, `"prompt"` is omitted and transcription proceeds normally without error.
   - If reading `glossary.txt` raises an `OSError` or `UnicodeDecodeError`, a brief warning is logged (via `log_fn`), `"prompt"` is omitted, and transcription proceeds normally.
7. **CLI configuration (`ptt.py`):**
   - `ptt.py` defaults to reading `glossary.txt` from the project root (or current working directory default `glossary.txt`) on every transcription.
   - `--glossary <path>` overrides the glossary file path.
   - `--no-glossary` disables glossary reading and omits `"prompt"` even if `glossary.txt` exists.
8. **Automated tests pass:**
   - All new and existing `pytest` tests pass headlessly inside `.venv` without requiring a running `whisper-server`, microphone, or keyboard hook.

## Non-Goals
- No file-system watcher daemon (`watchdog`); reading a <1 KB text file fresh on each request is simpler, stateless, and has negligible overhead.
- No automatic truncation or rewriting of `glossary.txt` when over 150 words (warn only).
- No UI editor or system tray menu for editing `glossary.txt` in this feature.
- No changes to `whisper-server` startup flags or model files.

## Constraints
- Offline and local-only: inference requests continue to target loopback (`127.0.0.1:8765`) only.
- No new third-party dependencies required (`pathlib` from Python stdlib only).
- Plain-text UTF-8 storage for `glossary.txt`, tracked in git as a starter config file.
- Backward-compatible signatures on `client.py` and `ptt.py` so existing callers and tests continue to work without modification.
