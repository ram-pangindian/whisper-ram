pass

Command: `.\.venv\Scripts\python.exe -m pytest -v`
Result: 104 passed in 2.73s (7 new tests in `tests/test_launcher.py`, 97 existing tests).

Acceptance criteria verified:
- `start-whisper.bat` exists at project root, verifies `.venv\Scripts\python.exe`, activates `.venv`, runs `src\whisper_app\launcher.py`, and forwards `%*`.
- `build_server_command()` binds strictly to `server_host:server_port` with `--suppress-nst` and appends `--vad -vm` when `models\ggml-silero-v5.1.2.bin` exists.
- `wait_for_server_ready()` polls until HTTP ready, aborts immediately on early server exit, and times out cleanly.
- `launch()` reuses an already-running server without spawning or later killing it, redirects spawned server logs to gitignored `logs/whisper-server.log`, forwards extra CLI args to `ptt.main()`, and guarantees clean termination (with force-kill fallback) on `Ctrl+C` or exit.
- `.gitignore` excludes `logs/`.
