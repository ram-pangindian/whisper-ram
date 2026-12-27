pass

Command: `.\.venv\Scripts\python.exe -m pytest -v`
Result: 59 passed in 0.54s (Python 3.12.0, pytest 9.2.0)

Coverage against `spec.md`:
- AC-1 (Clipboard copy via lazy/injectable `pyperclip` & empty guard): `test_deliver_transcript_copies_to_clipboard_and_creates_daily_note`, `test_empty_and_whitespace_transcripts_are_ignored` PASSED
- AC-2 (Daily Markdown `notes_YYYY-MM-DD.md` via `pathlib`, header + `- [HH:MM] <text>`): `test_deliver_transcript_copies_to_clipboard_and_creates_daily_note`, `test_append_daily_note_appends_multiple_bullets_without_duplicate_header`, `test_empty_and_whitespace_transcripts_are_ignored` PASSED
- AC-3 (Partial failure isolation): `test_clipboard_failure_does_not_block_daily_note_append`, `test_note_write_failure_does_not_block_clipboard_copy` PASSED
- AC-4 (`.gitignore` & `ptt.py` default wiring + flags): `test_gitignore_excludes_notes_dir`, `test_ptt_main_wires_dual_output_by_default_and_respects_disable_flags` PASSED
- AC-5 (Headless automated `pytest` suite): All 59 tests pass offline without touching the host clipboard, live mic, or `whisper-server`.
