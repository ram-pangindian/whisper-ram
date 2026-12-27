# Specification - Feature 3.2: External config.json Configuration

## Goal
Externalize Whisper's hardcoded runtime settings (hotkey, microphone device ID, notes output directory, `whisper-server` host/port, hold-to-start duration, glossary path, request timeout, and audio feedback settings) into a plain-text `config.json` file at the project root, loaded at startup with safe fallback defaults when the file or any key is missing or invalid.

## User Stories / Behavior
- **As a user customizing Whisper**, I want to edit `config.json` in any text editor to change my hotkey, mic device ID/name, notes folder, server host/port, hold duration, glossary path, or sound settings without touching Python source code.
- **As a user**, I want missing `config.json`, missing individual keys, or typos in a single field to fall back safely to built-in defaults (logging a clear warning on malformed JSON or invalid values) instead of crashing startup.
- **As a CLI user**, I want explicit CLI flags (e.g., `--hotkey`, `--device`, `--notes-dir`, `--url`, `--hold-seconds`, `--glossary`, `--timeout`, `--no-sound`) to override `config.json` for one-off sessions, and `--config <path>` to load an alternate config file.
- **As a user verifying my setup**, I want to run `.\.venv\Scripts\python.exe .\src\whisper_app\config.py` to print the resolved effective configuration as JSON.

## Acceptance Criteria
1. **Starter `config.json` at project root:**
   - A valid UTF-8 `config.json` file exists at the project root containing all documented keys with safe defaults:
     - `hotkey`: `"ctrl_r"`
     - `mic_device`: `null`
     - `notes_dir`: `"notes"`
     - `server_host`: `"127.0.0.1"`
     - `server_port`: `8765`
     - `hold_to_start_seconds`: `1.5`
     - `glossary_path`: `"glossary.txt"`
     - `request_timeout_seconds`: `30.0`
     - `sound_enabled`: `true`
     - `sound_volume`: `0.3`
2. **Typed config loader (`src/whisper_app/config.py`):**
   - Exposes `AppConfig` (frozen dataclass with `server_url` property returning `http://{host}:{port}/inference`, bracketing IPv6 `::1` as `[::1]`) and `load_config(config_path=DEFAULT_CONFIG_PATH, *, log_fn=None) -> AppConfig`.
   - Missing file or missing keys silently fall back to `AppConfig()` defaults.
   - Unknown JSON keys are silently ignored.
   - Malformed JSON, non-object top-level JSON, or `OSError` / `UnicodeDecodeError` logs a warning via `log_fn` and returns default `AppConfig()`.
3. **Per-field validation with safe fallback:**
   - `hotkey`: non-empty string; otherwise warns and falls back to `"ctrl_r"`.
   - `mic_device`: `None`, `int`, or non-empty `str` (rejecting `bool`); otherwise warns and falls back to `None`.
   - `notes_dir`: non-empty string -> `Path`; otherwise warns and falls back to `Path("notes")`.
   - `server_host`: string strictly in `LOOPBACK_HOSTS` (`127.0.0.1`, `localhost`, `::1`); non-loopback or invalid warns and falls back to `"127.0.0.1"`.
   - `server_port`: integer in `1..65535` (rejecting `bool`); otherwise warns and falls back to `8765`.
   - `hold_to_start_seconds`: non-negative number (`>= 0`, rejecting `bool`); otherwise warns and falls back to `1.5`.
   - `glossary_path`: `None` or non-empty string -> `Path | None`; otherwise warns and falls back to `Path("glossary.txt")`.
   - `request_timeout_seconds`: positive number (`> 0`, rejecting `bool`); otherwise warns and falls back to `30.0`.
   - `sound_enabled`: `bool`; otherwise warns and falls back to `True`.
   - `sound_volume`: number in `0.0..1.0` (rejecting `bool`); otherwise warns and falls back to `0.3`.
4. **`ptt.py` startup integration & CLI precedence:**
   - `ptt.main()` loads `config.json` (or `--config <path>`) at startup.
   - Any explicitly passed CLI flag (`--hotkey`, `--hold-seconds`, `--device`, `--url`, `--timeout`, `--notes-dir`, `--glossary`, `--no-glossary`, `--no-sound`) overrides the corresponding `config.json` value; omitted CLI flags inherit from `config.json`.
   - `PushToTalkListener` receives the resolved `hotkey` and `hold_to_start_seconds`; `AudioRecorder` receives `mic_device`; `AudioFeedback` receives `sound_enabled` and `sound_volume`; transcription/output handlers receive resolved `server_url`, `request_timeout_seconds`, `glossary_path`, and `notes_dir`.
5. **Standalone config inspection CLI:**
   - Running `src/whisper_app/config.py` (with optional `--config <path>`) prints the resolved `AppConfig` as formatted JSON and exits `0`.
6. **Automated tests pass:**
   - All new and existing `pytest` tests pass headlessly inside `.venv`.

## Non-Goals
- No hot-reloading of `config.json` mid-session (loaded at startup per request; `glossary.txt` continues to hot-reload on every transcription).
- No GUI settings dialog.
- No new third-party dependencies (Python stdlib `json` + `pathlib` + `dataclasses` only).

## Constraints
- Offline and strictly loopback-only (`server_host` validation refuses non-loopback hosts and falls back to `127.0.0.1`).
- Plain-text UTF-8 `config.json` tracked in git as a starter config.
- Full backward compatibility for all existing module constructors and 91 existing `pytest` tests.
