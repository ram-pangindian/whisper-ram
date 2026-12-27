# Implementation - Feature 3.2: External config.json Configuration

## Files Created
- `config.json` — Starter UTF-8 JSON configuration at project root with flat keys (`hotkey`, `mic_device`, `notes_dir`, `server_host`, `server_port`, `hold_to_start_seconds`, `glossary_path`, `request_timeout_seconds`, `sound_enabled`, `sound_volume`).
- `src/whisper_app/config.py` — `AppConfig` frozen dataclass (with `server_url` property and `to_dict()`), `load_config()` with silent fallback on missing file/keys and per-field validation/warnings (strictly enforcing loopback `server_host`), plus standalone CLI to print resolved config JSON.
- `tests/test_config.py` — Headless `pytest` suite covering starter `config.json`, missing/partial/unknown keys, malformed JSON, per-field invalid-value fallbacks, `ptt.main()` config loading & CLI override precedence, and `config.py` CLI.

## Files Modified
- `src/whisper_app/ptt.py` — Loads `config.json` (or `--config <path>`) at startup with precedence **CLI flags > `config.json` > built-in defaults**, adds `--config` and `--hotkey` flags, and wires all resolved settings.
- `src/whisper_app/__init__.py` — Exported `AppConfig`, `DEFAULT_CONFIG_PATH`, and `load_config`.

## Dependencies Added
- None (Python stdlib `json`, `dataclasses`, and `pathlib` only).

## How to Run Locally
1. Inspect the resolved effective configuration:
   ```powershell
   .\.venv\Scripts\python.exe .\src\whisper_app\config.py
   ```
2. Edit `config.json` in any text editor and start push-to-talk:
   ```powershell
   .\.venv\Scripts\python.exe .\src\whisper_app\ptt.py
   ```
3. Override any setting for a single run via CLI flags (e.g., `--hotkey alt_r`, `--config .\alt.json`, `--no-sound`).
