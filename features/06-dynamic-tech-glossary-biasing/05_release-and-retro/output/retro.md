# Retrospective - Feature 2.1: Dynamic Tech Glossary Biasing

## 1. What went well
- Keeping glossary parsing and loading in a dedicated, stateless `src/whisper_app/glossary.py` module made hot-reloading trivial (no cache invalidation or file-watcher threads) and kept `client.py` and `ptt.py` cleanly decoupled.
- Backward-compatible defaults (`prompt: str | None = None` in `client.py`, silent fallback when missing/empty) meant all 59 existing tests passed alongside the 10 new tests on the first run (`69 passed`).

## 2. What caused friction or rework
- None in code or tests. The only workspace-level friction remains Windows sandbox write restrictions on `features/_index.md` and `.pytest_cache` on the Desktop path, requiring `BypassSandbox: true` for `index.py` and `pytest`.

## 3. Concrete adjustment for the next feature
- When adding the upcoming system tray feature (`pystray` + `Pillow`), follow the same lazy-import + injectable-factory pattern established in `audio.py`, `ptt.py`, and `output.py`, and consider adding an "Open glossary.txt" or "Open today's notes" quick action in the tray menu if desired.
