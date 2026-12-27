"""Headless tests for Feature 2.1: Dynamic Tech Glossary Biasing."""

from __future__ import annotations

import io
from pathlib import Path
from typing import Any

import numpy as np
import pytest

from whisper_app.audio import encode_pcm_to_wav_bytes
from whisper_app.client import (
    DEFAULT_SERVER_URL,
    generate_sample_wav_bytes,
    transcribe_wav_bytes,
    transcribe_wav_file,
)
from whisper_app.glossary import (
    DEFAULT_GLOSSARY_PATH,
    MAX_RECOMMENDED_WORDS,
    count_glossary_words,
    load_glossary_prompt,
    parse_glossary_text,
)
from whisper_app.ptt import create_transcription_handler, main as ptt_main

REPO_ROOT = Path(__file__).resolve().parent.parent


class _FakeResponse:
    def __init__(self, status_code: int = 200, payload: dict[str, Any] | None = None) -> None:
        self.status_code = status_code
        self._payload = payload if payload is not None else {"text": "API and K8s ready"}
        self.text = ""

    def json(self) -> dict[str, Any]:
        return self._payload


class _FakeKey:
    def __init__(self, name: str) -> None:
        self.name = name


class _FakeRecorder:
    def __init__(self) -> None:
        self._recording = False

    def start(self) -> None:
        self._recording = True

    def stop(self) -> io.BytesIO:
        self._recording = False
        return encode_pcm_to_wav_bytes(np.full((400, 1), 120, dtype=np.int16))

    def close(self) -> None:
        self._recording = False


def test_starter_glossary_exists_and_under_150_words() -> None:
    starter_path = REPO_ROOT / DEFAULT_GLOSSARY_PATH
    assert starter_path.is_file(), f"Missing starter glossary at {starter_path}"

    logs: list[str] = []
    prompt = load_glossary_prompt(starter_path, log_fn=logs.append)
    assert prompt is not None
    assert len(prompt) > 0

    word_count = count_glossary_words(prompt)
    assert 1 <= word_count < MAX_RECOMMENDED_WORDS
    assert not logs
    assert "#" not in prompt
    assert "Kubernetes" in prompt
    assert "pytest" in prompt


def test_parse_glossary_text_strips_comments_blanks_and_extra_whitespace() -> None:
    raw = """
    # Header comment
       # Indented comment

    API,   REST,   GraphQL,
    Docker, Kubernetes, K8s
      # Mid comment
    FastAPI
    """
    parsed = parse_glossary_text(raw)
    assert parsed == "API, REST, GraphQL, Docker, Kubernetes, K8s, FastAPI"


def test_parse_glossary_text_returns_empty_for_comments_only() -> None:
    raw = "# only comments\n\n   # another comment\n   \n"
    assert parse_glossary_text(raw) == ""


def test_load_glossary_prompt_missing_or_empty_returns_none_silently(tmp_path: Path) -> None:
    logs: list[str] = []

    missing = tmp_path / "does_not_exist.txt"
    assert load_glossary_prompt(missing, log_fn=logs.append) is None
    assert logs == []

    empty = tmp_path / "empty.txt"
    empty.write_text("# comment only\n\n", encoding="utf-8")
    assert load_glossary_prompt(empty, log_fn=logs.append) is None
    assert logs == []

    assert load_glossary_prompt(None, log_fn=logs.append) is None
    assert logs == []


def test_load_glossary_prompt_handles_unreadable_and_invalid_utf8(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    bad_utf8 = tmp_path / "bad.txt"
    bad_utf8.write_bytes(b"\xff\xfe\xfa")

    logs: list[str] = []
    assert load_glossary_prompt(bad_utf8, log_fn=logs.append) is None
    assert len(logs) == 1
    assert "Warning" in logs[0]

    locked = tmp_path / "locked.txt"
    locked.write_text("FastAPI, pytest", encoding="utf-8")

    def _raise_os_error(self: Path, *args: Any, **kwargs: Any) -> str:
        raise PermissionError("file locked by editor")

    monkeypatch.setattr(Path, "read_text", _raise_os_error)
    os_logs: list[str] = []
    assert load_glossary_prompt(locked, log_fn=os_logs.append) is None
    assert len(os_logs) == 1
    assert "Warning" in os_logs[0]


def test_load_glossary_prompt_warns_when_over_150_words(tmp_path: Path) -> None:
    long_file = tmp_path / "long_glossary.txt"
    words = [f"term{i}" for i in range(155)]
    long_file.write_text(", ".join(words), encoding="utf-8")

    logs: list[str] = []
    prompt = load_glossary_prompt(long_file, log_fn=logs.append)
    assert prompt is not None
    assert count_glossary_words(prompt) == 155
    assert len(logs) == 1
    assert "155 words" in logs[0]
    assert "150" in logs[0]


def test_client_transcribe_wav_bytes_sends_prompt_only_when_non_empty(tmp_path: Path) -> None:
    captured_data: list[dict[str, str]] = []

    def _fake_post(url: str, *, files: Any, data: dict[str, str], timeout: float) -> _FakeResponse:
        assert url == DEFAULT_SERVER_URL
        captured_data.append(dict(data))
        return _FakeResponse()

    wav = generate_sample_wav_bytes(duration_seconds=0.1)

    transcribe_wav_bytes(wav, prompt="  FastAPI, pytest, K8s  ", http_post=_fake_post)
    transcribe_wav_bytes(wav, prompt=None, http_post=_fake_post)
    transcribe_wav_bytes(wav, prompt="   \n\t  ", http_post=_fake_post)

    wav_file = tmp_path / "clip.wav"
    wav_file.write_bytes(wav.getvalue())
    transcribe_wav_file(wav_file, prompt="GraphQL, OAuth", http_post=_fake_post)

    assert captured_data[0] == {"response_format": "json", "prompt": "FastAPI, pytest, K8s"}
    assert captured_data[1] == {"response_format": "json"}
    assert captured_data[2] == {"response_format": "json"}
    assert captured_data[3] == {"response_format": "json", "prompt": "GraphQL, OAuth"}


def test_ptt_transcription_handler_reads_glossary_fresh_on_every_request(tmp_path: Path) -> None:
    glossary_file = tmp_path / "glossary.txt"
    glossary_file.write_text("# v1\nDocker, K8s\n", encoding="utf-8")

    captured_data: list[dict[str, str]] = []

    def _fake_post(url: str, *, files: Any, data: dict[str, str], timeout: float) -> _FakeResponse:
        captured_data.append(dict(data))
        return _FakeResponse(payload={"text": "ok"})

    logs: list[str] = []
    handler = create_transcription_handler(
        glossary_path=glossary_file,
        log_fn=logs.append,
        http_post=_fake_post,
        task_runner=lambda fn: fn(),
    )

    wav = encode_pcm_to_wav_bytes(np.full((400, 1), 120, dtype=np.int16))
    handler(wav)

    # Edit glossary on disk without recreating handler or restarting listener
    glossary_file.write_text("# v2\nTerraform, FastAPI, Pydantic\n", encoding="utf-8")
    handler(wav)

    # Delete glossary on disk -> third request omits prompt cleanly
    glossary_file.unlink()
    handler(wav)

    assert captured_data[0] == {"response_format": "json", "prompt": "Docker, K8s"}
    assert captured_data[1] == {"response_format": "json", "prompt": "Terraform, FastAPI, Pydantic"}
    assert captured_data[2] == {"response_format": "json"}


def test_ptt_transcription_handler_disables_glossary_when_none() -> None:
    captured_data: list[dict[str, str]] = []

    def _fake_post(url: str, *, files: Any, data: dict[str, str], timeout: float) -> _FakeResponse:
        captured_data.append(dict(data))
        return _FakeResponse(payload={"text": "ok"})

    handler = create_transcription_handler(
        glossary_path=None,
        log_fn=lambda _: None,
        http_post=_fake_post,
        task_runner=lambda fn: fn(),
    )
    handler(encode_pcm_to_wav_bytes(np.full((400, 1), 120, dtype=np.int16)))
    assert captured_data == [{"response_format": "json"}]


def test_ptt_cli_glossary_and_no_glossary_flags(tmp_path: Path) -> None:
    custom_glossary = tmp_path / "custom_glossary.txt"
    custom_glossary.write_text("gRPC, PostgreSQL, asyncio\n", encoding="utf-8")

    def _run_cli_once(argv: list[str]) -> list[dict[str, str]]:
        captured_data: list[dict[str, str]] = []
        callbacks: dict[str, Any] = {}

        class _FakeListener:
            def start(self) -> None:
                pass

            def stop(self) -> None:
                pass

        def _listener_factory(*, on_press: Any, on_release: Any) -> _FakeListener:
            callbacks["on_press"] = on_press
            callbacks["on_release"] = on_release
            return _FakeListener()

        def _fake_post(url: str, *, files: Any, data: dict[str, str], timeout: float) -> _FakeResponse:
            captured_data.append(dict(data))
            return _FakeResponse(payload={"text": "hello"})

        def _wait_fn(_ptt: Any) -> None:
            key = _FakeKey("ctrl_r")
            callbacks["on_press"](key)
            callbacks["on_release"](key)
            callbacks["on_press"](key)
            callbacks["on_release"](key)

        exit_code = ptt_main(
            argv,
            recorder=_FakeRecorder(),
            listener_factory=_listener_factory,
            log_fn=lambda _: None,
            wait_fn=_wait_fn,
            http_post=_fake_post,
            task_runner=lambda fn: fn(),
            clipboard_copy=lambda _: None,
            play_fn=lambda *a, **kw: None,
        )
        assert exit_code == 0
        return captured_data

    with_custom = _run_cli_once(
        [
            "--hold-seconds",
            "0",
            "--no-clipboard",
            "--no-notes",
            "--glossary",
            str(custom_glossary),
        ]
    )
    assert with_custom == [{"response_format": "json", "prompt": "gRPC, PostgreSQL, asyncio"}]

    with_disabled = _run_cli_once(
        [
            "--hold-seconds",
            "0",
            "--no-clipboard",
            "--no-notes",
            "--glossary",
            str(custom_glossary),
            "--no-glossary",
        ]
    )
    assert with_disabled == [{"response_format": "json"}]
