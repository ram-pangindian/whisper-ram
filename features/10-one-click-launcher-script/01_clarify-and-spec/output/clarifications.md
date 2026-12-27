# Clarifications - Feature 3.3: One-Click Windows Launcher Script

All recommendations were accepted by the user (`accept all`).

1. **Windows one-click entry point (`start-whisper.bat` + `launcher.py`)**
   - **Decision:** Create a double-clickable `start-whisper.bat` at the project root that activates `.venv` and invokes `src/whisper_app/launcher.py` (forwarding any extra CLI arguments to `ptt.py`).
2. **Server readiness polling & timeout**
   - **Decision:** Poll `http://{host}:{port}/` every `0.25s` up to `30s` after spawning `whisper-server.exe` (bound strictly to `server_host:server_port` from `config.json` with `--suppress-nst` and `--vad -vm models\ggml-silero-v5.1.2.bin` when present), aborting immediately if the server process exits early.
3. **If `whisper-server` is already running**
   - **Decision:** Check if `http://{host}:{port}/` is already responding before spawning; if so, reuse the existing server (with a clear log notice) and do not terminate it on exit. Only terminate `whisper-server.exe` on exit when the launcher itself started it.
4. **`whisper-server` log output**
   - **Decision:** Redirect spawned `whisper-server.exe` stdout/stderr to gitignored `logs/whisper-server.log` so the launcher terminal stays focused on `[PTT]` / `[Output]` logs, and automatically print the log tail if `whisper-server.exe` exits early or fails readiness polling.
5. **Clean shutdown on `Ctrl+C`**
   - **Decision:** On `Ctrl+C` (or when `ptt.py` exits), stop `ptt.py` cleanly, terminate the spawned `whisper-server.exe`, wait up to `5s`, and force-kill only if it hangs — leaving zero orphan processes.
