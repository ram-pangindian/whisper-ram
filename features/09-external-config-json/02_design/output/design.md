# Design - Feature 3.2: External config.json Configuration

## 1. Files to Create or Modify

| File | Action | Purpose |
|---|---|---|
| `config.json` | Create | Starter project-root UTF-8 JSON configuration with flat keys and safe defaults |
| `src/whisper_app/config.py` | Create | `AppConfig` frozen dataclass, `load_config()` loader with per-field validation and safe fallback defaults, and standalone JSON-inspection CLI |
| `src/whisper_app/ptt.py` | Modify | Load `config.json` (or `--config <path>`) at startup, add `--hotkey` and `--config` CLI flags, apply precedence `CLI > config.json > defaults`, and pass resolved settings to `AudioRecorder`, `PushToTalkListener`, `AudioFeedback`, and handlers |
| `src/whisper_app/__init__.py` | Modify | Export `AppConfig`, `DEFAULT_CONFIG_PATH`, `load_config` |
| `tests/test_config.py` | Create | Headless `pytest` suite covering starter `config.json`, missing file/keys, unknown keys, malformed JSON, per-field invalid-value fallbacks (including non-loopback host), `ptt.main()` config loading & CLI override precedence, and `config.py` CLI |

## 2. Module Interfaces & Data Flow

### `src/whisper_app/config.py`
```python
DEFAULT_CONFIG_PATH = Path("config.json")

@dataclass(frozen=True)
class AppConfig:
    hotkey: str = "ctrl_r"
    mic_device: int | str | None = None
    notes_dir: Path = DEFAULT_NOTES_DIR
    server_host: str = DEFAULT_SERVER_HOST
    server_port: int = DEFAULT_SERVER_PORT
    hold_to_start_seconds: float = 1.5
    glossary_path: Path | None = DEFAULT_GLOSSARY_PATH
    request_timeout_seconds: float = 30.0
    sound_enabled: bool = True
    sound_volume: float = DEFAULT_VOLUME

    @property
    def server_url(self) -> str: ...
    def to_dict(self) -> dict[str, Any]: ...

def load_config(
    config_path: Path | str | None = DEFAULT_CONFIG_PATH,
    *,
    log_fn: Callable[[str], None] | None = None,
) -> AppConfig: ...
```
- **`server_url` property:** Formats `http://[::1]:{port}/inference` when `server_host == "::1"`, otherwise `http://{server_host}:{server_port}/inference`.
- **Validation rules in `load_config()`:**
  - Missing file or `config_path is None` -> returns `AppConfig()` silently.
  - `OSError`, `UnicodeDecodeError`, `json.JSONDecodeError`, or non-`dict` JSON root -> logs `[Config] Warning: ...` and returns `AppConfig()`.
  - Each field validated independently (rejecting `bool` where `int`/`float` is expected, enforcing `server_host in LOOPBACK_HOSTS`, `1 <= server_port <= 65535`, `hold_to_start_seconds >= 0`, `request_timeout_seconds > 0`, `0.0 <= sound_volume <= 1.0`, non-empty strings for `hotkey`/`notes_dir`). Invalid fields log a per-field warning and fall back to their default value without discarding valid sibling fields.
  - Unknown keys are silently ignored.

### `src/whisper_app/ptt.py` Startup Resolution
- `_build_parser()` adds:
  - `--config` (`type=Path`, `default=DEFAULT_CONFIG_PATH`)
  - `--hotkey` (`default=None`)
- Existing overridable flags (`--hold-seconds`, `--device`, `--url`, `--timeout`, `--notes-dir`, `--glossary`) switch their argparse default to `None` so `main()` can distinguish "explicitly passed on CLI" from "omitted (inherit from `config.json`)".
- Resolution order in `main()`:
  1. Load `cfg = load_config(args.config, log_fn=log_fn)`.
  2. Resolve each setting via `CLI flag if provided else cfg.<field>`.
  3. Validate CLI-overridden `--timeout` (`> 0`) and `--hold-seconds` (`>= 0`).
  4. Wire resolved `hotkey`, `hold_to_start_seconds`, `mic_device`, `server_url`, `timeout`, `notes_dir`, `glossary_path`, `sound_enabled`, and `sound_volume` into `AudioRecorder`, `PushToTalkListener`, `AudioFeedback`, `create_transcription_handler`, and `create_dual_output_handler`.
  5. Display the resolved hotkey name in startup/recording logs.

## 3. Threading, Error Handling & Edge Cases
- **Startup-only read:** `config.json` is read once synchronously at startup before spawning the keyboard listener thread (zero runtime lock contention).
- **Privacy invariant:** `server_host` in `config.json` is restricted to `LOOPBACK_HOSTS` (`127.0.0.1`, `localhost`, `::1`); non-loopback values warn and fall back to `127.0.0.1` (and `client.py` still enforces `validate_loopback_url` as a second layer).
- **Backward compatibility:** Direct Python callers of `PushToTalkListener`, `AudioRecorder`, `AudioFeedback`, and `create_transcription_handler` keep all existing defaults; `ptt.main()` with default `config.json` produces identical defaults to prior features.

## 4. Automated Test Plan (`tests/test_config.py`)
All tests run headlessly in `.venv` via `pytest`:
1. **Starter `config.json` validation:** Repo-root `config.json` exists, loads cleanly with zero warnings, and matches expected default values.
2. **Missing file, partial keys & unknown keys:**
   - Non-existent path returns `AppConfig()` with no warnings.
   - Partial JSON overrides only specified keys while defaulting the rest.
   - Unknown keys (e.g., `"_comment"`) are ignored silently.
3. **Malformed JSON & non-object root:** Logs warning and falls back to default `AppConfig()`.
4. **Per-field invalid-value fallbacks:**
   - Non-loopback `server_host` (`"0.0.0.0"`, `"example.com"`), out-of-range `server_port`, negative `hold_to_start_seconds`, `bool` passed as numeric field, invalid `sound_volume`, empty `hotkey` -> each logs a warning and falls back to its default while preserving other valid keys.
   - IPv6 loopback `"::1"` formats `server_url` as `"http://[::1]:8765/inference"`.
5. **`ptt.main()` config integration & CLI precedence:**
   - Custom `--config <tmp_file>` applies custom `hotkey`, `hold_to_start_seconds`, `server_host`/`server_port`, `notes_dir`, `glossary_path`, and `sound_enabled: false`.
   - Explicit CLI flags (`--hotkey`, `--url`, `--notes-dir`, `--glossary`, `--no-glossary`, `--no-sound`) override `config.json`.
6. **Standalone `config.py` CLI test:** Prints valid formatted JSON matching the resolved config and exits `0`.
