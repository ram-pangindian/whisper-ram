# Specification - Feature 3.3: One-Click Windows Launcher Script

## Goal
Provide a one-click Windows launcher (`start-whisper.bat` + `src/whisper_app/launcher.py`) that starts `whisper-server.exe` bound strictly to `127.0.0.1:8765` (from `config.json`), polls until the server is ready, runs `ptt.py` inside `.venv`, and cleanly terminates both processes on `Ctrl+C` without leaving orphan background processes.

## User Stories / Behavior
- **As a Windows user**, I want to double-click `start-whisper.bat` (or run `.\start-whisper.bat` in PowerShell/CMD) without admin rights or ExecutionPolicy prompts to start the entire Whisper stack in one step.
- **As a user**, I want the launcher to wait automatically until `whisper-server.exe` finishes loading the model and responds on `127.0.0.1:8765` before starting `ptt.py`.
- **As a user who already has `whisper-server` running**, I want the launcher to detect and reuse the existing server cleanly instead of failing on a port conflict, and leave that pre-existing server running when I exit.
- **As a user pressing `Ctrl+C`**, I want both `ptt.py` and the launcher-owned `whisper-server.exe` to shut down cleanly with zero orphan processes left in Task Manager.

## Acceptance Criteria
1. **Double-clickable Windows entry point (`start-whisper.bat`):**
   - `start-whisper.bat` exists at the project root, resolves its own directory (`%~dp0`), verifies `.venv\Scripts\python.exe` exists (printing a clear error if missing), activates `.venv`, and launches `src\whisper_app\launcher.py` forwarding any extra CLI arguments (`%*`).
2. **Server discovery & command construction (`src/whisper_app/launcher.py`):**
   - Reads `server_host` and `server_port` from `config.json` via `load_config()` (defaulting strictly to `127.0.0.1:8765`).
   - Resolves `whisper-server.exe` under `bin\whisper\Release\whisper-server.exe` or `bin\whisper\whisper-server.exe`, and checks that `models\ggml-small.en-q5_1.bin` exists (returning a clear error and exit code `1` if missing).
   - Builds the launch command with `--host <server_host> --port <server_port> --suppress-nst`, and automatically appends `--vad -vm models\ggml-silero-v5.1.2.bin` when the Silero VAD model exists.
3. **Reuse-if-running & readiness polling:**
   - Before spawning `whisper-server.exe`, probes `http://{host}:{port}/`. If already reachable, logs a clear notice and runs `ptt.py` without spawning or later killing `whisper-server.exe`.
   - When spawning `whisper-server.exe`, redirects stdout/stderr to `logs/whisper-server.log` (creating `logs/` automatically) and polls `http://{host}:{port}/` every `0.25s` up to `30s` (configurable).
   - If `whisper-server.exe` exits early during polling or times out after `30s`, terminates the process (if still alive), prints the tail of `logs/whisper-server.log` when available, and exits with code `1`.
4. **In-process / `.venv` execution of `ptt.py` & clean `Ctrl+C` shutdown:**
   - Once the server is ready, runs `ptt.main(ptt_args)` inside `.venv`.
   - In a `finally` block (covering `KeyboardInterrupt` / `Ctrl+C`, normal exit, or unexpected exception), terminates the launcher-owned `whisper-server.exe`, waits up to `5s`, and force-kills (`kill()`) if it does not exit in time.
5. **Git hygiene:**
   - `logs/` is excluded in `.gitignore`.
6. **Automated tests pass:**
   - All new and existing `pytest` tests pass headlessly inside `.venv` without spawning a real `whisper-server.exe` or binding any local network port.

## Non-Goals
- No macOS/Linux `.sh` launcher (user's OS is Windows).
- No Windows Startup folder / Task Scheduler auto-start installation in this feature.
- No system tray icon (separate upcoming feature).

## Constraints
- No admin privileges required; no PowerShell ExecutionPolicy changes required.
- Strictly loopback-only (`127.0.0.1` / `localhost` / `::1` enforced by `load_config()`).
- Process spawning (`subprocess.Popen`), HTTP readiness probing (`requests.get`), and `ptt.main` execution must be injectable/mockable for deterministic headless `pytest` testing.
