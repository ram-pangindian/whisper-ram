# Retrospective — Feature 1.5: Dual Output (Clipboard & Daily Markdown Notes)

## 1. What went well
- The `on_transcript` hook designed in Feature 1.4 let `output.py` plug straight into `ptt.py` with zero changes to the hotkey state machine or HTTP client.
- Catching the existing `tests/test_ptt_transcription.py` CLI test during `02_design` prevented `pytest` from ever touching the host Windows clipboard or workspace `notes/` folder.
- All 59 headless tests pass in `0.54s`.

## 2. What caused friction or rework
- None — all stages completed cleanly on the first pass.

## 3. Concrete adjustment for the next feature
- Keep the same lazy-import + injectable-boundary pattern when adding `pystray` / `Pillow` (system tray icon) and `glossary.txt` prompt injection in upcoming features.
