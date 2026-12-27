"""Headless unit tests for whisper_app.audio (in-memory mic recorder)."""

from __future__ import annotations

import io
import wave
from pathlib import Path
from typing import Any

import numpy as np
import pytest

from whisper_app import audio
from whisper_app.audio import (
    AudioCaptureError,
    AudioRecorder,
    encode_pcm_to_wav_bytes,
    inspect_wav_bytes,
    record_seconds,
)


class FakeInputStream:
    """Deterministic in-memory stand-in for sounddevice.InputStream."""

    def __init__(
        self,
        *,
        samplerate: int,
        channels: int,
        dtype: str,
        device: Any,
        callback: Any,
        chunks_to_emit: list[np.ndarray] | None = None,
        fail_on_start: Exception | None = None,
        fail_on_stop: Exception | None = None,
    ) -> None:
        self.samplerate = samplerate
        self.channels = channels
        self.dtype = dtype
        self.device = device
        self.callback = callback
        self.chunks_to_emit = chunks_to_emit or []
        self.fail_on_start = fail_on_start
        self.fail_on_stop = fail_on_stop

        self.started = False
        self.stopped = False
        self.closed = False

    def start(self) -> None:
        if self.fail_on_start is not None:
            raise self.fail_on_start
        self.started = True
        for chunk in self.chunks_to_emit:
            self.callback(chunk, len(chunk), None, None)

    def stop(self) -> None:
        self.stopped = True
        if self.fail_on_stop is not None:
            raise self.fail_on_stop

    def close(self) -> None:
        self.closed = True


def _make_factory(
    *,
    chunks: list[np.ndarray] | None = None,
    fail_on_open: Exception | None = None,
    fail_on_start: Exception | None = None,
    fail_on_stop: Exception | None = None,
) -> tuple[Any, list[FakeInputStream]]:
    created: list[FakeInputStream] = []

    def factory(**kwargs: Any) -> FakeInputStream:
        if fail_on_open is not None:
            raise fail_on_open
        stream = FakeInputStream(
            **kwargs,
            chunks_to_emit=chunks,
            fail_on_start=fail_on_start,
            fail_on_stop=fail_on_stop,
        )
        created.append(stream)
        return stream

    return factory, created


def test_encode_pcm_to_wav_bytes_produces_valid_16khz_mono_pcm(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.chdir(tmp_path)
    samples = np.array([0, 1000, -1000, 32767, -32768], dtype=np.int16)

    wav_buf = encode_pcm_to_wav_bytes(samples)
    assert isinstance(wav_buf, io.BytesIO)
    assert wav_buf.tell() == 0

    with wave.open(wav_buf, "rb") as wf:
        assert wf.getnchannels() == 1
        assert wf.getsampwidth() == 2
        assert wf.getframerate() == 16000
        assert wf.getnframes() == len(samples)
        decoded = np.frombuffer(wf.readframes(wf.getnframes()), dtype=np.int16)
        assert np.array_equal(decoded, samples)

    # Confirm zero files written to disk
    assert list(tmp_path.iterdir()) == []


def test_recorder_start_stop_returns_wav_bytes_in_ram() -> None:
    chunk1 = np.array([[100], [200], [300]], dtype=np.int16)
    chunk2 = np.array([[-100], [-200]], dtype=np.int16)
    factory, created = _make_factory(chunks=[chunk1, chunk2])

    recorder = AudioRecorder(stream_factory=factory)
    assert recorder.is_recording is False

    recorder.start()
    assert recorder.is_recording is True
    assert len(created) == 1
    assert created[0].samplerate == 16000
    assert created[0].channels == 1
    assert created[0].dtype == "int16"
    assert created[0].started is True

    wav_buf = recorder.stop()
    assert recorder.is_recording is False
    assert created[0].stopped is True
    assert created[0].closed is True
    assert wav_buf.tell() == 0

    stats = inspect_wav_bytes(wav_buf)
    assert stats["sample_rate"] == 16000
    assert stats["channels"] == 1
    assert stats["sample_width"] == 2
    assert stats["num_frames"] == 5
    assert stats["peak"] == 300


def test_recorder_invalid_state_transitions_raise() -> None:
    factory, _ = _make_factory()
    recorder = AudioRecorder(stream_factory=factory)

    with pytest.raises(AudioCaptureError, match="not currently recording"):
        recorder.stop()

    recorder.start()
    with pytest.raises(AudioCaptureError, match="already recording"):
        recorder.start()

    recorder.close()


def test_recorder_close_is_idempotent_and_cleans_up_active_stream() -> None:
    factory, created = _make_factory()
    recorder = AudioRecorder(stream_factory=factory)

    # Safe no-op when idle
    recorder.close()
    assert recorder.is_recording is False

    recorder.start()
    assert recorder.is_recording is True
    recorder.close()
    assert recorder.is_recording is False
    assert created[0].stopped is True
    assert created[0].closed is True


def test_recorder_enforces_max_duration_safety_cap() -> None:
    # 0.1s at 16 kHz = 1600 frames max
    c1 = np.ones((1000, 1), dtype=np.int16) * 500
    c2 = np.ones((1000, 1), dtype=np.int16) * 500
    c3 = np.ones((1000, 1), dtype=np.int16) * 500
    factory, _ = _make_factory(chunks=[c1, c2, c3])

    recorder = AudioRecorder(max_duration_seconds=0.1, stream_factory=factory)
    recorder.start()
    wav_buf = recorder.stop()

    stats = inspect_wav_bytes(wav_buf)
    assert stats["num_frames"] == 1600


def test_recorder_wraps_stream_open_and_start_errors_and_cleans_up() -> None:
    open_factory, _ = _make_factory(fail_on_open=RuntimeError("No default input device"))
    rec1 = AudioRecorder(stream_factory=open_factory)
    with pytest.raises(AudioCaptureError, match="No default input device"):
        rec1.start()
    assert rec1.is_recording is False

    start_factory, created = _make_factory(fail_on_start=RuntimeError("PortAudio busy"))
    rec2 = AudioRecorder(stream_factory=start_factory)
    with pytest.raises(AudioCaptureError, match="PortAudio busy"):
        rec2.start()
    assert rec2.is_recording is False
    assert created[0].closed is True


def test_record_seconds_records_for_requested_duration_and_validates_input() -> None:
    slept: list[float] = []
    chunk = np.zeros((400, 1), dtype=np.int16)
    factory, created = _make_factory(chunks=[chunk])

    wav_buf = record_seconds(
        duration=3.0,
        stream_factory=factory,
        sleep_fn=slept.append,
    )
    assert slept == [3.0]
    assert created[0].closed is True
    assert inspect_wav_bytes(wav_buf)["num_frames"] == 400

    with pytest.raises(ValueError):
        record_seconds(duration=0, stream_factory=factory, sleep_fn=slept.append)


def test_cli_main_3s_capture_prints_wav_stats(capsys: pytest.CaptureFixture[str]) -> None:
    chunk = np.full((1600, 1), 1000, dtype=np.int16)
    factory, _ = _make_factory(chunks=[chunk])
    slept: list[float] = []

    exit_code = audio.main([], stream_factory=factory, sleep_fn=slept.append)
    out = capsys.readouterr().out

    assert exit_code == 0
    assert slept == [3.0]
    assert "Captured WAV in RAM:" in out
    assert "16000 Hz, 1ch, 16-bit" in out
    assert "peak=1000" in out
    assert "rms=1000.0" in out


def test_cli_main_with_transcribe_flag_posts_ram_buffer(
    capsys: pytest.CaptureFixture[str],
) -> None:
    chunk = np.full((800, 1), 500, dtype=np.int16)
    factory, _ = _make_factory(chunks=[chunk])

    class DummyResponse:
        status_code = 200
        text = '{"text": "mic check one two"}'

        def json(self) -> dict[str, str]:
            return {"text": "mic check one two"}

    posted: dict[str, Any] = {}

    def fake_post(url: str, *, files: Any, data: Any, timeout: float) -> DummyResponse:
        posted["url"] = url
        posted["wav_len"] = len(files["file"][1])
        return DummyResponse()

    exit_code = audio.main(
        ["--seconds", "1.5", "--transcribe"],
        stream_factory=factory,
        sleep_fn=lambda _: None,
        http_post=fake_post,
    )
    out = capsys.readouterr().out

    assert exit_code == 0
    assert posted["url"] == "http://127.0.0.1:8765/inference"
    assert posted["wav_len"] > 44
    assert "Transcript: mic check one two" in out


def test_cli_main_handles_capture_error_cleanly(capsys: pytest.CaptureFixture[str]) -> None:
    factory, _ = _make_factory(fail_on_open=RuntimeError("mic unplugged"))

    exit_code = audio.main([], stream_factory=factory, sleep_fn=lambda _: None)
    err = capsys.readouterr().err

    assert exit_code == 1
    assert "mic unplugged" in err
