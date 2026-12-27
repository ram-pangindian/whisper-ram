# Engineering Standards

Stable implementation and quality rules applied to every feature in Whisper.

## Environment & Packaging
- Use the project virtual environment (`.venv`) for running code and tests (`.\.venv\Scripts\python.exe` on Windows).
- Pin or list runtime dependencies cleanly in `requirements.txt` and test/dev dependencies in `requirements-dev.txt` (or `pyproject.toml`).

## Headless Background Utility Constraints
- **No admin rights required:** Hotkey hooks, tray icon, clipboard access, and file writes must work as a normal desktop user.
- **Graceful shutdown:** Exiting via system tray menu or signal must cleanly stop audio streams, release hotkey listeners, and exit without orphan threads.
- **Non-blocking UI/tray:** Recording and HTTP transcription calls must not freeze the tray icon or hotkey listener.
- **Clear failure handling:** If `whisper-server` at `http://127.0.0.1:8765` is unreachable, or the microphone is unavailable, fail safely without crashing the background daemon and surface a clear status/log.
- **Plain-text configuration:** Keep user-editable config (`glossary.txt`, paths, hotkey settings) in simple plain-text files.

## Automated Testing
- Framework: `pytest` (run from `.venv`).
- Hardware and external boundaries (`sounddevice`, `pynput`, `pystray`, `pyperclip`, `requests` to `whisper-server`) must be mockable/injectable so the automated test suite runs headlessly and deterministically without a live mic, GUI session, or running `whisper-server`.
- Every feature must add or update automated tests covering its acceptance criteria and key failure modes.

## Definition of Done (DoD)
A feature is only `done` when all three shippable artifacts exist:
1. Automated test suite passes (`04_verify/output/check.md` first line is `pass`).
2. `CHANGELOG.md` is updated with user-facing release notes for the feature.
3. Feature retrospective is written in `05_release-and-retro/output/retro.md`.
