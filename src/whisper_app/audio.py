"""In-memory 16 kHz mono 16-bit PCM microphone audio recorder."""

from __future__ import annotations

import argparse
import io
import sys
import threading
import time
import wave
from pathlib import Path
from typing import Any, Callable

import numpy as np

# Allow running directly as: .\.venv\Scripts\python.exe .\src\whisper_app\audio.py
_SRC_DIR = str(Path(__file__).resolve().parent.parent)
if _SRC_DIR not in sys.path:
    sys.path.insert(0, _SRC_DIR)

DEFAULT_SAMPLE_RATE = 16000
DEFAULT_CHANNELS = 1
DEFAULT_MAX_DURATION_SECONDS = 300.0


class AudioCaptureError(Exception):
    """Raised when microphone capture fails or recorder lifecycle is misused."""


def _default_input_stream_factory(**kwargs: Any) -> Any:
    """Lazily import sounddevice so headless tests never load PortAudio DLLs."""
    try:
        import sounddevice as sd
    except Exception as exc:
        raise AudioCaptureError(f"Failed to load sounddevice audio backend: {exc}") from exc
    return sd.InputStream(**kwargs)


def encode_pcm_to_wav_bytes(
    frames: np.ndarray,
    *,
    sample_rate: int = DEFAULT_SAMPLE_RATE,
    channels: int = DEFAULT_CHANNELS,
) -> io.BytesIO:
    """Encode a 16-bit PCM NumPy array into a rewound in-memory WAV BytesIO buffer."""
    if sample_rate <= 0:
        raise ValueError("sample_rate must be positive.")
    if channels <= 0:
        raise ValueError("channels must be positive.")

    pcm = np.asarray(frames, dtype=np.int16)
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as wav_file:
        wav_file.setnchannels(channels)
        wav_file.setsampwidth(2)  # 16-bit PCM
        wav_file.setframerate(sample_rate)
        wav_file.writeframes(pcm.tobytes())

    buffer.seek(0)
    return buffer


def inspect_wav_bytes(wav_buffer: io.BytesIO) -> dict[str, float | int]:
    """Inspect an in-memory 16-bit PCM WAV buffer and return format and signal stats."""
    wav_buffer.seek(0)
    raw = wav_buffer.getvalue()

    with wave.open(io.BytesIO(raw), "rb") as wav_file:
        channels = wav_file.getnchannels()
        sample_width = wav_file.getsampwidth()
        sample_rate = wav_file.getframerate()
        num_frames = wav_file.getnframes()
        pcm_bytes = wav_file.readframes(num_frames)

    wav_buffer.seek(0)

    duration_seconds = (num_frames / sample_rate) if sample_rate > 0 else 0.0
    if pcm_bytes and sample_width == 2:
        samples = np.frombuffer(pcm_bytes, dtype=np.int16)
        peak = int(np.max(np.abs(samples.astype(np.int32))))
        rms = float(np.sqrt(np.mean(samples.astype(np.float64) ** 2)))
    else:
        peak = 0
        rms = 0.0

    return {
        "size_bytes": len(raw),
        "channels": channels,
        "sample_width": sample_width,
        "sample_rate": sample_rate,
        "num_frames": num_frames,
        "duration_seconds": duration_seconds,
        "peak": peak,
        "rms": rms,
    }


def is_silent_wav_bytes(wav_buffer: io.BytesIO | bytes) -> bool:
    """Return True if a WAV buffer has 0 audio frames or strictly all-zero PCM samples."""
    if isinstance(wav_buffer, io.BytesIO):
        buf = wav_buffer
    elif isinstance(wav_buffer, (bytes, bytearray)):
        buf = io.BytesIO(bytes(wav_buffer))
    else:
        return False

    try:
        stats = inspect_wav_bytes(buf)
    except Exception:
        return False

    return int(stats["num_frames"]) == 0 or int(stats["peak"]) == 0


class AudioRecorder:
    """Thread-safe, RAM-only microphone recorder producing 16 kHz mono 16-bit WAV buffers."""

    def __init__(
        self,
        *,
        sample_rate: int = DEFAULT_SAMPLE_RATE,
        channels: int = DEFAULT_CHANNELS,
        device: int | str | None = None,
        max_duration_seconds: float | None = DEFAULT_MAX_DURATION_SECONDS,
        stream_factory: Callable[..., Any] | None = None,
    ) -> None:
        if sample_rate <= 0:
            raise ValueError("sample_rate must be positive.")
        if channels <= 0:
            raise ValueError("channels must be positive.")
        if max_duration_seconds is not None and max_duration_seconds <= 0:
            raise ValueError("max_duration_seconds must be positive when set.")

        self.sample_rate = sample_rate
        self.channels = channels
        self.device = device
        self.max_duration_seconds = max_duration_seconds
        self._max_frames = (
            int(round(max_duration_seconds * sample_rate))
            if max_duration_seconds is not None
            else None
        )
        self._stream_factory = stream_factory or _default_input_stream_factory

        self._lock = threading.Lock()
        self._recording = False
        self._stream: Any = None
        self._chunks: list[np.ndarray] = []
        self._buffered_frames = 0

    @property
    def is_recording(self) -> bool:
        with self._lock:
            return self._recording

    def _audio_callback(
        self,
        indata: np.ndarray,
        frames: int,
        time_info: Any,
        status: Any,
    ) -> None:
        """PortAudio stream callback: appends copied int16 audio frames into RAM."""
        del frames, time_info, status
        with self._lock:
            if not self._recording:
                return

            chunk = np.asarray(indata, dtype=np.int16).copy()
            if chunk.size == 0:
                return

            if self._max_frames is not None:
                remaining = self._max_frames - self._buffered_frames
                if remaining <= 0:
                    return
                if chunk.shape[0] > remaining:
                    chunk = chunk[:remaining]

            self._chunks.append(chunk)
            self._buffered_frames += int(chunk.shape[0])

    def start(self) -> None:
        """Open and start the non-blocking microphone stream into RAM."""
        with self._lock:
            if self._recording:
                raise AudioCaptureError("AudioRecorder is already recording.")
            self._chunks = []
            self._buffered_frames = 0
            self._recording = True

        stream: Any = None
        try:
            stream = self._stream_factory(
                samplerate=self.sample_rate,
                channels=self.channels,
                dtype="int16",
                device=self.device,
                callback=self._audio_callback,
            )
            with self._lock:
                self._stream = stream
            stream.start()
        except Exception as exc:
            with self._lock:
                self._recording = False
                self._stream = None
                self._chunks = []
                self._buffered_frames = 0
            if stream is not None:
                try:
                    stream.close()
                except Exception:
                    pass
            raise AudioCaptureError(f"Failed to start microphone capture: {exc}") from exc

    def stop(self) -> io.BytesIO:
        """Stop microphone capture, close the stream, and return a rewound WAV BytesIO buffer."""
        with self._lock:
            if not self._recording:
                raise AudioCaptureError("AudioRecorder is not currently recording.")
            stream = self._stream
            self._stream = None
            self._recording = False

        stop_error: Exception | None = None
        if stream is not None:
            try:
                stream.stop()
            except Exception as exc:
                stop_error = exc
            finally:
                try:
                    stream.close()
                except Exception as exc:
                    if stop_error is None:
                        stop_error = exc

        with self._lock:
            chunks = self._chunks
            self._chunks = []
            self._buffered_frames = 0

        if stop_error is not None:
            raise AudioCaptureError(f"Failed while stopping microphone stream: {stop_error}") from stop_error

        if chunks:
            pcm = np.concatenate(chunks, axis=0)
        else:
            pcm = np.zeros((0, self.channels), dtype=np.int16)

        return encode_pcm_to_wav_bytes(
            pcm,
            sample_rate=self.sample_rate,
            channels=self.channels,
        )

    def close(self) -> None:
        """Idempotently stop and release any active audio stream without raising."""
        with self._lock:
            stream = self._stream
            self._stream = None
            self._recording = False
            self._chunks = []
            self._buffered_frames = 0

        if stream is not None:
            try:
                stream.stop()
            except Exception:
                pass
            try:
                stream.close()
            except Exception:
                pass


def record_seconds(
    duration: float = 3.0,
    *,
    sample_rate: int = DEFAULT_SAMPLE_RATE,
    channels: int = DEFAULT_CHANNELS,
    device: int | str | None = None,
    max_duration_seconds: float | None = DEFAULT_MAX_DURATION_SECONDS,
    stream_factory: Callable[..., Any] | None = None,
    sleep_fn: Callable[[float], None] = time.sleep,
) -> io.BytesIO:
    """Record microphone audio into RAM for a fixed duration and return a WAV BytesIO buffer."""
    if duration <= 0:
        raise ValueError("duration must be positive.")

    recorder = AudioRecorder(
        sample_rate=sample_rate,
        channels=channels,
        device=device,
        max_duration_seconds=max_duration_seconds,
        stream_factory=stream_factory,
    )
    recorder.start()
    try:
        sleep_fn(duration)
        return recorder.stop()
    except BaseException:
        recorder.close()
        raise


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Standalone in-memory microphone capture test (16 kHz mono 16-bit PCM WAV)."
    )
    parser.add_argument(
        "--seconds",
        type=float,
        default=3.0,
        help="Recording duration in seconds (default: 3.0).",
    )
    parser.add_argument(
        "--device",
        default=None,
        help="Optional sounddevice input device index or name.",
    )
    parser.add_argument(
        "--transcribe",
        action="store_true",
        help="Also send the in-memory WAV buffer to local whisper-server for transcription.",
    )
    parser.add_argument(
        "--url",
        default="http://127.0.0.1:8765/inference",
        help="Local whisper-server URL when --transcribe is set.",
    )
    return parser


def main(
    argv: list[str] | None = None,
    *,
    stream_factory: Callable[..., Any] | None = None,
    sleep_fn: Callable[[float], None] = time.sleep,
    http_post: Callable[..., Any] | None = None,
) -> int:
    args = _build_parser().parse_args(argv)
    device: int | str | None = args.device
    if isinstance(device, str) and device.isdigit():
        device = int(device)

    print(f"Recording {args.seconds:.1f}s from microphone into RAM... speak now.")
    try:
        wav_buffer = record_seconds(
            duration=args.seconds,
            device=device,
            stream_factory=stream_factory,
            sleep_fn=sleep_fn,
        )
        stats = inspect_wav_bytes(wav_buffer)
    except (AudioCaptureError, ValueError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    print(
        f"Captured WAV in RAM: {stats['size_bytes']} bytes | "
        f"{stats['duration_seconds']:.2f}s | "
        f"{stats['sample_rate']} Hz, {stats['channels']}ch, {stats['sample_width'] * 8}-bit | "
        f"peak={stats['peak']} rms={stats['rms']:.1f}"
    )

    if args.transcribe:
        from whisper_app.client import TranscriptionError, transcribe_wav_bytes

        try:
            transcript = transcribe_wav_bytes(
                wav_buffer,
                server_url=args.url,
                http_post=http_post,
            )
        except TranscriptionError as exc:
            print(f"Error: {exc}", file=sys.stderr)
            return 1

        display = transcript if transcript else "<empty>"
        print(f"Transcript: {display}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
