pass

Command: `.\.venv\Scripts\python.exe -m pytest -v`
Result: 97 passed in 1.17s (6 new tests in `tests/test_config.py`, 91 existing tests).

Acceptance criteria verified:
- Starter `config.json` exists at project root and loads cleanly with zero warnings into default `AppConfig`.
- `load_config()` silently falls back to built-in defaults on missing file or missing keys and silently ignores unknown keys.
- Malformed JSON, non-object JSON roots, and invalid per-field values (including non-loopback `server_host`, out-of-range `server_port`, negative `hold_to_start_seconds`, booleans in numeric fields, out-of-range `sound_volume`) log clear warnings and fall back safely while preserving valid sibling keys.
- `ptt.main()` loads `config.json` (or `--config <path>`) at startup and applies precedence **CLI flags > `config.json` > built-in defaults**.
- `config.py` standalone CLI prints formatted resolved JSON and exits `0`.
