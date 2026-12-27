# Design — Feature 1.5: Dual Output (Clipboard & Daily Markdown Notes)

## 1. Files to Create or Modify

| Path | Action | Purpose |
|---|---|---|
| `src/whisper_app/output.py` | Create | `copy_to_clipboard()`, `append_daily_note()`, `deliver_transcript()`, and `create_dual_output_handler()` using `pyperclip` and `pathlib` |
| `src/whisper_app/ptt.py` | Modify | Wire dual output into `ptt.main()` by default (`--notes-dir`, `--no-clipboard`, `--no-notes`, plus injectable `clipboard_copy` / `now_fn`) |
| `src/whisper_app/__init__.py` | Modify | Export `DEFAULT_NOTES_DIR`, `OutputResult`, `append_daily_note`, `copy_to_clipboard`, `create_dual_output_handler`, `deliver_transcript` |
| `.gitignore` | Modify | Add `notes/` so personal dictated Markdown notes stay local |
| `tests/test_output.py` | Create | Automated headless `pytest` suite covering AC-1 through AC-5 with `tmp_path`, fixed `now_fn`, and fake `clipboard_copy` |
| `tests/test_ptt_transcription.py` | Modify | Pass `tmp_path` + fake `clipboard_copy` in the CLI default-mode test so `pytest` never touches the host clipboard or workspace `notes/` |

No new third-party dependencies are required (`pyperclip` is already installed in `.venv`).

---

## 2. Module Interfaces & Data Flow

### `src/whisper_app/output.py`

```python
DEFAULT_NOTES_DIR = Path("notes")

@dataclass(frozen=True)
class OutputResult:
    copied: bool
    note_path: Path | None
    clipboard_error: str | None = None
    note_error: str | None = None

def _default_clipboard_copy(text: str) -> None: ...  # lazy `import pyperclip`

def get_daily_note_path(
    notes_dir: Path | str = DEFAULT_NOTES_DIR,
    *,
    now: datetime | None = None,
) -> Path: ...

def copy_to_clipboard(
    text: str,
    *,
    clipboard_copy: Callable[[str], None] | None = None,
) -> bool: ...

def append_daily_note(
    text: str,
    *,
    notes_dir: Path | str = DEFAULT_NOTES_DIR,
    now_fn: Callable[[], datetime] | None = None,
) -> Path | None: ...

def deliver_transcript(
    text: str,
    *,
    notes_dir: Path | str = DEFAULT_NOTES_DIR,
    enable_clipboard: bool = True,
    enable_notes: bool = True,
    clipboard_copy: Callable[[str], None] | None = None,
    now_fn: Callable[[], datetime] | None = None,
    log_fn: Callable[[str], None] = print,
) -> OutputResult: ...

def create_dual_output_handler(
    *,
    notes_dir: Path | str = DEFAULT_NOTES_DIR,
    enable_clipboard: bool = True,
    enable_notes: bool = True,
    clipboard_copy: Callable[[str], None] | None = None,
    now_fn: Callable[[], datetime] | None = None,
    log_fn: Callable[[str], None] = print,
) -> Callable[[str], OutputResult]: ...
```

### Data Flow
1. `deliver_transcript(text, ...)` strips `text`; if empty, returns `OutputResult(copied=False, note_path=None)` immediately without touching the clipboard or filesystem.
2. **Clipboard step** (when `enable_clipboard=True`):
   - Calls `copy_to_clipboard(cleaned, clipboard_copy=clipboard_copy)` (defaulting to lazy `pyperclip.copy`).
   - Any exception is caught, stored in `clipboard_error`, and logged via `log_fn("[Output] Clipboard error: ...")` — does **not** abort the note append step.
3. **Daily Markdown step** (when `enable_notes=True`):
   - Acquires a module-level `_file_lock = threading.Lock()` so concurrent worker threads never interleave lines.
   - Resolves `note_path = Path(notes_dir) / f"notes_{timestamp:%Y-%m-%d}.md"`.
   - Creates `note_path.parent.mkdir(parents=True, exist_ok=True)`.
   - Checks whether `note_path` is missing or has size `0`: if so, writes `# Notes — YYYY-MM-DD\n\n` first.
   - Appends `- [HH:MM] <cleaned>\n` in UTF-8.
   - Any `OSError` / exception is caught, stored in `note_error`, and logged via `log_fn("[Output] Note write error: ...")` — does **not** affect the clipboard step or crash the listener.
4. Logs concise confirmation summarizing whichever outputs succeeded (e.g., `[Output] Copied to clipboard & saved to notes\notes_2026-12-27.md`).

### Wiring into `src/whisper_app/ptt.py`
- New CLI flags in `_build_parser()`:
  - `--notes-dir` (default `notes`)
  - `--no-clipboard` (`action="store_true"`)
  - `--no-notes` (`action="store_true"`)
- In `ptt.main(...)`:
  - When `not args.no_transcribe` and caller did not pass a custom `on_transcript`:
    - If `not (args.no_clipboard and args.no_notes)`, builds `on_transcript = create_dual_output_handler(notes_dir=args.notes_dir, enable_clipboard=not args.no_clipboard, enable_notes=not args.no_notes, clipboard_copy=clipboard_copy, now_fn=now_fn, log_fn=log_fn)`.
  - If caller explicitly passes `on_transcript`, respects caller's hook directly (100% backward-compatible).

---

## 3. Error Handling & Edge Cases

| Case | Behavior |
|---|---|
| Empty or whitespace-only transcript (`""`, `"   \n"`) | Returns `OutputResult(copied=False, note_path=None)`; clipboard untouched, no file/directory created |
| `pyperclip.copy` raises (e.g., Windows clipboard locked) | Logged as `[Output] Clipboard error: ...`; daily Markdown file is still written |
| File write raises `OSError` / `PermissionError` | Logged as `[Output] Note write error: ...`; clipboard copy still succeeds |
| Multiple transcripts on the same day | Heading `# Notes — YYYY-MM-DD` written once; subsequent transcripts append `- [HH:MM] <text>` cleanly |
| Date rolls over past midnight | `now_fn()` resolves the new `notes_YYYY-MM-DD.md` automatically |
| Non-ASCII / Unicode transcripts (e.g., em-dashes, accents) | Written with explicit `encoding="utf-8"` |
| Concurrent background transcription threads | `_file_lock` serializes daily note appends |

---

## 4. Automated Test Plan (`tests/test_output.py`)

All tests run headlessly via `.\.venv\Scripts\python.exe -m pytest -v` using `tmp_path`, fixed `datetime` via `now_fn`, and fake `clipboard_copy`:

- `test_deliver_transcript_copies_to_clipboard_and_creates_daily_note` (AC-1, AC-2): verifies fake clipboard receives exact trimmed text, `notes_2026-12-27.md` is created under `tmp_path` with `# Notes — 2026-12-27` and `- [08:30] hello world`.
- `test_append_daily_note_appends_multiple_bullets_without_duplicate_header` (AC-2): appends two transcripts at different timestamps on the same day, asserts heading appears once and both `- [HH:MM] ...` bullets exist in order.
- `test_empty_and_whitespace_transcripts_are_ignored` (AC-1, AC-2): verifies clipboard is never called and no directory/file is created.
- `test_clipboard_failure_does_not_block_daily_note_append` (AC-3): fake `clipboard_copy` raises `RuntimeError`, asserts error logged, `result.copied is False`, and Markdown bullet still written.
- `test_note_write_failure_does_not_block_clipboard_copy` (AC-3): passes an invalid/unwritable path (e.g., file-as-directory collision), asserts clipboard still copied (`result.copied is True`) and note error logged.
- `test_gitignore_excludes_notes_dir` (AC-4): asserts `notes/` is in `.gitignore`.
- `test_ptt_main_wires_dual_output_by_default_and_respects_disable_flags` (AC-4): runs `ptt.main(["--notes-dir", str(tmp_path)], ...)` with mocked transcription, asserts clipboard + `notes_YYYY-MM-DD.md` updated; then tests `--no-clipboard` and `--no-notes`.
