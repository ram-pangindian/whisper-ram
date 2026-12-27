# Retrospective — Feature 1.1: Project Setup & Local whisper-server Verification

## 1. What went well
- The `01_clarify-and-spec` pass caught the port mismatch (`8765` vs `8080` in `_shared/` docs) early before any code or docs were written.
- Designing `transcribe_wav_bytes` with an injectable `http_post` callable and in-memory 16 kHz mono WAV generation (`io.BytesIO`) made the entire 23-test `pytest` suite run offline in 0.72s with zero hardware or server dependencies.
- All 6 acceptance criteria map 1-to-1 to automated checks in `tests/test_project_setup.py` and `tests/test_transcribe_client.py`.

## 2. What caused friction or rework
- Running `pytest` inside the sandbox hung after printing `[100%]` while tearing down `.pytest_cache` (due to restricted write permissions on this Desktop directory). Re-running outside the sandbox completed in 0.72s.
- Initially importing `sounddevice` directly in `test_runtime_dependencies_importable_in_venv` risks initializing PortAudio in headless environments; switching to `importlib.util.find_spec` + `importlib.metadata.version` verifies `.venv` installation cleanly without touching audio DLLs.

## 3. Concrete adjustment for the next feature
- Always set `NotificationTimeoutSeconds: 30` on `pytest` runs so any unexpected teardown hang surfaces immediately rather than waiting silently.
- Continue avoiding direct top-level imports of hardware/OS modules (`sounddevice`, `pynput`, `pystray`) in setup/smoke tests; use `find_spec` or mock/inject boundaries as specified in `_shared/engineering-standards.md`.
