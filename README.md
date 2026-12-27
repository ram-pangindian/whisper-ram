# Whisper

An offline, headless, push-to-talk speech-to-text utility for Windows powered by [`whisper.cpp`](https://github.com/ggml-org/whisper.cpp) (`whisper-server`) and Python.

Audio is captured straight into RAM (`io.BytesIO`), transcribed locally on `127.0.0.1:8765`, copied immediately to your clipboard, and appended as timestamped bullets to a daily Markdown file — with zero cloud calls, zero temporary audio files on disk, and no admin privileges required.

---

## Features

- **100% Offline & Loopback-Only:** Strictly binds and posts to `127.0.0.1:8765` (non-loopback hosts are rejected).
- **RAM-Only Microphone Capture:** Records 16 kHz mono 16-bit PCM directly into an in-memory WAV buffer (`src/whisper_app/audio.py`).
- **Ergonomic Push-to-Talk:** Hold **Right Ctrl** for **1.5s** to start recording (accidental taps cancel cleanly), release to speak hands-free, and tap **Right Ctrl** again to stop (`src/whisper_app/ptt.py`).
- **Dual Output:** Copies every non-empty transcript to the system clipboard and appends `- [HH:MM] <text>` to `notes/notes_YYYY-MM-DD.md` (`src/whisper_app/output.py`).
- **Dynamic Tech Glossary:** Reads `glossary.txt` fresh on every transcription request (no restart needed) and sends it in the `prompt` field to bias technical acronyms and domain jargon (`src/whisper_app/glossary.py`).
- **Silence & Hallucination Guards:** Supports Silero VAD (`--vad`) + `--suppress-nst` on `whisper-server`, discards digitally silent/muted audio before posting, and filters out empty/non-speech markers (`[BLANK_AUDIO]`, `(silence)`, etc.).
- **Headless Audio Feedback Cues:** Subtle, click-free sine-wave cues synthesized in RAM for recording started, transcript delivered, and errors (`src/whisper_app/feedback.py`).
- **External Configuration:** All runtime settings live in `config.json` with safe per-field fallbacks (`src/whisper_app/config.py`).
- **One-Click Windows Launcher:** `start-whisper.bat` starts `whisper-server`, polls until ready, runs `ptt.py` in `.venv`, and cleanly stops both processes on `Ctrl+C` (`src/whisper_app/launcher.py`).

---

## Prerequisites

- **OS:** Windows 10 / 11 (no administrator privileges required)
- **Python:** Python 3.10+ (`py` launcher available in PowerShell/CMD)

---

## First-Time Setup

Run all commands below from the project root in **Windows PowerShell**.

### 1. Create the virtual environment and install dependencies

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
```

*(Use `requirements.txt` if you only want runtime dependencies without `pytest`.)*

### 2. Download `whisper-server.exe`, speech model, and Silero VAD model

Binaries and models stay inside gitignored `bin\whisper\` and `models\` folders:

```powershell
New-Item -ItemType Directory -Force -Path "bin\whisper", "models" | Out-Null

# Download prebuilt Windows x64 whisper.cpp binaries
$releases = Invoke-RestMethod -Uri "https://api.github.com/repos/ggml-org/whisper.cpp/releases?per_page=10"
$asset = $releases.assets | Where-Object { $_.name -eq "whisper-bin-x64.zip" } | Select-Object -First 1
Invoke-WebRequest -Uri $asset.browser_download_url -OutFile "bin\whisper\whisper-bin-x64.zip"
Expand-Archive -Path "bin\whisper\whisper-bin-x64.zip" -DestinationPath "bin\whisper" -Force
Remove-Item "bin\whisper\whisper-bin-x64.zip"

# Download quantized English speech model (~190 MB)
Invoke-WebRequest `
  -Uri "https://huggingface.co/ggerganov/whisper.cpp/resolve/main/ggml-small.en-q5_1.bin" `
  -OutFile "models\ggml-small.en-q5_1.bin"

# Download Silero VAD model (~885 KB) to prevent silence hallucinations
Invoke-WebRequest `
  -Uri "https://huggingface.co/ggml-org/whisper-vad/resolve/main/ggml-silero-v5.1.2.bin" `
  -OutFile "models\ggml-silero-v5.1.2.bin"
```

See [docs/whisper-server-setup.md](docs/whisper-server-setup.md) for full details and optional CUDA notes.

---

## Quick Start (One-Click Launcher)

Double-click **`start-whisper.bat`** in Windows Explorer, or run it from PowerShell/CMD:

```powershell
.\start-whisper.bat
```

You can also forward any `ptt.py` CLI flags directly through the launcher:

```powershell
.\start-whisper.bat --no-sound
.\start-whisper.bat --hotkey alt_r --hold-seconds 1.0
```

### How to dictate
1. **Hold Right Ctrl for 1.5 seconds** until you hear the short start ping (`[PTT] Recording started...`).
2. **Release Right Ctrl** and speak hands-free.
3. **Tap Right Ctrl** once to stop recording.
4. When you hear the two-note ascending chime, your transcript is already in your **clipboard** (`Ctrl+V` anywhere) and appended to **`notes/notes_YYYY-MM-DD.md`**.
5. Press **`Ctrl+C`** in the terminal to cleanly shut down both `ptt.py` and the launcher-managed `whisper-server.exe`.

---

## Running Components & Diagnostics Individually

### Start `whisper-server` standalone
```powershell
.\scripts\start_whisper_server.ps1
```

Or launch `whisper-server.exe` manually:
```powershell
.\bin\whisper\Release\whisper-server.exe `
  -m .\models\ggml-small.en-q5_1.bin `
  --host 127.0.0.1 `
  --port 8765 `
  --vad `
  -vm .\models\ggml-silero-v5.1.2.bin `
  --suppress-nst
```

### Run the push-to-talk listener standalone
```powershell
.\.venv\Scripts\python.exe .\src\whisper_app\ptt.py
```

Common CLI flags (override `config.json` for a single session):

| Flag | Description |
|---|---|
| `--config <path>` | Load an alternate JSON config file (default: `config.json`) |
| `--hotkey <name>` | Override push-to-talk key name (default: `ctrl_r`) |
| `--hold-seconds <float>` | Override hold-to-start duration in seconds (default: `1.5`) |
| `--device <id\|name>` | Override microphone input device index or name |
| `--url <url>` | Override local loopback `whisper-server` URL |
| `--timeout <float>` | Override HTTP transcription timeout in seconds (default: `30.0`) |
| `--notes-dir <dir>` | Override daily Markdown notes directory (default: `notes`) |
| `--no-clipboard` | Disable copying transcripts to clipboard |
| `--no-notes` | Disable appending transcripts to daily Markdown notes |
| `--glossary <path>` | Override glossary file path (default: `glossary.txt`) |
| `--no-glossary` | Disable glossary prompt biasing |
| `--no-sound` | Mute headless audio feedback cues |
| `--no-transcribe` | Mic-only test mode (logs start/stop/buffer size without HTTP calls) |

### Verification & preview utilities

```powershell
# Verify whisper-server responds on 127.0.0.1:8765 (in-memory sample WAV)
.\.venv\Scripts\python.exe .\scripts\test_transcribe.py

# Verify transcription with your own WAV clip
.\.venv\Scripts\python.exe .\scripts\test_transcribe.py --wav path\to\sample.wav

# Test 3-second in-memory microphone capture (optionally transcribe it)
.\.venv\Scripts\python.exe .\src\whisper_app\audio.py
.\.venv\Scripts\python.exe .\src\whisper_app\audio.py --seconds 3 --transcribe

# Audition all three audio feedback cues (start, success, error)
.\.venv\Scripts\python.exe .\src\whisper_app\feedback.py
.\.venv\Scripts\python.exe .\src\whisper_app\feedback.py --cue start --volume 0.4

# Print resolved effective configuration (config.json + safe defaults)
.\.venv\Scripts\python.exe .\src\whisper_app\config.py
```

---

## Configuration

### `config.json`
Edit [config.json](config.json) at the project root to customize defaults without modifying code. Precedence is **CLI flags > `config.json` > built-in defaults**. Missing or invalid fields log a warning and fall back safely to their defaults.

| Key | Default | Notes |
|---|---|---|
| `hotkey` | `"ctrl_r"` | `pynput` key name (e.g., `"ctrl_r"`, `"alt_r"`, `"f9"`) |
| `mic_device` | `null` | System default mic (`null`), device index (`int`), or device name (`str`) |
| `notes_dir` | `"notes"` | Directory for daily `notes_YYYY-MM-DD.md` files (gitignored) |
| `server_host` | `"127.0.0.1"` | Strictly loopback (`"127.0.0.1"`, `"localhost"`, or `"::1"`) |
| `server_port` | `8765` | Local `whisper-server` port (`1`–`65535`) |
| `hold_to_start_seconds` | `1.5` | Seconds to hold hotkey before recording starts (`>= 0`) |
| `glossary_path` | `"glossary.txt"` | Path to plain-text glossary, or `null` to disable |
| `request_timeout_seconds` | `30.0` | HTTP request timeout in seconds (`> 0`) |
| `sound_enabled` | `true` | Enable/disable headless audio feedback cues |
| `sound_volume` | `0.3` | Cue playback volume (`0.0`–`1.0`) |

### `glossary.txt`
Edit [glossary.txt](glossary.txt) anytime — changes take effect on the **next transcription without restarting**.
- Lines starting with `#` and blank lines are ignored.
- Keep the parsed glossary **under 150 words** so `whisper.cpp` does not truncate the prompt (a non-blocking warning is logged if exceeded).

---

## Project Structure

```text
Whisper/
├── start-whisper.bat              # One-click Windows launcher
├── config.json                    # User-editable runtime settings
├── glossary.txt                   # Hot-reloaded tech jargon/acronym prompt list
├── requirements.txt               # Runtime Python dependencies
├── requirements-dev.txt           # Runtime + pytest dependencies
├── pyproject.toml                 # pytest configuration
├── CHANGELOG.md                   # Release notes
├── docs/
│   └── whisper-server-setup.md    # Detailed whisper-server setup guide
├── scripts/
│   ├── start_whisper_server.ps1   # Standalone whisper-server PowerShell launcher
│   └── test_transcribe.py         # Quick CLI transcription check
├── src/whisper_app/
│   ├── audio.py                   # RAM-only 16 kHz mono PCM WAV recorder & silence check
│   ├── client.py                  # Loopback-guarded HTTP client for /inference
│   ├── config.py                  # config.json loader with per-field validation
│   ├── feedback.py                # RAM-synthesized headless audio feedback cues
│   ├── glossary.py                # Fresh-per-request glossary.txt parser/loader
│   ├── launcher.py                # Process orchestrator for whisper-server + ptt.py
│   ├── output.py                  # Clipboard (pyperclip) + daily Markdown note writer
│   └── ptt.py                     # Global push-to-talk listener & transcription pipeline
└── tests/                         # Headless pytest suite (104 tests)
```

---

## Testing & Workspace Maintenance

Run the full automated headless test suite inside `.venv`:

```powershell
.\.venv\Scripts\python.exe -m pytest -v
```

Check workspace documentation links and rebuild the feature index:

```powershell
py -I _tools/links.py
py -I _tools/index.py features
```

See [CHANGELOG.md](CHANGELOG.md) for the full feature release history.
