# Implementation - Feature 3.3: One-Click Windows Launcher Script

## Files Created
- `start-whisper.bat` — Double-clickable Windows launcher at project root (no admin rights or ExecutionPolicy prompts) that activates `.venv` and invokes `src\whisper_app\launcher.py %*`.
- `src/whisper_app/launcher.py` — Process orchestrator reading `config.json`, reusing an existing `whisper-server` or spawning `whisper-server.exe` (bound strictly to loopback with `--suppress-nst` and `--vad -vm` when present, stdout/stderr redirected to `logs/whisper-server.log`), polling until ready, running `ptt.main()`, and cleanly terminating the spawned server on `Ctrl+C` or exit.
- `tests/test_launcher.py` — Headless `pytest` suite covering `start-whisper.bat`, `.gitignore`, command building, readiness polling (retries, early exit, timeout), server reuse, clean `Ctrl+C` shutdown + force-kill fallback, missing files, and CLI arg forwarding.

## Files Modified
- `.gitignore` — Added `logs/` to keep runtime server logs untracked.
- `src/whisper_app/__init__.py` — Exported `build_server_command`, `find_server_executable`, `is_server_ready`, `launch`, `terminate_process`, and `wait_for_server_ready`.

## Dependencies Added
- None (Python stdlib `subprocess`, `argparse`, `pathlib`, plus existing `requests`).

## How to Run Locally
1. Double-click `start-whisper.bat` in Windows Explorer, or run from PowerShell/CMD:
   ```powershell
   .\start-whisper.bat
   ```
2. Optional flags are forwarded directly to `ptt.py` (e.g., `.\start-whisper.bat --no-sound`).
3. Press `Ctrl+C` in the window to stop both `ptt.py` and the launcher-managed `whisper-server.exe` cleanly.
