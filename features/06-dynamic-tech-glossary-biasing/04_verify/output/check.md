pass

Command: `.\.venv\Scripts\python.exe -m pytest -v`
Result: 69 passed in 4.14s (10 new tests in `tests/test_glossary.py`, 59 existing tests).

Acceptance criteria verified:
- Starter `glossary.txt` exists at project root and parses to a non-empty prompt strictly under 150 words (93 words).
- `#` comments, blank lines, extra whitespace, and trailing commas are cleanly stripped/normalized.
- `glossary.txt` is read fresh on every transcription request (edits and deletion take effect immediately with zero restart).
- `client.py` sends `"prompt"` in HTTP POST `data` only when non-empty and omits it when `None` or whitespace-only.
- Prompts exceeding 150 words log a non-blocking warning while still sending the prompt.
- Missing, empty, or unreadable (`OSError` / `UnicodeDecodeError`) glossary files fall back gracefully without breaking transcription.
- `ptt.py` supports `--glossary <path>` and `--no-glossary` CLI flags.
