"""Headless tests for Feature 2.2: Silence & Accidental-Tap Guards."""

from __future__ import annotations

import io
from pathlib import Path
from typing import Any

import numpy as np
import pytest

from whisper_app.audio import encode_pcm_to_wav_bytes, is_silent_wav_bytes
from whisper_app.output import create_dual_output_handler
from whisper_app.ptt import (
    DEFAULT_HOLD_TO_START_SECONDS,
    SILENCE_MARKERS,
    PushToTalkListener,
    clean_transcript,
    create_transcription_handler,
)

REPO_ROOT = Path(__file__).resolve().parent.parent


class _FakeResponse:
    def __init__(self, text: str) -> None:
        self.status_code = 200
        self._text = text
        self.text = ""

    def json(self) -> dict[str, str]:
        return {"text": self._text}


def _non_silent_wav(amplitude: int = 120) -> io.BytesIO:
    return encode_pcm_to_wav_bytes(np.full((400, 1), amplitude, dtype=np.int16))


def test_is_silent_wav_bytes_detects_zero_frames_and_all_zero_pcm() -> None:
    empty_wav = encode_pcm_to_wav_bytes(np.zeros((0, 1), dtype=np.int16))
    assert is_silent_wav_bytes(empty_wav) is True
    assert empty_wav.tell() == 0

    zero_wav = encode_pcm_to_wav_bytes(np.zeros((800, 1), dtype=np.int16))
    assert is_silent_wav_bytes(zero_wav) is True
    assert is_silent_wav_bytes(zero_wav.getvalue()) is True
    assert zero_wav.tell() == 0

    # Even a single non-zero sample is not digitally silent
    samples = np.zeros((800, 1), dtype=np.int16)
    samples[10, 0] = 1
    quiet_wav = encode_pcm_to_wav_bytes(samples)
    assert is_silent_wav_bytes(quiet_wav) is False
    assert is_silent_wav_bytes(quiet_wav.getvalue()) is False
    assert quiet_wav.tell() == 0


def test_silent_wav_is_discarded_before_http_post_and_skips_outputs() -> None:
    http_calls: list[Any] = []
    transcripts: list[str] = []
    logs: list[str] = []

    def _fake_post(*args: Any, **kwargs: Any) -> _FakeResponse:
        http_calls.append((args, kwargs))
        return _FakeResponse("should not be called")

    handler = create_transcription_handler(
        glossary_path=None,
        on_transcript=transcripts.append,
        log_fn=logs.append,
        http_post=_fake_post,
        task_runner=lambda fn: fn(),
    )

    silent_wav = encode_pcm_to_wav_bytes(np.zeros((800, 1), dtype=np.int16))
    handler(silent_wav)

    assert http_calls == []
    assert transcripts == []
    assert "[PTT] Recording discarded (silent/muted audio)." in logs

    # Explicit opt-out still allows posting silent audio when desired
    handler_no_skip = create_transcription_handler(
        glossary_path=None,
        skip_silent_audio=False,
        on_transcript=transcripts.append,
        log_fn=logs.append,
        http_post=_fake_post,
        task_runner=lambda fn: fn(),
    )
    handler_no_skip(silent_wav)
    assert len(http_calls) == 1


@pytest.mark.parametrize(
    "raw_marker",
    [
        "",
        "   \n\t  ",
        "[BLANK_AUDIO]",
        "  [blank_audio]\n",
        "[SILENCE]",
        "(silence)",
        "[NO_SPEECH]",
        "[inaudible]",
        "(blank audio)",
        "(no audio)",
    ],
)
def test_clean_transcript_filters_silence_markers_and_whitespace(raw_marker: str) -> None:
    assert clean_transcript(raw_marker) == ""


def test_empty_and_marker_transcripts_leave_clipboard_and_notes_untouched(tmp_path: Path) -> None:
    copied: list[str] = []
    logs: list[str] = []
    notes_dir = tmp_path / "notes"

    dual_output = create_dual_output_handler(
        notes_dir=notes_dir,
        clipboard_copy=copied.append,
        log_fn=logs.append,
    )

    for server_text in ("", "   \n ", "[BLANK_AUDIO]", "(silence)", "[INAUDIBLE]"):
        handler = create_transcription_handler(
            glossary_path=None,
            on_transcript=dual_output,
            log_fn=logs.append,
            http_post=lambda *a, _t=server_text, **kw: _FakeResponse(_t),
            task_runner=lambda fn: fn(),
        )
        handler(_non_silent_wav())

    assert copied == []
    assert not notes_dir.exists()
    assert logs.count("[PTT] Transcript: <empty>") == 5


def test_accidental_tap_guard_preserves_1_5s_hold_and_no_0_4s_cutoff() -> None:
    assert DEFAULT_HOLD_TO_START_SECONDS == 1.5
    listener = PushToTalkListener()
    assert listener.hold_to_start_seconds == 1.5
    assert listener.min_duration_seconds == 0.0
    assert "[BLANK_AUDIO]" in SILENCE_MARKERS
    assert "(SILENCE)" in SILENCE_MARKERS


def test_whisper_server_setup_docs_and_launcher_enable_vad() -> None:
    setup_doc = (REPO_ROOT / "docs" / "whisper-server-setup.md").read_text(encoding="utf-8")
    assert "ggml-silero-v5.1.2.bin" in setup_doc
    assert "--vad" in setup_doc
    assert "-vm" in setup_doc
    assert "--suppress-nst" in setup_doc
    assert "127.0.0.1" in setup_doc

    launcher = REPO_ROOT / "scripts" / "start_whisper_server.ps1"
    assert launcher.is_file()
    script_text = launcher.read_text(encoding="utf-8")
    assert "--host" in script_text
    assert "127.0.0.1" in script_text
    assert "--vad" in script_text
    assert "--suppress-nst" in script_text
    assert "ggml-silero-v5.1.2.bin" in script_text
