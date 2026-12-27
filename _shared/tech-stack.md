# Tech Stack

Authoritative technology stack for Whisper (offline headless background desktop speech-to-text utility).

| Layer | Technology | Role |
|---|---|---|
| Speech Engine | C++ (`whisper.cpp` / `whisper-server`) | Runs the offline speech-to-text model locally |
| Speech Model | GGML (`ggml-small.en-q5_1.bin`) | Quantized (~190 MB) offline Whisper model |
| Wrapper Runtime | Python 3.10+ (inside `.venv`) | Runs the lightweight push-to-talk background utility |
| Global Hotkey | `pynput` | Detects key press/release without admin rights |
| Mic Capture | `sounddevice` + `numpy` + `wave` | Records 16 kHz mono audio straight into RAM (`io.BytesIO`) |
| Local API Call | `requests` | Sends audio buffer to `http://127.0.0.1:8765` |
| Output | `pyperclip` + built-in `pathlib` | Copies transcript to clipboard and appends to daily `.md` note |
| Visual Mic Indicator | `pystray` + `Pillow` | Shows a tiny red/green icon in the system tray while recording/idle |
| Config & Storage | Plain text (`.txt` / `.md`) | `glossary.txt` for tech terms; daily Markdown notes |

## Environment Rules

- **Virtual environment required:** All Python packages (`pynput`, `sounddevice`, `numpy`, `requests`, `pyperclip`, `pystray`, `Pillow`, plus `pytest` for dev/tests) MUST stay isolated inside `.venv` in the project root. Never install into system Python.
- **Offline & local-only:** Audio never leaves the machine; inference calls target `http://127.0.0.1:8765` only.
- **RAM-first capture:** Record audio directly into an in-memory `BytesIO` WAV buffer (16 kHz) rather than writing temporary audio files to disk.
