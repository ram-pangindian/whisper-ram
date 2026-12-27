# Specification — Feature 1.5: Dual Output (Clipboard & Daily Markdown Notes)

## Goal
Create a dual-output module (`src/whisper_app/output.py`) and wire it into `src/whisper_app/ptt.py` so every non-empty transcript is immediately copied to the system clipboard via `pyperclip` AND appended as a timestamped Markdown bullet (`- [HH:MM] <text>`) to a daily file (`notes/notes_YYYY-MM-DD.md`) using `pathlib`.

## User Stories / Behavior
1. **Instant clipboard paste:** As a user dictating into any app (VS Code, browser, Slack, terminal), as soon as Whisper finishes transcribing my speech, the cleaned text is on my system clipboard ready to paste with `Ctrl+V`.
2. **Automatic daily Markdown log:** Every non-empty transcript is also saved permanently as `- [HH:MM] <text>` inside `notes/notes_YYYY-MM-DD.md` (with a `# Notes — YYYY-MM-DD` header when the day's file is first created), so I never lose dictated notes even if I overwrite my clipboard later.
3. **Empty / whitespace-only protection:** Empty or whitespace-only transcripts are ignored — they never overwrite my clipboard and never write blank bullets to my daily Markdown file.
4. **Resilient partial failure:** If the clipboard is temporarily locked or unavailable, the Markdown note is still appended (and vice versa), with any error logged cleanly without crashing the background PTT listener.
5. **Configurable CLI integration:** Running `.\.venv\Scripts\python.exe .\src\whisper_app\ptt.py` enables dual output by default, with `--notes-dir` to choose where daily `.md` files live and `--no-clipboard` / `--no-notes` to toggle either output off.

## Acceptance Criteria
- **AC-1 (Clipboard output):**
  - `src/whisper_app/output.py` provides a clipboard copy helper (lazy `pyperclip.copy` default, injectable for tests) that copies the cleaned non-empty transcript text to the system clipboard.
  - Empty or whitespace-only input is skipped without calling `pyperclip.copy`.
- **AC-2 (Daily Markdown note appending):**
  - Uses `pathlib.Path` to resolve `<notes_dir>/notes_YYYY-MM-DD.md` (default `notes_dir = Path("notes")`), automatically creating parent directories (`mkdir(parents=True, exist_ok=True)`).
  - If the daily file does not yet exist (or is empty), writes `# Notes — YYYY-MM-DD\n\n` before appending the first bullet.
  - Appends `- [HH:MM] <text>\n` in UTF-8 using local 24-hour time (injectable `now_fn` for deterministic tests).
  - Empty or whitespace-only input is skipped without creating or modifying the file.
- **AC-3 (Dual output coordinator & partial failure isolation):**
  - `create_dual_output_handler(...)` / `handle_transcript(...)` executes both clipboard copy and daily note append (each toggleable via `enable_clipboard` / `enable_notes`).
  - If clipboard copy raises an exception, the error is logged cleanly AND the Markdown note append still executes (and vice versa).
  - Logs concise confirmation when copied/saved (e.g., `[Output] Copied to clipboard & appended to notes\notes_YYYY-MM-DD.md`).
- **AC-4 (`.gitignore` & `ptt.py` integration):**
  - `.gitignore` ignores `notes/` so personal dictated Markdown notes are not accidentally committed.
  - `ptt.main()` wires dual output into `on_transcript` by default (unless both `--no-clipboard` and `--no-notes` are passed, or `--no-transcribe` is passed), supporting `--notes-dir`, `--no-clipboard`, and `--no-notes`.
- **AC-5 (Automated headless tests):**
  - `tests/test_output.py` verifies AC-1 through AC-4 headlessly via `.\.venv\Scripts\python.exe -m pytest -v` using `tmp_path`, a fixed `now_fn`, and a fake `clipboard_copy` callable (zero real OS clipboard mutation, zero writes outside `tmp_path`).

## Non-Goals
- Auto-pasting (`Ctrl+V` keystroke simulation) into the active window.
- System tray icon (`pystray` / `Pillow`).
- Glossary / custom vocabulary prompt injection.
- Syncing notes to cloud services.

## Constraints
- **Headless testability:** `pyperclip` must be lazily imported in the default copy function and injectable so `pytest` never touches the host Windows clipboard.
- **UTF-8 & `pathlib`:** All file operations use `pathlib.Path` with explicit `encoding="utf-8"`.
- **No admin rights required:** Clipboard access and local file writes work as a standard Windows desktop user.
