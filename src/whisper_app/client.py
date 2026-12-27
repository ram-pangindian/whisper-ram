"""Local HTTP client for whisper.cpp's whisper-server (/inference)."""

from __future__ import annotations

import io
import wave
from pathlib import Path
from typing import Callable
from urllib.parse import urlparse

import numpy as np
import requests

DEFAULT_SERVER_HOST = "127.0.0.1"
DEFAULT_SERVER_PORT = 8765
DEFAULT_SERVER_URL = f"http://{DEFAULT_SERVER_HOST}:{DEFAULT_SERVER_PORT}/inference"
SAMPLE_RATE_HZ = 16000
LOOPBACK_HOSTS = frozenset({"127.0.0.1", "localhost", "::1"})


class TranscriptionError(Exception):
    """Raised when local whisper-server transcription fails or configuration is invalid."""


def validate_loopback_url(url: str) -> str:
    """Validate that the target inference URL uses HTTP(S) and a loopback host only."""
    if not isinstance(url, str) or not url.strip():
        raise TranscriptionError("Server URL must be a non-empty string.")

    parsed = urlparse(url.strip())
    if parsed.scheme not in {"http", "https"}:
        raise TranscriptionError(
            f"Unsupported URL scheme {parsed.scheme!r}; expected 'http' or 'https'."
        )
    if parsed.hostname not in LOOPBACK_HOSTS:
        raise TranscriptionError(
            f"Refusing non-loopback server host {parsed.hostname!r}. "
            "Whisper only sends audio to localhost (127.0.0.1, localhost, or ::1)."
        )
    return url.strip()


def generate_sample_wav_bytes(
    duration_seconds: float = 0.5,
    sample_rate: int = SAMPLE_RATE_HZ,
) -> io.BytesIO:
    """Generate a valid 16 kHz mono 16-bit PCM WAV clip entirely in RAM."""
    if duration_seconds <= 0:
        raise ValueError("duration_seconds must be positive.")
    if sample_rate <= 0:
        raise ValueError("sample_rate must be positive.")

    num_samples = int(round(duration_seconds * sample_rate))
    # Generate silent 16-bit PCM mono audio in memory
    pcm_samples = np.zeros(num_samples, dtype=np.int16)

    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as wav_file:
        wav_file.setnchannels(1)
        wav_file.setsampwidth(2)  # 16-bit PCM
        wav_file.setframerate(sample_rate)
        wav_file.writeframes(pcm_samples.tobytes())

    buffer.seek(0)
    return buffer


def load_wav_bytes(wav_path: Path | str) -> io.BytesIO:
    """Load a WAV file from disk into an in-memory BytesIO buffer."""
    path = Path(wav_path)
    if not path.is_file():
        raise TranscriptionError(f"Audio file not found: {path}")

    raw_bytes = path.read_bytes()
    if not raw_bytes:
        raise TranscriptionError(f"Audio file is empty: {path}")

    buffer = io.BytesIO(raw_bytes)
    buffer.seek(0)
    return buffer


def transcribe_wav_bytes(
    wav_buffer: io.BytesIO | bytes,
    *,
    server_url: str = DEFAULT_SERVER_URL,
    timeout: float = 30.0,
    response_format: str = "json",
    prompt: str | None = None,
    http_post: Callable[..., requests.Response] | None = None,
) -> str:
    """Send WAV audio bytes to local whisper-server /inference and return transcript text."""
    validated_url = validate_loopback_url(server_url)

    if isinstance(wav_buffer, io.BytesIO):
        raw_bytes = wav_buffer.getvalue()
    elif isinstance(wav_buffer, (bytes, bytearray)):
        raw_bytes = bytes(wav_buffer)
    else:
        raise TranscriptionError("wav_buffer must be a BytesIO or bytes object.")

    if not raw_bytes:
        raise TranscriptionError("WAV audio buffer is empty.")

    post_fn = http_post or requests.post

    form_data: dict[str, str] = {"response_format": response_format}
    if prompt is not None and prompt.strip():
        form_data["prompt"] = prompt.strip()

    try:
        response = post_fn(
            validated_url,
            files={"file": ("audio.wav", raw_bytes, "audio/wav")},
            data=form_data,
            timeout=timeout,
        )
    except requests.ConnectionError as exc:
        raise TranscriptionError(
            f"Could not connect to whisper-server at {validated_url}. "
            "Ensure whisper-server is running on 127.0.0.1:8765."
        ) from exc
    except requests.Timeout as exc:
        raise TranscriptionError(
            f"whisper-server timed out after {timeout}s at {validated_url}."
        ) from exc
    except requests.RequestException as exc:
        raise TranscriptionError(
            f"HTTP request to whisper-server at {validated_url} failed: {exc}"
        ) from exc

    if response.status_code != 200:
        snippet = (response.text or "").strip()[:200]
        raise TranscriptionError(
            f"whisper-server returned HTTP {response.status_code}: {snippet}"
        )

    try:
        payload = response.json()
    except ValueError as exc:
        raise TranscriptionError(
            "whisper-server returned invalid JSON."
        ) from exc

    if not isinstance(payload, dict) or not isinstance(payload.get("text"), str):
        raise TranscriptionError(
            "whisper-server JSON response is missing a string 'text' field."
        )

    return payload["text"].strip()


def transcribe_wav_file(
    wav_path: Path | str,
    *,
    server_url: str = DEFAULT_SERVER_URL,
    timeout: float = 30.0,
    response_format: str = "json",
    prompt: str | None = None,
    http_post: Callable[..., requests.Response] | None = None,
) -> str:
    """Load a WAV file from disk and transcribe it via local whisper-server."""
    wav_buffer = load_wav_bytes(wav_path)
    return transcribe_wav_bytes(
        wav_buffer,
        server_url=server_url,
        timeout=timeout,
        response_format=response_format,
        prompt=prompt,
        http_post=http_post,
    )
