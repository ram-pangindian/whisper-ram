# Implementation Summary — Feature 1.5: Dual Output (Clipboard & Daily Markdown Notes)

## Files Created / Modified
- `src/whisper_app/output.py` — Added `copy_to_clipboard()` (lazy/injectable `pyperclip.copy`), `append_daily_note()` (UTF-8 `pathlib.Path`, thread-locked, `# Notes — YYYY-MM-DD` header on new files, `- [HH:MM] <text>` bullets), `deliver_transcript()` (isolated clipboard vs. file-write error handling), and `create_dual_output_handler()`.
- `src/whisper_app/ptt.py` — Wired dual output into `ptt.main()` by default via `on_transcript`, adding `--notes-dir`, `--no-clipboard`, and `--no-notes` flags.
- `src/whisper_app/__init__.py` — Exported `DEFAULT_NOTES_DIR`, `OutputResult`, `append_daily_note`, `copy_to_clipboard`, `create_dual_output_handler`, `deliver_transcript`, and `get_daily_note_path`.
- `.gitignore` — Added `notes/` to keep personal dictated Markdown notes out of git.
- `tests/test_output.py` — 7 headless `pytest` tests covering AC-1 through AC-5.
- `tests/test_ptt_transcription.py` — Updated CLI test to inject `tmp_path` and fake `clipboard_copy` so `pytest` stays 100% isolated from the host clipboard and workspace `notes/`.

## Dependencies Added
None (`pyperclip` is already installed in `.venv`).

## How to Run Locally
1. Ensure `whisper-server.exe` is running on `127.0.0.1:8765`.
2. Start Whisper push-to-talk (clipboard + daily Markdown notes enabled by default):
   ```powershell
   .\.venv\Scripts\python.exe .\src\whisper_app\ptt.py
   ```
   - Hold Right Ctrl for 1.5s -> speak -> tap Right Ctrl to stop.
   - The transcript is immediately on your clipboard (`Ctrl+V`) AND appended to `notes\notes_YYYY-MM-DD.md` as `- [HH:MM] <text>`.
   - Optional flags: `--notes-dir path\to\notes`, `--no-clipboard`, `--no-notes`.
3. Run automated tests:
   ```powershell
   .\.venv\Scripts\python.exe -m pytest -v
   ```
