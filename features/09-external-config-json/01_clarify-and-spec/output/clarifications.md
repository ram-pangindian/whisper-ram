# Clarifications - Feature 3.2: External config.json Configuration

All recommendations were accepted by the user (`accept all`).

1. **File location & flat JSON schema (`config.json`)**
   - **Decision:** Place starter `config.json` at project root with flat keys: `hotkey` (`"ctrl_r"`), `mic_device` (`null`), `notes_dir` (`"notes"`), `server_host` (`"127.0.0.1"`), `server_port` (`8765`), `hold_to_start_seconds` (`1.5`), `glossary_path` (`"glossary.txt"`), `request_timeout_seconds` (`30.0`), `sound_enabled` (`true`), `sound_volume` (`0.3`).
2. **Precedence between CLI flags and `config.json`**
   - **Decision:** **CLI flags > `config.json` > built-in defaults**, plus `--config <path>` and `--hotkey <name>` CLI flags on `ptt.py`.
3. **Handling missing, malformed, or invalid values**
   - **Decision:** Missing file/keys silently fall back to built-in defaults; malformed JSON / read error logs a warning and falls back to defaults; invalid field values (including non-loopback `server_host`, out-of-range `server_port`, negative `hold_to_start_seconds`, out-of-range `sound_volume`) log a per-field warning and fall back to that field's safe default.
4. **Unknown keys in `config.json`**
   - **Decision:** Silently ignore unrecognized keys so `config.json` stays forward-compatible and supports `"_comment"` annotations.
5. **Inspecting resolved configuration**
   - **Decision:** Running `src/whisper_app/config.py` directly (with optional `--config <path>`) prints the resolved effective configuration as formatted JSON and exits `0`.
