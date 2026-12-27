# Clarifications — Feature 1.5: Dual Output (Clipboard & Daily Markdown Notes)

## Q1. Daily Markdown file location & `.gitignore`
- **Question:** Where should `notes_YYYY-MM-DD.md` files be saved?
- **Recommendation:** Save them in `notes/notes_YYYY-MM-DD.md` (auto-created via `pathlib`, overridable via `notes_dir` / `--notes-dir`) and add `notes/` to `.gitignore`.
- **Decision:** Accepted recommendation.

## Q2. New daily file heading & timestamp format
- **Question:** Should newly created `notes_YYYY-MM-DD.md` files include a Markdown heading before the first bullet?
- **Recommendation:** Write `# Notes — YYYY-MM-DD\n\n` when creating a new daily file, then append `- [HH:MM] <text>\n` in local 24-hour time.
- **Decision:** Accepted recommendation.

## Q3. Partial failure isolation
- **Question:** How should clipboard or file-write errors be handled?
- **Recommendation:** Isolate clipboard copy and Markdown append so a failure in one never blocks the other; log cleanly and keep the listener running.
- **Decision:** Accepted recommendation.

## Q4. Wiring into `ptt.py` by default
- **Question:** Should `ptt.py` automatically trigger dual output on every non-empty transcript?
- **Recommendation:** Yes — wire `output.py` into `ptt.main()` via `on_transcript` by default, with `--notes-dir`, `--no-clipboard`, and `--no-notes` CLI flags.
- **Decision:** Accepted recommendation.
