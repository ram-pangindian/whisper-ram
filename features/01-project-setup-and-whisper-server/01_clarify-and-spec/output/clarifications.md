# Clarifications — Feature 1.1: Project Setup & Local whisper-server Verification

## Q1. Local server port (`8765` vs `8080`)
- **Question:** The request specifies `127.0.0.1:8765`, while `_shared/tech-stack.md` and `_shared/engineering-standards.md` currently reference `127.0.0.1:8080`. Should we standardize on `8765`?
- **Recommendation:** Standardize on `127.0.0.1:8765` for Feature 1.1 and update `_shared/tech-stack.md` and `_shared/engineering-standards.md` to `8765`.
- **Decision:** Accepted recommendation (`127.0.0.1:8765` across Feature 1.1 and `_shared/` docs).

## Q2. Project folder layout & binary/model location
- **Question:** Where should the Python package, setup docs, `whisper-server.exe`, and `ggml-small.en-q5_1.bin` live?
- **Recommendation:** Use `src/whisper_app/` for Python source, `tests/` for `pytest`, `scripts/` for CLI helpers, `docs/whisper-server-setup.md` for the setup guide, and gitignored local folders `bin/whisper/` (for `whisper-server.exe`) and `models/` (for `ggml-small.en-q5_1.bin`).
- **Decision:** Accepted recommendation.

## Q3. Dependency files (`requirements.txt` vs `requirements-dev.txt`)
- **Question:** Should `requirements.txt` hold the 5 requested packages and `requirements-dev.txt` hold `pytest`, deferring `pystray`/`Pillow` until the tray feature?
- **Recommendation:** Put `sounddevice`, `numpy`, `pynput`, `requests`, and `pyperclip` in `requirements.txt`; put `pytest` in `requirements-dev.txt`; defer `pystray` and `Pillow`.
- **Decision:** Accepted recommendation.

## Q4. Windows `whisper-server` acquisition & whether implementation downloads it
- **Question:** Should the guide target Windows PowerShell with official prebuilt `whisper.cpp` CPU release binaries + Hugging Face model download, without auto-downloading the ~190 MB model during implementation/tests?
- **Recommendation:** Target Windows PowerShell with prebuilt CPU binaries (mentioning CUDA/GPU as an optional note) and document copy-pasteable commands in `docs/whisper-server-setup.md` without auto-downloading the model/binary during automated implementation or tests.
- **Decision:** Accepted recommendation.

## Q5. Sample clip & verification test
- **Question:** How should the quick `curl`/Python transcription test handle the sample audio clip?
- **Recommendation:** Include both a `curl.exe` one-liner in `docs/whisper-server-setup.md` and a Python verification script (`scripts/test_transcribe.py` backed by a testable module in `src/whisper_app/`) that sends a 16 kHz mono WAV file (user-supplied or generated sample) to `http://127.0.0.1:8765/inference`, prints the parsed transcript, and handles connection errors cleanly—with mocked `pytest` tests in `tests/`.
- **Decision:** Accepted recommendation.
