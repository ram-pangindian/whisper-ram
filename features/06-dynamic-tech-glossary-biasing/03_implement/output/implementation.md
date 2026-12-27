# Implementation - Feature 2.1: Dynamic Tech Glossary Biasing

## Files Created
- `glossary.txt` — Starter UTF-8 plain-text IT/software engineering glossary (93 words, strictly under 150 words) organized with `#` category comments.
- `src/whisper_app/glossary.py` — Stateless glossary parser (`parse_glossary_text`), word counter (`count_glossary_words`), and fresh-from-disk loader (`load_glossary_prompt`) with >150-word warning and graceful missing/empty/error fallbacks.
- `tests/test_glossary.py` — Headless `pytest` suite covering starter `glossary.txt`, parser rules, error/warning handling, `client.py` `prompt` form field, hot-reload across consecutive requests, and `ptt.py` CLI flags.

## Files Modified
- `src/whisper_app/client.py` — Added optional `prompt: str | None = None` to `transcribe_wav_bytes()` and `transcribe_wav_file()`; sends `data["prompt"]` only when non-empty.
- `src/whisper_app/ptt.py` — Reads `glossary.txt` fresh inside `create_transcription_handler()` worker on every transcription request; added `--glossary <path>` and `--no-glossary` CLI flags.
- `src/whisper_app/__init__.py` — Exported `DEFAULT_GLOSSARY_PATH`, `MAX_RECOMMENDED_WORDS`, `count_glossary_words`, `load_glossary_prompt`, and `parse_glossary_text`.

## Dependencies Added
- None (Python stdlib `pathlib` only).

## How to Run Locally
1. Ensure `whisper-server.exe` is running on `http://127.0.0.1:8765`.
2. Start push-to-talk with default `glossary.txt`:
   ```powershell
   .\.venv\Scripts\python.exe .\src\whisper_app\ptt.py
   ```
3. Edit and save `glossary.txt` anytime — changes apply on the very next recording with no restart.
4. Optional flags:
   - Custom glossary path: `.\.venv\Scripts\python.exe .\src\whisper_app\ptt.py --glossary .\my-terms.txt`
   - Disable glossary biasing: `.\.venv\Scripts\python.exe .\src\whisper_app\ptt.py --no-glossary`
