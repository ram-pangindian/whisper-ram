# Design - Feature 3.3: One-Click Windows Launcher Script

## 1. Files to Create or Modify

| File | Action | Purpose |
|---|---|---|
| `start-whisper.bat` | Create | Double-clickable Windows launcher at project root (no admin rights or ExecutionPolicy prompts) that activates `.venv` and runs `src/whisper_app/launcher.py`, forwarding extra CLI args (`%*`) |
| `src/whisper_app/launcher.py` | Create | Process orchestrator: reads `config.json`, reuses an existing server or spawns `whisper-server.exe` (with `--suppress-nst` and `--vad -vm` when present, stdout/stderr redirected to `logs/whisper-server.log`), polls until ready, runs `ptt.main()`, and guarantees clean shutdown on `Ctrl+C` |
| `.gitignore` | Modify | Add `logs/` so runtime server logs stay untracked |
| `src/whisper_app/__init__.py` | Modify | Export public launcher helpers (`build_server_command`, `find_server_executable`, `is_server_ready`, `launch`, `terminate_process`, `wait_for_server_ready`) |
| `tests/test_launcher.py` | Create | Headless `pytest` suite covering `start-whisper.bat`, `.gitignore`, server command construction, readiness polling (ready, early crash, timeout), reuse-existing-server behavior, clean `Ctrl+C` shutdown + force-kill fallback, and CLI arg forwarding |

## 2. Module Interfaces & Data Flow

### `start-whisper.bat`
- Changes working directory to `%~dp0` (project root) so double-clicking from any location works reliably.
- Verifies `.venv\Scripts\python.exe` exists; if missing, prints a clear error and exits with code `1`.
- Activates `.venv\Scripts\activate.bat` (when present) and invokes `".venv\Scripts\python.exe" "src\whisper_app\launcher.py" %*`.

### `src/whisper_app/launcher.py`
```python
def find_server_executable(candidates=DEFAULT_SERVER_CANDIDATES) -> Path | None: ...
def build_server_command(
    server_exe: Path | str,
    model_path: Path | str,
    *,
    host: str,
    port: int,
    vad_model_path: Path | str | None = None,
) -> list[str]: ...
def get_health_url(host: str, port: int) -> str: ...
def is_server_ready(health_url: str, *, http_get=None, timeout: float = 1.0) -> bool: ...
def wait_for_server_ready(
    health_url: str,
    process: Any,
    *,
    timeout_seconds: float = 30.0,
    poll_interval: float = 0.25,
    http_get=None,
    monotonic_fn=time.monotonic,
    sleep_fn=time.sleep,
) -> tuple[bool, str]: ...
def terminate_process(
    process: Any,
    *,
    timeout_seconds: float = 5.0,
    log_fn: Callable[[str], None] | None = None,
) -> None: ...
def launch(...) -> int: ...
def main(argv: list[str] | None = None, ...) -> int: ...
```
- **Lifecycle flow in `launch()`:**
  1. Load `AppConfig` from `config.json` (or `--config <path>`).
  2. Build `health_url = get_health_url(cfg.server_host, cfg.server_port)`.
  3. Probe `is_server_ready(health_url)`:
     - **Already running:** Log `[Launcher] Reusing existing whisper-server at {health_url}` and set `owned_process = None`.
     - **Not running:** Locate `whisper-server.exe` and verify `model_path` exists (exit `1` with clear message if either is missing). Create `logs/`, open `logs/whisper-server.log`, spawn `whisper-server.exe` with `subprocess.Popen` (using `CREATE_NEW_PROCESS_GROUP` on Windows so `Ctrl+C` is coordinated deterministically by Python), and poll via `wait_for_server_ready()`. If it exits early or times out, terminate it, print the log tail, and exit `1`.
  4. Run `ptt.main(forwarded_args)` inside `try ... except KeyboardInterrupt: return 0 finally: ...`.
  5. In `finally`: if `owned_process is not None`, call `terminate_process(owned_process, timeout_seconds=5.0)` (sends `terminate()`, waits up to 5s, falls back to `kill()` on timeout) and close the log file handle.

## 3. Threading, Error Handling & Edge Cases
- **No orphan processes:** `finally` block runs on normal exit, `Ctrl+C` (`KeyboardInterrupt`), or unexpected exception, ensuring `whisper-server.exe` is always terminated when spawned by the launcher.
- **External server safety:** Never kills a pre-existing `whisper-server.exe` that the launcher did not spawn.
- **Early crash diagnostics:** If `whisper-server.exe` crashes during startup (e.g., bad model path), polling aborts on the very next check instead of waiting 30s and prints the tail of `logs/whisper-server.log`.
- **Arg forwarding:** `parse_known_args()` forwards unknown CLI flags (e.g., `--no-sound`, `--hotkey`, `--no-glossary`, `--notes-dir`) straight to `ptt.main()`, and also forwards `--config <path>` when specified.

## 4. Automated Test Plan (`tests/test_launcher.py`)
All tests run headlessly in `.venv` via `pytest` with fake `Popen` / `http_get` / `ptt_runner` (no real subprocesses or sockets):
1. **`start-whisper.bat` & `.gitignore` checks:** Verify `start-whisper.bat` exists at repo root, checks `.venv\Scripts\python.exe`, invokes `launcher.py`, forwards `%*`, and `.gitignore` excludes `logs/`.
2. **Server command construction:** Includes `--host`, `--port`, `--suppress-nst`, and conditionally includes `--vad -vm <path>` only when VAD model file exists.
3. **Readiness polling tests:**
   - Succeeds after 2 transient connection errors before HTTP 200.
   - Aborts immediately when `process.poll()` returns non-None exit code.
   - Returns timeout failure when deadline expires.
4. **Reuse-existing-server test:** When `is_server_ready()` is initially `True`, `popen_fn` is never called, `ptt_runner` runs, and no process is terminated on exit.
5. **Full spawn + `Ctrl+C` clean shutdown test:** Spawns fake server -> polls until ready -> `ptt_runner` raises `KeyboardInterrupt` -> returns `0` and verifies `terminate()` was called on the spawned process.
6. **Force-kill fallback test:** When `process.wait()` raises `subprocess.TimeoutExpired`, `terminate_process()` calls `process.kill()`.
7. **Missing executable / model & CLI arg forwarding tests:** Missing binary/model returns exit code `1` cleanly; extra CLI flags (e.g., `--no-sound`) are forwarded to `ptt_runner`.
