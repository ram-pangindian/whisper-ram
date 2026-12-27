"""Shared headless test fakes for Whisper's pytest suite."""

from __future__ import annotations

import io
from dataclasses import dataclass
from typing import Any, Callable

import numpy as np

from whisper_app.audio import encode_pcm_to_wav_bytes


@dataclass(frozen=True)
class FakeKey:
    name: str


CTRL_R = FakeKey("ctrl_r")
CTRL_L = FakeKey("ctrl_l")
KEY_A = FakeKey("a")


class DummyResponse:
    """In-memory stand-in for requests.Response."""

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


class FakeKeyboardListener:
    """In-memory stand-in for pynput.keyboard.Listener."""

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
    """Deterministic stand-in for threading.Timer."""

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
    """In-memory stand-in for AudioRecorder returning a valid 16 kHz mono PCM WAV."""

    def __init__(
        self,
        *,
        fail_on_start: Exception | None = None,
        fail_on_stop: Exception | None = None,
        frames: int = 800,
        amplitude: int = 150,
    ) -> None:
        self.start_calls = 0
        self.stop_calls = 0
        self.close_calls = 0
        self.fail_on_start = fail_on_start
        self.fail_on_stop = fail_on_stop
        self._frames = frames
        self._amplitude = amplitude

    def start(self) -> None:
        self.start_calls += 1
        if self.fail_on_start is not None:
            raise self.fail_on_start

    def stop(self) -> io.BytesIO:
        self.stop_calls += 1
        if self.fail_on_stop is not None:
            raise self.fail_on_stop
        return encode_pcm_to_wav_bytes(
            np.full((self._frames, 1), self._amplitude, dtype=np.int16)
        )

    def close(self) -> None:
        self.close_calls += 1
