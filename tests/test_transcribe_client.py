"""Headless unit tests for whisper_app.client and scripts/test_transcribe.py."""

from __future__ import annotations

import io
import wave
from pathlib import Path
from typing import Any

import pytest
import requests

from scripts import test_transcribe
from whisper_app.client import (
    DEFAULT_SERVER_URL,
    SAMPLE_RATE_HZ,
    TranscriptionError,
    generate_sample_wav_bytes,
    transcribe_wav_bytes,
    transcribe_wav_file,
    validate_loopback_url,
)


class DummyResponse:
    def __init__(
        self,
        status_code: int = 200,
        json_data: Any = None,
        text: str = "",
        json_error: Exception | None = None,
    ) -> None:
        self.status_code = status_code
        self._json_data = json_data
        self.text = text
        self._json_error = json_error

    def json(self) -> Any:
        if self._json_error is not None:
            raise self._json_error
        return self._json_data


def test_generate_sample_wav_bytes_produces_valid_16khz_mono_pcm() -> None:
    buf = generate_sample_wav_bytes(duration_seconds=0.5, sample_rate=SAMPLE_RATE_HZ)
    assert isinstance(buf, io.BytesIO)
    assert buf.tell() == 0

    with wave.open(buf, "rb") as wf:
        assert wf.getnchannels() == 1
        assert wf.getsampwidth() == 2
        assert wf.getframerate() == 16000
        assert wf.getnframes() == 8000


def test_generate_sample_wav_bytes_rejects_invalid_parameters() -> None:
    with pytest.raises(ValueError):
        generate_sample_wav_bytes(duration_seconds=0)
    with pytest.raises(ValueError):
        generate_sample_wav_bytes(sample_rate=-16000)


@pytest.mark.parametrize(
    "valid_url",
    [
        "http://127.0.0.1:8765/inference",
        "http://localhost:8765/inference",
        "http://[::1]:8765/inference",
    ],
)
def test_validate_loopback_url_accepts_loopback(valid_url: str) -> None:
    assert validate_loopback_url(valid_url) == valid_url


@pytest.mark.parametrize(
    "invalid_url",
    [
        "",
        "http://0.0.0.0:8765/inference",
        "http://192.168.1.5:8765/inference",
        "https://example.com/inference",
        "ftp://127.0.0.1:8765/inference",
    ],
)
def test_validate_loopback_url_rejects_external_or_invalid(invalid_url: str) -> None:
    with pytest.raises(TranscriptionError):
        validate_loopback_url(invalid_url)


def test_transcribe_wav_bytes_success() -> None:
    captured: dict[str, Any] = {}

    def fake_post(url: str, *, files: Any, data: Any, timeout: float) -> DummyResponse:
        captured["url"] = url
        captured["files"] = files
        captured["data"] = data
        captured["timeout"] = timeout
        return DummyResponse(status_code=200, json_data={"text": " hello world \n"})

    wav_buf = generate_sample_wav_bytes(duration_seconds=0.1)
    result = transcribe_wav_bytes(wav_buf, http_post=fake_post)

    assert result == "hello world"
    assert captured["url"] == DEFAULT_SERVER_URL
    assert captured["data"] == {"response_format": "json"}
    assert captured["files"]["file"][0] == "audio.wav"
    assert captured["files"]["file"][2] == "audio/wav"
    assert len(captured["files"]["file"][1]) > 44


def test_transcribe_wav_bytes_connection_error() -> None:
    def fake_post(*args: Any, **kwargs: Any) -> DummyResponse:
        raise requests.ConnectionError("connection refused")

    with pytest.raises(TranscriptionError, match="Could not connect"):
        transcribe_wav_bytes(generate_sample_wav_bytes(0.1), http_post=fake_post)


def test_transcribe_wav_bytes_timeout() -> None:
    def fake_post(*args: Any, **kwargs: Any) -> DummyResponse:
        raise requests.Timeout("timed out")

    with pytest.raises(TranscriptionError, match="timed out"):
        transcribe_wav_bytes(generate_sample_wav_bytes(0.1), timeout=1.5, http_post=fake_post)


def test_transcribe_wav_bytes_http_error() -> None:
    def fake_post(*args: Any, **kwargs: Any) -> DummyResponse:
        return DummyResponse(status_code=500, text="internal server error")

    with pytest.raises(TranscriptionError, match="HTTP 500"):
        transcribe_wav_bytes(generate_sample_wav_bytes(0.1), http_post=fake_post)


def test_transcribe_wav_bytes_malformed_json_and_missing_text() -> None:
    def bad_json_post(*args: Any, **kwargs: Any) -> DummyResponse:
        return DummyResponse(status_code=200, json_error=ValueError("bad json"))

    with pytest.raises(TranscriptionError, match="invalid JSON"):
        transcribe_wav_bytes(generate_sample_wav_bytes(0.1), http_post=bad_json_post)

    def missing_text_post(*args: Any, **kwargs: Any) -> DummyResponse:
        return DummyResponse(status_code=200, json_data={"result": "oops"})

    with pytest.raises(TranscriptionError, match="missing a string 'text' field"):
        transcribe_wav_bytes(generate_sample_wav_bytes(0.1), http_post=missing_text_post)


def test_transcribe_wav_file_missing_file_raises(tmp_path: Path) -> None:
    missing = tmp_path / "does-not-exist.wav"
    with pytest.raises(TranscriptionError, match="Audio file not found"):
        transcribe_wav_file(missing)


def test_cli_main_default_sample_success(capsys: pytest.CaptureFixture[str]) -> None:
    def fake_post(*args: Any, **kwargs: Any) -> DummyResponse:
        return DummyResponse(status_code=200, json_data={"text": "test ok"})

    exit_code = test_transcribe.main([], http_post=fake_post)
    captured = capsys.readouterr()

    assert exit_code == 0
    assert "Transcript: test ok" in captured.out
    assert captured.err == ""


def test_cli_main_with_wav_file_and_error_exit_code(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    wav_path = tmp_path / "clip.wav"
    wav_path.write_bytes(generate_sample_wav_bytes(0.1).getvalue())

    def ok_post(*args: Any, **kwargs: Any) -> DummyResponse:
        return DummyResponse(status_code=200, json_data={"text": ""})

    assert test_transcribe.main(["--wav", str(wav_path)], http_post=ok_post) == 0
    assert "Transcript: <empty>" in capsys.readouterr().out

    def fail_post(*args: Any, **kwargs: Any) -> DummyResponse:
        raise requests.ConnectionError("refused")

    assert test_transcribe.main(["--wav", str(wav_path)], http_post=fail_post) == 1
    err = capsys.readouterr().err
    assert "Could not connect" in err
    assert "docs/whisper-server-setup.md" in err
