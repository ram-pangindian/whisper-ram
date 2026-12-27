"""Headless unit tests for whisper_app.ptt (hold-to-start, tap-to-stop Right Ctrl)."""

from __future__ import annotations

import io
from dataclasses import dataclass
from typing import Any, Callable

import numpy as np
import pytest

from whisper_app import ptt
from whisper_app.audio import AudioCaptureError, encode_pcm_to_wav_bytes
from whisper_app.ptt import PushToTalkListener


@dataclass(frozen=True)
class FakeKey:
    name: str


CTRL_R = FakeKey("ctrl_r")
CTRL_L = FakeKey("ctrl_l")
KEY_A = FakeKey("a")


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

    def join(self) -> None:
        pass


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
        self.started = False
        self.cancelled = False

    def start(self) -> None:
        self.started = True

    def cancel(self) -> None:
        self.cancelled = True

    def fire(self) -> None:
        if not self.cancelled:
            self.callback(*self.args)

    def fire_even_if_cancelled(self) -> None:
        """Simulates a thread race where the callback runs right as cancel() is called."""
        self.callback(*self.args)


class FakeRecorder:
    def __init__(
        self,
        *,
        fail_on_start: Exception | None = None,
        fail_on_stop: Exception | None = None,
    ) -> None:
        self.start_calls = 0
        self.stop_calls = 0
        self.close_calls = 0
        self.fail_on_start = fail_on_start
        self.fail_on_stop = fail_on_stop

    def start(self) -> None:
        self.start_calls += 1
        if self.fail_on_start is not None:
            raise self.fail_on_start

    def stop(self) -> io.BytesIO:
        self.stop_calls += 1
        if self.fail_on_stop is not None:
            raise self.fail_on_stop
        return encode_pcm_to_wav_bytes(np.zeros((1600, 1), dtype=np.int16))

    def close(self) -> None:
        self.close_calls += 1


def _build_harness(
    *,
    recorder: FakeRecorder | None = None,
    hold_to_start_seconds: float = 1.5,
    on_recording_start: Callable[[], None] | None = None,
    on_recording_complete: Callable[[io.BytesIO], None] | None = None,
) -> tuple[PushToTalkListener, FakeRecorder, list[FakeKeyboardListener], list[FakeTimer], list[str]]:
    rec = recorder or FakeRecorder()
    listeners: list[FakeKeyboardListener] = []
    timers: list[FakeTimer] = []
    logs: list[str] = []

    def listener_factory(**kwargs: Any) -> FakeKeyboardListener:
        inst = FakeKeyboardListener(**kwargs)
        listeners.append(inst)
        return inst

    def timer_factory(interval: float, callback: Callable[..., None], *, args: tuple[Any, ...] = ()) -> FakeTimer:
        t = FakeTimer(interval, callback, args=args)
        timers.append(t)
        return t

    instance = PushToTalkListener(
        recorder=rec,
        hold_to_start_seconds=hold_to_start_seconds,
        on_recording_start=on_recording_start,
        on_recording_complete=on_recording_complete,
        log_fn=logs.append,
        listener_factory=listener_factory,
        timer_factory=timer_factory,
    )
    instance.start()
    return instance, rec, listeners, timers, logs


def test_release_before_hold_threshold_cancels_without_starting() -> None:
    instance, rec, listeners, timers, _ = _build_harness(hold_to_start_seconds=1.5)
    kb = listeners[0]

    kb.on_press(CTRL_R)
    assert len(timers) == 1
    assert timers[0].interval == 1.5
    assert timers[0].started is True
    assert instance.is_recording is False

    kb.on_release(CTRL_R)
    assert timers[0].cancelled is True
    assert rec.start_calls == 0
    assert instance.is_recording is False


def test_hold_threshold_starts_recording_and_release_keeps_recording() -> None:
    started_events: list[bool] = []
    instance, rec, listeners, timers, logs = _build_harness(
        hold_to_start_seconds=1.5,
        on_recording_start=lambda: started_events.append(True),
    )
    kb = listeners[0]

    kb.on_press(CTRL_R)
    timers[0].fire()

    assert rec.start_calls == 1
    assert instance.is_recording is True
    assert started_events == [True]
    assert any("Recording started" in line for line in logs)

    # Releasing Right Ctrl after start must NOT stop recording
    kb.on_release(CTRL_R)
    assert instance.is_recording is True
    assert rec.stop_calls == 0


def test_second_tap_stops_recording_logs_buffer_size_and_invokes_callback() -> None:
    received: list[io.BytesIO] = []
    instance, rec, listeners, timers, logs = _build_harness(
        hold_to_start_seconds=1.5,
        on_recording_complete=received.append,
    )
    kb = listeners[0]

    # Hold 1.5s -> starts
    kb.on_press(CTRL_R)
    timers[0].fire()
    kb.on_release(CTRL_R)
    assert instance.is_recording is True

    # 2nd tap -> stops
    kb.on_press(CTRL_R)
    assert instance.is_recording is False
    assert rec.stop_calls == 1
    assert len(received) == 1
    assert received[0].tell() == 0
    expected_size = len(received[0].getvalue())
    assert expected_size > 44
    assert any(f"buffer: {expected_size} bytes" in line for line in logs)

    # Releasing the stop tap must NOT re-arm any timer
    kb.on_release(CTRL_R)
    assert len(timers) == 1
    assert instance.is_recording is False


def test_key_repeat_spam_ignored_during_arming_and_recording() -> None:
    instance, rec, listeners, timers, _ = _build_harness(hold_to_start_seconds=1.5)
    kb = listeners[0]

    # Simulate OS key-repeat spam during the 1.5s hold
    for _ in range(6):
        kb.on_press(CTRL_R)
    assert len(timers) == 1
    assert rec.start_calls == 0

    # Hold threshold reached -> starts once
    timers[0].fire()
    assert rec.start_calls == 1
    assert instance.is_recording is True

    # Simulate continued OS key-repeat spam while user is still holding Right Ctrl
    for _ in range(6):
        kb.on_press(CTRL_R)
    assert rec.start_calls == 1
    assert rec.stop_calls == 0
    assert instance.is_recording is True


def test_ignores_left_ctrl_and_other_keys() -> None:
    instance, rec, listeners, timers, _ = _build_harness()
    kb = listeners[0]

    for key in (CTRL_L, KEY_A):
        kb.on_press(key)
        kb.on_release(key)

    assert timers == []
    assert rec.start_calls == 0
    assert rec.stop_calls == 0
    assert instance.is_recording is False


def test_stale_timer_callback_after_release_is_ignored() -> None:
    instance, rec, listeners, timers, _ = _build_harness()
    kb = listeners[0]

    kb.on_press(CTRL_R)
    kb.on_release(CTRL_R)
    # Simulate race where timer callback executes anyway
    timers[0].fire_even_if_cancelled()

    assert rec.start_calls == 0
    assert instance.is_recording is False


def test_recorder_errors_are_logged_without_crashing_listener() -> None:
    rec = FakeRecorder(fail_on_start=AudioCaptureError("no mic"))
    instance, _, listeners, timers, logs = _build_harness(recorder=rec)
    kb = listeners[0]

    kb.on_press(CTRL_R)
    timers[0].fire()
    assert instance.is_recording is False
    assert any("Error starting recording" in line for line in logs)
    kb.on_release(CTRL_R)

    # Now allow start to succeed, fail on stop
    rec.fail_on_start = None
    rec.fail_on_stop = AudioCaptureError("stream lost")

    kb.on_press(CTRL_R)
    timers[1].fire()
    assert instance.is_recording is True
    kb.on_release(CTRL_R)

    kb.on_press(CTRL_R)
    assert instance.is_recording is False
    assert any("Error stopping recording" in line for line in logs)


def test_stop_cleans_up_timer_listener_and_recorder() -> None:
    instance, rec, listeners, timers, _ = _build_harness()
    kb = listeners[0]

    kb.on_press(CTRL_R)
    assert len(timers) == 1

    instance.stop()
    assert timers[0].cancelled is True
    assert kb.stopped is True
    assert rec.close_calls == 1
    assert instance.is_running is False
    assert instance.is_recording is False


def test_cli_main_handles_ctrl_c_cleanly() -> None:
    rec = FakeRecorder()
    listeners: list[FakeKeyboardListener] = []
    logs: list[str] = []

    def listener_factory(**kwargs: Any) -> FakeKeyboardListener:
        inst = FakeKeyboardListener(**kwargs)
        listeners.append(inst)
        return inst

    def raise_interrupt(_: PushToTalkListener) -> None:
        raise KeyboardInterrupt()

    exit_code = ptt.main(
        ["--hold-seconds", "1.5"],
        recorder=rec,
        listener_factory=listener_factory,
        log_fn=logs.append,
        wait_fn=raise_interrupt,
    )

    assert exit_code == 0
    assert listeners[0].started is True
    assert listeners[0].stopped is True
    assert rec.close_calls == 1
    assert any("Listening for Right Ctrl" in line for line in logs)
    assert any("Exiting cleanly" in line for line in logs)
