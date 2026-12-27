# Design — Feature 1.1: Project Setup & Local whisper-server Verification

## 1. Files to Create or Modify

| Path | Action | Purpose |
|---|---|---|
| `.gitignore` | Create | Exclude `.venv/`, `bin/whisper/`, `models/`, `__pycache__/`, `.pytest_cache/`, `*.pyc`, and build artifacts |
| `requirements.txt` | Create | Runtime dependencies: `sounddevice`, `numpy`, `pynput`, `requests`, `pyperclip` |
| `requirements-dev.txt` | Create | Test/dev dependencies: `-r requirements.txt` and `pytest` |
| `pyproject.toml` | Create | Minimal `[tool.pytest.ini_options]` setting `pythonpath = ["src"]` and `testpaths = ["tests"]` |
| `src/whisper_app/__init__.py` | Create | Package exports for the transcription client |
| `src/whisper_app/client.py` | Create | Loopback-guarded `whisper-server` HTTP client and in-memory 16 kHz mono WAV helpers |
| `scripts/test_transcribe.py` | Create | CLI verification script to test `http://127.0.0.1:8765/inference` with a sample or user `.wav` |
| `docs/whisper-server-setup.md` | Create | Step-by-step Windows PowerShell commands to download, run (`127.0.0.1:8765`), and test `whisper-server` |
| `_shared/tech-stack.md` | Modify | Update local server URL from `127.0.0.1:8080` to `127.0.0.1:8765` |
| `_shared/engineering-standards.md` | Modify | Update local server URL from `127.0.0.1:8080` to `127.0.0.1:8765` |
| `tests/test_project_setup.py` | Create | Automated checks for layout, `.gitignore`, `requirements*.txt`, docs, and `_shared/` port alignment |
| `tests/test_transcribe_client.py` | Create | Automated headless unit tests for `whisper_app.client` and `scripts/test_transcribe.py` (with `requests` mocked) |

> **Environment setup during `03_implement`:** Create `.venv` at the workspace root using `py -m venv .venv` and install `requirements-dev.txt` into `.venv` exclusively (`.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt`).

---

## 2. Module Interfaces & Data Flow

### `src/whisper_app/client.py`

```python
DEFAULT_SERVER_URL = "http://127.0.0.1:8765/inference"
SAMPLE_RATE_HZ = 16000
LOOPBACK_HOSTS = frozenset({"127.0.0.1", "localhost", "::1"})

class TranscriptionError(Exception):
    """Raised when local whisper-server transcription fails or configuration is invalid."""

def validate_loopback_url(url: str) -> str: ...
def generate_sample_wav_bytes(duration_seconds: float = 0.5, sample_rate: int = SAMPLE_RATE_HZ) -> io.BytesIO: ...
def load_wav_bytes(wav_path: Path | str) -> io.BytesIO: ...
def transcribe_wav_bytes(
    wav_buffer: io.BytesIO | bytes,
    *,
    server_url: str = DEFAULT_SERVER_URL,
    timeout: float = 30.0,
    response_format: str = "json",
    http_post: Callable[..., requests.Response] | None = None,
) -> str: ...
def transcribe_wav_file(
    wav_path: Path | str,
    *,
    server_url: str = DEFAULT_SERVER_URL,
    timeout: float = 30.0,
    response_format: str = "json",
    http_post: Callable[..., requests.Response] | None = None,
) -> str: ...
```

**Data flow:**
1. Caller supplies either a `.wav` file path (`load_wav_bytes`) or generates an in-memory 16 kHz mono 16-bit PCM WAV buffer (`generate_sample_wav_bytes` using `numpy` + stdlib `wave`, rewound to byte `0`).
2. `transcribe_wav_bytes` validates `server_url` via `validate_loopback_url` (must be `http` or `https` and host in `LOOPBACK_HOSTS`).
3. Sends a multipart `POST` to `server_url`:
   - `files={"file": ("audio.wav", raw_bytes, "audio/wav")}`
   - `data={"response_format": response_format}`
   - `timeout=timeout`
   - Uses injectable `http_post` (defaults to `requests.post`) so tests mock the HTTP boundary cleanly without monkeypatching internals.
4. Validates HTTP 200 status and JSON body containing a string `"text"` field, returning `payload["text"].strip()`.

### `scripts/test_transcribe.py`
- Exposes `main(argv: list[str] | None = None, *, http_post: Callable | None = None) -> int`.
- CLI flags:
  - `--wav <path>`: optional path to a `.wav` file. If omitted, uses `generate_sample_wav_bytes()` in memory (RAM-first, no temp file written).
  - `--url <url>`: inference endpoint (default `http://127.0.0.1:8765/inference`).
  - `--timeout <seconds>`: request timeout in seconds (default `30.0`).
- Prints `Transcript: <text>` (or `Transcript: <empty>` if blank) to `stdout` and returns `0`.
- On `TranscriptionError`, prints an actionable error message to `stderr` pointing to `docs/whisper-server-setup.md` and returns `1`.

### Threading & Lifecycle
- Feature 1.1 is purely synchronous/CLI (no background daemon, hotkey listener, or tray icon yet).
- `transcribe_wav_bytes` is stateless and thread-safe so future push-to-talk worker threads can call it directly without blocking the tray/hotkey loop.

---

## 3. Error Handling & Edge Cases

| Case | Behavior |
|---|---|
| Non-loopback URL (e.g., `http://192.168.1.10:8765/inference`, `http://0.0.0.0:8765/inference`, missing scheme) | `validate_loopback_url` raises `TranscriptionError` before any network call is attempted |
| Empty `wav_buffer` or missing/unreadable `.wav` file | Raises `TranscriptionError` with clear file/input message |
| `duration_seconds <= 0` or `sample_rate <= 0` in `generate_sample_wav_bytes` | Raises `ValueError` |
| `whisper-server` not running (`requests.ConnectionError`) | Raises `TranscriptionError` indicating `whisper-server` is unreachable at `server_url` |
| Request exceeds timeout (`requests.Timeout`) | Raises `TranscriptionError` with timeout details |
| Non-200 HTTP response (e.g., 400, 500) | Raises `TranscriptionError` including HTTP status code and response excerpt |
| Malformed JSON or missing `"text"` field | Raises `TranscriptionError` describing invalid server response |
| Silent sample clip returns `{"text": ""}` | Treated as a valid response; client returns `""` and CLI prints `Transcript: <empty>` with exit code `0` |

---

## 4. `docs/whisper-server-setup.md` Outline
1. Prerequisites (Windows 10/11 PowerShell, no admin rights required).
2. Download & extract prebuilt Windows `whisper.cpp` CPU binaries (`whisper-server.exe`) into `bin\whisper\` (plus optional note for NVIDIA CUDA release).
3. Download `ggml-small.en-q5_1.bin` (~190 MB) from Hugging Face (`ggerganov/whisper.cpp`) into `models\ggml-small.en-q5_1.bin`.
4. Start `whisper-server.exe` bound strictly to loopback:
   ```powershell
   .\bin\whisper\whisper-server.exe -m .\models\ggml-small.en-q5_1.bin --host 127.0.0.1 --port 8765
   ```
5. Quick verification:
   - `curl.exe` one-liner against `http://127.0.0.1:8765/inference`
   - Python CLI check: `.\.venv\Scripts\python.exe .\scripts\test_transcribe.py` and `.\.venv\Scripts\python.exe .\scripts\test_transcribe.py --wav path\to\clip.wav`

---

## 5. Automated Test Plan (`pytest` in `.venv`)

All tests run headlessly via `.\.venv\Scripts\python.exe -m pytest -v` with zero live network calls, mic access, or `whisper-server` process required.

### `tests/test_project_setup.py` (covers AC-1, AC-2, AC-3, AC-5)
- `test_project_directories_and_gitignore`: verifies `src/whisper_app`, `tests`, `scripts`, `docs`, and `.gitignore` entries (`.venv/`, `bin/whisper/`, `models/`).
- `test_requirements_files_list_expected_packages`: verifies `requirements.txt` contains `sounddevice`, `numpy`, `pynput`, `requests`, `pyperclip`, and `requirements-dev.txt` contains `pytest`.
- `test_runtime_dependencies_importable_in_venv`: imports `sounddevice`, `numpy`, `pynput`, `requests`, `pyperclip` in `.venv`.
- `test_setup_guide_documents_strict_loopback_and_commands`: verifies `docs/whisper-server-setup.md` references `ggml-small.en-q5_1.bin`, `--host 127.0.0.1`, `--port 8765`, `curl.exe`, and `scripts/test_transcribe.py`.
- `test_shared_docs_aligned_to_port_8765`: verifies `_shared/tech-stack.md` and `_shared/engineering-standards.md` reference `127.0.0.1:8765` and no stale `127.0.0.1:8080`.

### `tests/test_transcribe_client.py` (covers AC-4, AC-5, AC-6)
- `test_generate_sample_wav_bytes_produces_valid_16khz_mono_pcm`: parses returned `io.BytesIO` with stdlib `wave` and asserts 1 channel, 16-bit width, 16000 Hz frame rate, and expected frame count.
- `test_validate_loopback_url_accepts_loopback_and_rejects_external`: checks `127.0.0.1`, `localhost`, `::1` pass; `0.0.0.0`, `192.168.1.5`, `example.com`, and invalid schemes raise `TranscriptionError`.
- `test_transcribe_wav_bytes_success`: mocks `http_post` returning HTTP 200 `{"text": " hello world \n"}`, verifies multipart payload and returns `"hello world"`.
- `test_transcribe_wav_bytes_connection_error`: mocks `http_post` raising `requests.ConnectionError`, asserts `TranscriptionError`.
- `test_transcribe_wav_bytes_timeout`: mocks `http_post` raising `requests.Timeout`, asserts `TranscriptionError`.
- `test_transcribe_wav_bytes_http_error`: mocks HTTP 500 response, asserts `TranscriptionError`.
- `test_transcribe_wav_bytes_malformed_json_and_missing_text`: mocks bad JSON and `{}` JSON, asserts `TranscriptionError`.
- `test_transcribe_wav_file_missing_file_raises`: passes non-existent path, asserts `TranscriptionError`.
- `test_cli_main_default_sample_success`: runs `scripts.test_transcribe.main([], http_post=...)`, asserts exit code `0` and transcript on `stdout`.
- `test_cli_main_with_wav_file_and_error_exit_code`: tests `--wav` with a `tmp_path` WAV file (exit `0`) and unreachable server error (exit `1`, message on `stderr`).
