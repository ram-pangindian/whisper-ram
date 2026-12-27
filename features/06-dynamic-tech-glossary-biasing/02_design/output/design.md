# Design - Feature 2.1: Dynamic Tech Glossary Biasing

## 1. Files to Create or Modify

| File | Action | Purpose |
|---|---|---|
| `glossary.txt` | Create | Starter UTF-8 plain-text IT/SWE glossary (~95–110 words, strictly `<150` words) organized with `#` category comments |
| `src/whisper_app/glossary.py` | Create | Stateless glossary parser, word-count checker, and fresh-from-disk loader (`parse_glossary_text`, `count_glossary_words`, `load_glossary_prompt`) |
| `src/whisper_app/client.py` | Modify | Add optional `prompt: str | None = None` kwarg to `transcribe_wav_bytes()` and `transcribe_wav_file()` and include `"prompt"` in POST `data` when non-empty |
| `src/whisper_app/ptt.py` | Modify | Read `glossary.txt` fresh inside `create_transcription_handler()` worker on every request; add `--glossary` and `--no-glossary` CLI flags |
| `src/whisper_app/__init__.py` | Modify | Re-export public glossary constants and helpers |
| `tests/test_glossary.py` | Create | Headless `pytest` suite covering starter `glossary.txt`, parser, word-count warning, error fallbacks, `client.py` `prompt` form field, hot-reload across requests, and `ptt.py` CLI flags |

## 2. Module Interfaces & Data Flow

### `src/whisper_app/glossary.py`
```python
DEFAULT_GLOSSARY_PATH = Path("glossary.txt")
MAX_RECOMMENDED_WORDS = 150

def parse_glossary_text(raw_text: str) -> str: ...
def count_glossary_words(prompt_text: str) -> int: ...
def load_glossary_prompt(
    glossary_path: Path | str | None = DEFAULT_GLOSSARY_PATH,
    *,
    max_words: int = MAX_RECOMMENDED_WORDS,
    log_fn: Callable[[str], None] | None = None,
) -> str | None: ...
```
- **Parsing rules (`parse_glossary_text`):**
  - Split `raw_text` into lines.
  - Strip leading/trailing whitespace; skip blank lines and lines starting with `#`.
  - Collapse internal whitespace (`" ".join(line.split())`) and strip trailing commas (`rstrip(",")`) on each kept line so multi-line lists and comma-separated lines both normalize cleanly without duplicate commas.
  - Join kept lines with `", "`.
- **Fresh load (`load_glossary_prompt`):**
  - Returns `None` immediately when `glossary_path is None` or file does not exist (silent, no warning).
  - Reads UTF-8 text fresh from disk via `Path(glossary_path).read_text(encoding="utf-8")`.
  - Returns `None` when parsed text is empty.
  - If `count_glossary_words(prompt) > max_words` and `log_fn` is provided, logs a non-blocking warning (`[Glossary] Warning: ...`) and still returns `prompt`.

### `src/whisper_app/client.py`
```python
def transcribe_wav_bytes(
    wav_buffer: io.BytesIO | bytes,
    *,
    server_url: str = DEFAULT_SERVER_URL,
    timeout: float = 30.0,
    response_format: str = "json",
    prompt: str | None = None,
    http_post: Callable[..., requests.Response] | None = None,
) -> str: ...
```
- Builds `data = {"response_format": response_format}`.
- If `prompt is not None` and `prompt.strip()`: sets `data["prompt"] = prompt.strip()`.
- Otherwise omits `"prompt"` from `data` (100% backward compatible with existing callers/tests).
- `transcribe_wav_file()` forwards `prompt=prompt` to `transcribe_wav_bytes()`.

### `src/whisper_app/ptt.py`
- `create_transcription_handler(...)` adds `glossary_path: Path | str | None = DEFAULT_GLOSSARY_PATH`.
- **Data flow per recording:**
  1. User taps Right Ctrl to stop recording -> `on_recording_complete(wav_buffer)` spawns `_worker()` on a background daemon thread (never blocking the `pynput` hotkey hook).
  2. Inside `_worker()`, calls `prompt = load_glossary_prompt(glossary_path, log_fn=log_fn)` fresh from disk.
  3. Calls `transcribe_wav_bytes(raw_bytes, server_url=server_url, timeout=timeout, prompt=prompt, http_post=http_post)`.
  4. Cleans transcript and forwards to `on_transcript` (dual clipboard + daily Markdown output).
- **CLI flags (`_build_parser` & `main`):**
  - `--glossary <path>`: overrides `DEFAULT_GLOSSARY_PATH` (`glossary.txt`).
  - `--no-glossary`: passes `glossary_path=None` so no file is read and `"prompt"` is omitted.

## 3. Threading, Error Handling & Edge Cases
- **Non-blocking I/O:** Disk read of `glossary.txt` (<1 KB) happens inside the existing background transcription worker thread, never on the `pynput` callback thread.
- **Hot reload:** No in-memory cache is kept, so saving edits to `glossary.txt` in any editor takes effect immediately on the next transcription request.
- **Missing or empty file:** Silently omits `"prompt"` and transcribes normally.
- **Unreadable / locked / invalid UTF-8 file:** `OSError` and `UnicodeDecodeError` are caught in `load_glossary_prompt()`, logged as a brief warning via `log_fn`, and return `None` so transcription still proceeds.
- **Over 150 words:** Logs a single warning via `log_fn` and still sends the prompt without truncating or failing.
- **Existing tests compatibility:** Existing tests that call `create_transcription_handler()` without specifying `glossary_path` will read `./glossary.txt` if present unless explicitly passed `glossary_path=None`. Let's verify existing `tests/test_ptt_transcription.py` assertions so none assert exact `data == {"response_format": "json"}` without accounting for `glossary.txt`, or update them cleanly if needed.

## 4. Automated Test Plan (`tests/test_glossary.py`)
All tests run headlessly in `.venv` via `pytest` with `tmp_path` and fake `http_post` / `task_runner` (no live `whisper-server`, mic, or OS hooks):
1. **Starter `glossary.txt` validation:** File exists at repo root, parses cleanly to non-empty prompt, word count is strictly `< 150`.
2. **Parser unit tests:** Strips `#` comments, ignores blank lines, collapses extra whitespace, handles trailing commas, returns `""` for comment-only/whitespace-only input.
3. **Fallback & error handling tests:**
   - Missing file -> returns `None`, no warning logged.
   - Empty/comment-only file -> returns `None`, no warning logged.
   - Invalid UTF-8 bytes (`UnicodeDecodeError`) and mocked `OSError` -> logs warning, returns `None`.
4. **Word-count warning test:** Glossary with 151+ words logs a warning and still returns the full parsed prompt.
5. **`client.py` `prompt` form field tests:**
   - Non-empty `prompt` sends `"prompt"` (trimmed) alongside `"response_format"` in `data`.
   - `prompt=None` and `prompt="   "` omit `"prompt"` from `data`.
   - `transcribe_wav_file()` forwards `prompt`.
6. **Hot-reload integration test (`create_transcription_handler`):**
   - Two consecutive calls on the same handler after editing `tmp_path / "glossary.txt"` send the updated prompt on the second HTTP POST without recreating the handler.
   - `glossary_path=None` omits `"prompt"`.
7. **`ptt.py` CLI tests:**
   - `--glossary <tmp_file>` sends that file's parsed contents in `data["prompt"]`.
   - `--no-glossary` omits `"prompt"` even when `glossary.txt` exists.
