# Retrospective - Feature 2.2: Silence & Accidental-Tap Guards

## 1. What went well
- Inspecting the installed `bin\whisper\Release\whisper-server.exe --help` during `01_clarify-and-spec` caught that this `whisper.cpp` build requires `-vm <vad-model-path>` alongside `--vad` (and also exposes `--suppress-nst`), preventing a broken launch command.
- Checking existing tests before `02_design` caught that 6 earlier unit tests passed all-zero PCM buffers into `create_transcription_handler()`, letting us update those fixtures cleanly in one pass so all 84 tests passed on the first run.

## 2. What caused friction or rework
- None in implementation or verification. Clarifying how the requested 0.4s guard interacted with the user's earlier 1.5s hold-to-start decision took one extra Q&A turn, which was well worth it to avoid regressing their preferred UX.

## 3. Concrete adjustment for the next feature
- Continue checking live CLI flags (`--help`) of external binaries (`whisper-server.exe`) before writing setup docs or launcher scripts.
