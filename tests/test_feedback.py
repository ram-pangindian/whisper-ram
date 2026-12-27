"""Headless tests for Feature 3.1: Lightweight Audio Feedback Cues."""

from __future__ import annotations

import io
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable

import numpy as np
import pytest
import requests

from whisper_app import feedback, ptt
from whisper_app.audio import encode_pcm_to_wav_bytes
from whisper_app.feedback import (
    CUE_SPECS,
    DEFAULT_SAMPLE_RATE,
    DEFAULT_VOLUME,
    AudioFeedback,
    synthesize_cue,
    synthesize_tone,
)
from whisper_app.output import create_dual_output_handler
from whisper_app.ptt import PushToTalkListener, create_transcription_handler


@dataclass(frozen=True)
class _FakeKey:
    name: str


CTRL_R = _FakeKey("ctrl_r")


class _FakeResponse:
    def __init__(self, text: str) -> None:
        self.status_code = 200
        self._text = text
        self.text = ""

    def json(self) -> dict[str, str]:
        return {"text": self._text}


class _FakeKeyboardListener:
    def __init__(
        self,
        *,
        on_press: Callable[[Any], None],
        on_release: Callable[[Any], None],
    ) -> None:
        self.on_press = on_press
        self.on_release = on_release

    def start(self) -> None:
        pass

    def stop(self) -> None:
        pass


class _FakeRecorder:
    def __init__(self, *, fail_start: bool = False, fail_stop: bool = False) -> None:
        self.fail_start = fail_start
        self.fail_stop = fail_stop

    def start(self) -> None:
        if self.fail_start:
            raise RuntimeError("mic unavailable")

    def stop(self) -> io.BytesIO:
        if self.fail_stop:
            raise RuntimeError("stream stop failed")
        return encode_pcm_to_wav_bytes(np.full((400, 1), 150, dtype=np.int16))

    def close(self) -> None:
        pass


def test_synthesize_tone_is_float32_click_free_and_bounded() -> None:
    wave = synthesize_tone(880.0, 70.0, sample_rate=DEFAULT_SAMPLE_RATE, volume=0.2)
    assert wave.dtype == np.float32
    assert wave.ndim == 1
    assert len(wave) == int(round(DEFAULT_SAMPLE_RATE * 0.070))
    assert float(np.max(np.abs(wave))) <= 0.2 + 1e-6
    assert float(wave[0]) == 0.0
    assert float(wave[-1]) == 0.0

    with pytest.raises(ValueError):
        synthesize_tone(0.0, 50.0)
    with pytest.raises(ValueError):
        synthesize_tone(440.0, 50.0, volume=1.5)


def test_synthesize_cue_produces_distinct_waveforms_for_three_states() -> None:
    assert set(CUE_SPECS) == {"start", "success", "error"}
    start_w = synthesize_cue("start")
    success_w = synthesize_cue("success")
    error_w = synthesize_cue("error")

    assert start_w.dtype == success_w.dtype == error_w.dtype == np.float32
    assert len(start_w) < len(success_w) < len(error_w)
    assert float(np.max(np.abs(start_w))) <= DEFAULT_VOLUME + 1e-6

    with pytest.raises(ValueError):
        synthesize_cue("unknown")


def test_audio_feedback_enabled_disabled_and_safe_playback_failure() -> None:
    played: list[tuple[int, int, bool]] = []

    def _fake_play(waveform: np.ndarray, sample_rate: int, *, blocking: bool = False) -> None:
        played.append((len(waveform), sample_rate, blocking))

    fb = AudioFeedback(enabled=True, play_fn=_fake_play)
    assert fb.play_start() is True
    assert fb.play_success() is True
    assert fb.play_error() is True
    assert len(played) == 3
    assert all(sr == DEFAULT_SAMPLE_RATE and not blk for _, sr, blk in played)

    # Disabled mode skips playback cleanly
    played.clear()
    muted = AudioFeedback(enabled=False, play_fn=_fake_play)
    assert muted.play_start() is False
    assert played == []
    with pytest.raises(ValueError):
        muted.play("invalid_cue")

    # Playback error is caught and logged without raising
    logs: list[str] = []

    def _broken_play(*args: Any, **kwargs: Any) -> None:
        raise RuntimeError("no audio output device")

    safe_fb = AudioFeedback(enabled=True, play_fn=_broken_play, log_fn=logs.append)
    assert safe_fb.play_error() is False
    assert len(logs) == 1
    assert "no audio output device" in logs[0]


def test_ptt_listener_emits_start_and_error_cues() -> None:
    events: list[str] = []
    listeners: list[_FakeKeyboardListener] = []

    # Mic start failure triggers on_error and NOT on_recording_start
    ptt_fail = PushToTalkListener(
        recorder=_FakeRecorder(fail_start=True),
        hold_to_start_seconds=0.0,
        on_recording_start=lambda: events.append("start"),
        on_error=lambda msg: events.append(f"error:{msg}"),
        log_fn=lambda _: None,
        listener_factory=lambda **kw: listeners.append(_FakeKeyboardListener(**kw)) or listeners[-1],
    )
    ptt_fail.start()
    listeners[-1].on_press(CTRL_R)
    assert events == ["error:mic unavailable"]

    # Mic stop failure triggers on_error after start succeeded
    events.clear()
    ptt_stop_fail = PushToTalkListener(
        recorder=_FakeRecorder(fail_stop=True),
        hold_to_start_seconds=0.0,
        on_recording_start=lambda: events.append("start"),
        on_error=lambda msg: events.append(f"error:{msg}"),
        log_fn=lambda _: None,
        listener_factory=lambda **kw: listeners.append(_FakeKeyboardListener(**kw)) or listeners[-1],
    )
    ptt_stop_fail.start()
    listeners[-1].on_press(CTRL_R)
    listeners[-1].on_release(CTRL_R)
    listeners[-1].on_press(CTRL_R)
    assert events == ["start", "error:stream stop failed"]


def test_transcription_handler_cues_for_success_error_partial_failure_and_silence(
    tmp_path: Path,
) -> None:
    wav = encode_pcm_to_wav_bytes(np.full((400, 1), 150, dtype=np.int16))
    silent_wav = encode_pcm_to_wav_bytes(np.zeros((400, 1), dtype=np.int16))

    # 1. Server unreachable -> error cue
    events: list[str] = []
    err_handler = create_transcription_handler(
        glossary_path=None,
        on_success=lambda _: events.append("success"),
        on_error=lambda _: events.append("error"),
        log_fn=lambda _: None,
        http_post=lambda *a, **kw: (_ for _ in ()).throw(requests.ConnectionError("refused")),
        task_runner=lambda fn: fn(),
    )
    err_handler(wav)
    assert events == ["error"]

    # 2. Silent audio & empty transcript -> stay silent (no cue)
    events.clear()
    empty_handler = create_transcription_handler(
        glossary_path=None,
        on_success=lambda _: events.append("success"),
        on_error=lambda _: events.append("error"),
        log_fn=lambda _: None,
        http_post=lambda *a, **kw: _FakeResponse("[BLANK_AUDIO]"),
        task_runner=lambda fn: fn(),
    )
    empty_handler(silent_wav)
    empty_handler(wav)
    assert events == []

    # 3. Partial output failure (clipboard fails, note succeeds) -> success cue
    events.clear()
    partial_output = create_dual_output_handler(
        notes_dir=tmp_path / "notes_ok",
        clipboard_copy=lambda _: (_ for _ in ()).throw(RuntimeError("clipboard locked")),
        log_fn=lambda _: None,
    )
    partial_handler = create_transcription_handler(
        glossary_path=None,
        on_transcript=partial_output,
        on_success=lambda _: events.append("success"),
        on_error=lambda _: events.append("error"),
        log_fn=lambda _: None,
        http_post=lambda *a, **kw: _FakeResponse("saved to notes"),
        task_runner=lambda fn: fn(),
    )
    partial_handler(wav)
    assert events == ["success"]

    # 4. Total output failure (both clipboard and note write fail) -> error cue
    events.clear()
    blocker = tmp_path / "not_a_dir"
    blocker.write_text("x", encoding="utf-8")
    broken_output = create_dual_output_handler(
        notes_dir=blocker,
        clipboard_copy=lambda _: (_ for _ in ()).throw(RuntimeError("clipboard locked")),
        log_fn=lambda _: None,
    )
    broken_handler = create_transcription_handler(
        glossary_path=None,
        on_transcript=broken_output,
        on_success=lambda _: events.append("success"),
        on_error=lambda _: events.append("error"),
        log_fn=lambda _: None,
        http_post=lambda *a, **kw: _FakeResponse("lost transcript"),
        task_runner=lambda fn: fn(),
    )
    broken_handler(wav)
    assert events == ["error"]


def test_ptt_main_plays_cues_by_default_and_mutes_with_no_sound(tmp_path: Path) -> None:
    def _run(argv: list[str]) -> list[int]:
        played_lengths: list[int] = []
        listeners: list[_FakeKeyboardListener] = []

        def _wait_fn(_ptt: Any) -> None:
            kb = listeners[-1]
            kb.on_press(CTRL_R)
            kb.on_release(CTRL_R)
            kb.on_press(CTRL_R)
            kb.on_release(CTRL_R)

        code = ptt.main(
            argv,
            recorder=_FakeRecorder(),
            listener_factory=lambda **kw: listeners.append(_FakeKeyboardListener(**kw)) or listeners[-1],
            log_fn=lambda _: None,
            wait_fn=_wait_fn,
            http_post=lambda *a, **kw: _FakeResponse("audio cue works"),
            task_runner=lambda fn: fn(),
            clipboard_copy=lambda _: None,
            play_fn=lambda wf, sr, *, blocking=False: played_lengths.append(len(wf)),
        )
        assert code == 0
        return played_lengths

    with_sound = _run(["--hold-seconds", "0", "--notes-dir", str(tmp_path)])
    assert with_sound == [len(synthesize_cue("start")), len(synthesize_cue("success"))]

    muted = _run(["--hold-seconds", "0", "--notes-dir", str(tmp_path), "--no-sound"])
    assert muted == []


def test_feedback_cli_main_previews_all_or_single_cue() -> None:
    played: list[tuple[int, bool]] = []
    sleeps: list[float] = []
    logs: list[str] = []

    code = feedback.main(
        ["--cue", "all", "--volume", "0.1"],
        play_fn=lambda wf, sr, *, blocking=False: played.append((len(wf), blocking)),
        log_fn=logs.append,
        sleep_fn=sleeps.append,
    )
    assert code == 0
    assert len(played) == 3
    assert all(blocking is True for _, blocking in played)
    assert sleeps == [0.25, 0.25]

    played.clear()
    assert (
        feedback.main(
            ["--cue", "error"],
            play_fn=lambda wf, sr, *, blocking=False: played.append((len(wf), blocking)),
            log_fn=lambda _: None,
            sleep_fn=lambda _: None,
        )
        == 0
    )
    assert len(played) == 1

    # Invalid volume returns exit code 1
    assert feedback.main(["--volume", "2.0"], log_fn=lambda _: None) == 1
