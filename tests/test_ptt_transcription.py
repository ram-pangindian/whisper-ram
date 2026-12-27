"""Headless unit tests for Feature 1.4: PTT -> local whisper-server integration."""

from __future__ import annotations

import io
import threading
from dataclasses import dataclass
from typing import Any, Callable

import numpy as np
import pytest
import requests

from whisper_app import ptt
from whisper_app.audio import encode_pcm_to_wav_bytes
from whisper_app.client import DEFAULT_SERVER_URL
from whisper_app.ptt import (
    PushToTalkListener,
    clean_transcript,
    create_transcription_handler,
)


@dataclass(frozen=True)
class FakeKey:
    name: str


CTRL_R = FakeKey("ctrl_r")


class DummyResponse:
    def __init__(self, status_code: int = 200, json_data: Any = None, text: str = "") -> None:
        self.status_code = status_code
        self._json_data = json_data
        self.text = text

    def json(self) -> Any:
        return self._json_data


class FakeKeyboardListener:
    def __init__(
        self,
        *,
        on_press: Callable[[Any], None],
        on_release: Callable[[Any], None],
    ) -> None:
        self.on_press = on_press
        self.on_release = on_release
        self.started = False
        self.stopped = False

    def start(self) -> None:
        self.started = True

    def stop(self) -> None:
        self.stopped = True


class FakeTimer:
    def __init__(
        self,
        interval: float,
        callback: Callable[..., None],
        *,
        args: tuple[Any, ...] = (),
    ) -> None:
        self.interval = interval
        self.callback = callback
        self.args = args
        self.cancelled = False

    def start(self) -> None:
        pass

    def cancel(self) -> None:
        self.cancelled = True

    def fire(self) -> None:
        if not self.cancelled:
            self.callback(*self.args)


class FakeRecorder:
    def start(self) -> None:
        pass

    def stop(self) -> io.BytesIO:
        return encode_pcm_to_wav_bytes(np.full((800, 1), 250, dtype=np.int16))

    def close(self) -> None:
        pass


def _sync_runner(fn: Callable[[], None]) -> None:
    fn()


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("  hello   world \n\t ", "hello world"),
        ("line one\nline two\r\n", "line one line two"),
        ("   ", ""),
        ("[BLANK_AUDIO]", ""),
        ("  [blank_audio]\n", ""),
    ],
)
def test_clean_transcript_strips_whitespace_and_filters_blank_audio(
    raw: str,
    expected: str,
) -> None:
    assert clean_transcript(raw) == expected


def test_ptt_stop_posts_ram_wav_and_prints_trimmed_transcript() -> None:
    posted: dict[str, Any] = {}
    logs: list[str] = []
    transcripts: list[str] = []
    listeners: list[FakeKeyboardListener] = []
    timers: list[FakeTimer] = []

    def fake_post(url: str, *, files: Any, data: Any, timeout: float) -> DummyResponse:
        posted["url"] = url
        posted["wav_bytes"] = files["file"][1]
        posted["timeout"] = timeout
        return DummyResponse(status_code=200, json_data={"text": "  hello\n  world  "})

    handler = create_transcription_handler(
        server_url=DEFAULT_SERVER_URL,
        timeout=12.5,
        on_transcript=transcripts.append,
        log_fn=logs.append,
        http_post=fake_post,
        task_runner=_sync_runner,
    )

    instance = PushToTalkListener(
        recorder=FakeRecorder(),
        on_recording_complete=handler,
        log_fn=logs.append,
        listener_factory=lambda **kw: listeners.append(FakeKeyboardListener(**kw)) or listeners[-1],
        timer_factory=lambda i, cb, *, args=(): timers.append(FakeTimer(i, cb, args=args)) or timers[-1],
    )
    instance.start()

    kb = listeners[0]
    kb.on_press(CTRL_R)
    timers[0].fire()
    kb.on_release(CTRL_R)
    kb.on_press(CTRL_R)  # 2nd tap stops & transcribes

    assert posted["url"] == "http://127.0.0.1:8765/inference"
    assert posted["timeout"] == 12.5
    assert len(posted["wav_bytes"]) > 44
    assert "[PTT] Transcribing..." in logs
    assert "[PTT] Transcript: hello world" in logs
    assert transcripts == ["hello world"]


def test_blank_audio_logs_empty_and_skips_on_transcript() -> None:
    logs: list[str] = []
    transcripts: list[str] = []

    def fake_post(*args: Any, **kwargs: Any) -> DummyResponse:
        return DummyResponse(status_code=200, json_data={"text": "  [BLANK_AUDIO]\n"})

    handler = create_transcription_handler(
        on_transcript=transcripts.append,
        log_fn=logs.append,
        http_post=fake_post,
        task_runner=_sync_runner,
    )
    handler(encode_pcm_to_wav_bytes(np.full((400, 1), 150, dtype=np.int16)))

    assert "[PTT] Transcript: <empty>" in logs
    assert transcripts == []


def test_timeout_and_connection_error_logged_cleanly_and_listener_recovers() -> None:
    logs: list[str] = []
    transcripts: list[str] = []
    calls = {"count": 0}

    def flaky_post(*args: Any, **kwargs: Any) -> DummyResponse:
        calls["count"] += 1
        if calls["count"] == 1:
            raise requests.Timeout("timed out")
        if calls["count"] == 2:
            raise requests.ConnectionError("refused")
        return DummyResponse(status_code=200, json_data={"text": "recovered ok"})

    handler = create_transcription_handler(
        timeout=5.0,
        on_transcript=transcripts.append,
        log_fn=logs.append,
        http_post=flaky_post,
        task_runner=_sync_runner,
    )
    wav = encode_pcm_to_wav_bytes(np.full((400, 1), 150, dtype=np.int16))

    handler(wav)
    handler(wav)
    handler(wav)

    assert any("Transcription error:" in line and "timed out" in line for line in logs)
    assert any("Transcription error:" in line and "Could not connect" in line for line in logs)
    assert "[PTT] Transcript: recovered ok" in logs
    assert transcripts == ["recovered ok"]


def test_default_task_runner_dispatches_non_blocking_background_thread() -> None:
    started = threading.Event()
    release = threading.Event()
    done = threading.Event()
    logs: list[str] = []

    def slow_post(*args: Any, **kwargs: Any) -> DummyResponse:
        started.set()
        release.wait(timeout=2.0)
        return DummyResponse(status_code=200, json_data={"text": "async ok"})

    def on_done(text: str) -> None:
        done.set()

    handler = create_transcription_handler(
        on_transcript=on_done,
        log_fn=logs.append,
        http_post=slow_post,
        task_runner=None,  # exercise default daemon thread runner
    )

    # Must return immediately before slow_post finishes
    handler(encode_pcm_to_wav_bytes(np.full((400, 1), 150, dtype=np.int16)))
    assert started.wait(timeout=2.0)
    assert not done.is_set()

    release.set()
    assert done.wait(timeout=2.0)
    assert "[PTT] Transcript: async ok" in logs


def test_cli_main_enables_transcription_by_default_and_respects_no_transcribe(
    tmp_path: Any,
) -> None:
    posted_urls: list[str] = []
    copied: list[str] = []
    logs: list[str] = []
    listeners: list[FakeKeyboardListener] = []
    timers: list[FakeTimer] = []

    def fake_post(url: str, *, files: Any, data: Any, timeout: float) -> DummyResponse:
        posted_urls.append(url)
        return DummyResponse(status_code=200, json_data={"text": "cli test"})

    def simulate_one_dictation(_: PushToTalkListener) -> None:
        kb = listeners[-1]
        kb.on_press(CTRL_R)
        timers[-1].fire()
        kb.on_release(CTRL_R)
        kb.on_press(CTRL_R)
        raise KeyboardInterrupt()

    # Default mode: transcribes
    code = ptt.main(
        ["--timeout", "10", "--notes-dir", str(tmp_path)],
        recorder=FakeRecorder(),
        listener_factory=lambda **kw: listeners.append(FakeKeyboardListener(**kw)) or listeners[-1],
        timer_factory=lambda i, cb, *, args=(): timers.append(FakeTimer(i, cb, args=args)) or timers[-1],
        log_fn=logs.append,
        wait_fn=simulate_one_dictation,
        http_post=fake_post,
        task_runner=_sync_runner,
        clipboard_copy=copied.append,
        play_fn=lambda *a, **kw: None,
    )
    assert code == 0
    assert posted_urls == ["http://127.0.0.1:8765/inference"]
    assert "[PTT] Transcript: cli test" in logs

    # --no-transcribe mode: skips HTTP
    posted_urls.clear()
    logs.clear()
    code_no_tx = ptt.main(
        ["--no-transcribe"],
        recorder=FakeRecorder(),
        listener_factory=lambda **kw: listeners.append(FakeKeyboardListener(**kw)) or listeners[-1],
        timer_factory=lambda i, cb, *, args=(): timers.append(FakeTimer(i, cb, args=args)) or timers[-1],
        log_fn=logs.append,
        wait_fn=simulate_one_dictation,
        http_post=fake_post,
        task_runner=_sync_runner,
        play_fn=lambda *a, **kw: None,
    )
    assert code_no_tx == 0
    assert posted_urls == []
    assert any("mic-only mode" in line for line in logs)

    # Invalid --timeout returns 1
    err_logs: list[str] = []
    assert ptt.main(["--timeout", "0"], log_fn=err_logs.append) == 1
    assert any("--timeout must be positive" in line for line in err_logs)
