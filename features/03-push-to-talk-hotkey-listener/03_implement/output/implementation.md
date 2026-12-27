# Implementation Summary — Feature 1.3: Push-to-Talk Hotkey Listener

## Files Created / Modified
- `src/whisper_app/ptt.py` — `PushToTalkListener` implementing Hold Right Ctrl (`ctrl_r`) 1.5s to start recording into RAM via `AudioRecorder`, hands-free continuation on release, and tap Right Ctrl to stop + log WAV buffer size; includes strict OS key-repeat spam guard (`_key_is_down` + `_timer_token`), lazy `pynput` loading, graceful `stop()`/`close()`, and standalone CLI (`--hold-seconds`, `--device`, clean `Ctrl+C` exit).
- `src/whisper_app/__init__.py` — Exported `DEFAULT_HOLD_TO_START_SECONDS`, `DEFAULT_HOTKEY_NAME`, and `PushToTalkListener`.
- `tests/test_ptt.py` — 9 headless `pytest` unit tests using `FakeKeyboardListener`, `FakeTimer`, and `FakeRecorder` covering AC-1 through AC-6.

## Dependencies Added
None (reuses `pynput` already installed in `.venv`).

## How to Run Locally
Start the standalone Right Ctrl listener (no admin privileges required):
```powershell
.\.venv\Scripts\python.exe .\src\whisper_app\ptt.py
```
Optional custom hold duration:
```powershell
.\.venv\Scripts\python.exe .\src\whisper_app\ptt.py --hold-seconds 1.5
```
Automated test suite:
```powershell
.\.venv\Scripts\python.exe -m pytest -v
```
