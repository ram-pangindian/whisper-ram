# Local `whisper-server` Setup Guide (Windows)

Step-by-step PowerShell commands to download `whisper-server.exe` (`whisper.cpp`) and the quantized `ggml-small.en-q5_1.bin` model (~190 MB), run the server bound **strictly to `127.0.0.1:8765`**, and confirm transcription works.

> **No admin rights required.** All binaries and models stay inside gitignored local folders (`bin\whisper\` and `models\`) in the project root.

---

## 1. Create local folders

Run from the workspace root in Windows PowerShell:

```powershell
New-Item -ItemType Directory -Force -Path "bin\whisper", "models" | Out-Null
```

---

## 2. Download `whisper-server.exe` (Windows prebuilt release)

Download and extract the latest official Windows x64 CPU release of `whisper.cpp` (no C++ compiler required):

```powershell
$releases = Invoke-RestMethod -Uri "https://api.github.com/repos/ggml-org/whisper.cpp/releases?per_page=10"
$asset = $releases.assets | Where-Object { $_.name -eq "whisper-bin-x64.zip" } | Select-Object -First 1
Invoke-WebRequest -Uri $asset.browser_download_url -OutFile "bin\whisper\whisper-bin-x64.zip"
Expand-Archive -Path "bin\whisper\whisper-bin-x64.zip" -DestinationPath "bin\whisper" -Force
Remove-Item "bin\whisper\whisper-bin-x64.zip"
```

> **Optional (NVIDIA GPU / CUDA):** If you have a CUDA-capable GPU, pick the matching `whisper-cublas-*-bin-x64.zip` asset from the [whisper.cpp releases page](https://github.com/ggml-org/whisper.cpp/releases/latest) instead of `whisper-bin-x64.zip`.

Verify `whisper-server.exe` is present (depending on the archive layout, it will be in `bin\whisper\whisper-server.exe` or `bin\whisper\Release\whisper-server.exe`):

```powershell
Get-ChildItem -Path "bin\whisper" -Recurse -Filter "whisper-server.exe" | Select-Object -ExpandProperty FullName
```

---

## 3. Download the `ggml-small.en-q5_1.bin` model (~190 MB) & Silero VAD model (~885 KB)

```powershell
Invoke-WebRequest `
  -Uri "https://huggingface.co/ggerganov/whisper.cpp/resolve/main/ggml-small.en-q5_1.bin" `
  -OutFile "models\ggml-small.en-q5_1.bin"

Invoke-WebRequest `
  -Uri "https://huggingface.co/ggml-org/whisper-vad/resolve/main/ggml-silero-v5.1.2.bin" `
  -OutFile "models\ggml-silero-v5.1.2.bin"
```

---

## 4. Run `whisper-server` bound strictly to `127.0.0.1:8765` with VAD

Always pass `--host 127.0.0.1 --port 8765` so the server listens **only** on loopback (never `0.0.0.0`), and enable `--vad` + `--suppress-nst` to prevent silence hallucinations:

```powershell
.\bin\whisper\Release\whisper-server.exe `
  -m .\models\ggml-small.en-q5_1.bin `
  --host 127.0.0.1 `
  --port 8765 `
  --vad `
  -vm .\models\ggml-silero-v5.1.2.bin `
  --suppress-nst
```

Or use the included PowerShell launcher script (which automatically locates `whisper-server.exe` and enables `--vad` when `models\ggml-silero-v5.1.2.bin` is present):

```powershell
.\scripts\start_whisper_server.ps1
```

*(If `whisper-server.exe` extracted into `bin\whisper\` instead of `bin\whisper\Release\`, adjust the binary path accordingly or use `.\scripts\start_whisper_server.ps1`.)*

Leave this terminal running while testing in a second PowerShell window.

---

## 5. Quick transcription verification

### Option A: `curl.exe` test (with a sample `.wav` clip)

Send any 16 kHz mono WAV clip (for example `sample.wav`) to `http://127.0.0.1:8765/inference`:

```powershell
curl.exe -s http://127.0.0.1:8765/inference `
  -H "Content-Type: multipart/form-data" `
  -F "file=@sample.wav" `
  -F "response_format=json"
```

Expected output: JSON containing `"text"`, e.g. `{"text":" Hello world.\n"}`.

### Option B: Python verification script (using `.venv`)

Test with an in-memory 0.5s sample WAV (no audio file needed — confirms end-to-end connectivity):

```powershell
.\.venv\Scripts\python.exe .\scripts\test_transcribe.py
```

Or test with your own spoken `.wav` clip:

```powershell
.\.venv\Scripts\python.exe .\scripts\test_transcribe.py --wav path\to\sample.wav
```

Expected output: `Transcript: <your spoken text>` (exit code `0`).
