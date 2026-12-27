"""Headless, lightweight audio feedback cues synthesized in RAM."""

from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path
from typing import Callable

import numpy as np

# Allow running directly as: .\.venv\Scripts\python.exe .\src\whisper_app\feedback.py
_SRC_DIR = str(Path(__file__).resolve().parent.parent)
if _SRC_DIR not in sys.path:
    sys.path.insert(0, _SRC_DIR)

DEFAULT_SAMPLE_RATE = 44100
DEFAULT_VOLUME = 0.30
DEFAULT_LEAD_SILENCE_MS = 100.0
DEFAULT_TRAIL_SILENCE_MS = 80.0

# Each cue is a tuple of (frequency_hz, duration_ms, gap_after_ms)
CUE_SPECS: dict[str, tuple[tuple[float, float, float], ...]] = {
    "start": ((880.0, 120.0, 0.0),),
    "success": ((660.0, 100.0, 35.0), (990.0, 140.0, 0.0)),
    "error": ((440.0, 130.0, 40.0), (330.0, 180.0, 0.0)),
}


def synthesize_tone(
    frequency_hz: float,
    duration_ms: float,
    *,
    sample_rate: int = DEFAULT_SAMPLE_RATE,
    volume: float = DEFAULT_VOLUME,
    fade_ms: float = 8.0,
) -> np.ndarray:
    """Synthesize a smooth, click-free float32 mono sine wave in RAM."""
    if frequency_hz <= 0:
        raise ValueError("frequency_hz must be positive.")
    if duration_ms <= 0:
        raise ValueError("duration_ms must be positive.")
    if sample_rate <= 0:
        raise ValueError("sample_rate must be positive.")
    if not (0.0 <= volume <= 1.0):
        raise ValueError("volume must be between 0.0 and 1.0.")
    if fade_ms < 0:
        raise ValueError("fade_ms must be non-negative.")

    num_samples = max(1, int(round(sample_rate * (duration_ms / 1000.0))))
    t = np.arange(num_samples, dtype=np.float64) / float(sample_rate)
    wave = np.sin(2.0 * np.pi * frequency_hz * t) * float(volume)

    effective_fade_ms = min(fade_ms, duration_ms / 2.0)
    fade_samples = int(round(sample_rate * (effective_fade_ms / 1000.0)))
    if fade_samples > 1 and fade_samples * 2 <= num_samples:
        fade_in = np.linspace(0.0, 1.0, fade_samples, dtype=np.float64)
        fade_out = np.linspace(1.0, 0.0, fade_samples, dtype=np.float64)
        wave[:fade_samples] *= fade_in
        wave[-fade_samples:] *= fade_out
    elif num_samples >= 2:
        wave[0] = 0.0
        wave[-1] = 0.0

    return wave.astype(np.float32)


def synthesize_cue(
    cue: str,
    *,
    sample_rate: int = DEFAULT_SAMPLE_RATE,
    volume: float = DEFAULT_VOLUME,
    lead_silence_ms: float = DEFAULT_LEAD_SILENCE_MS,
    trail_silence_ms: float = DEFAULT_TRAIL_SILENCE_MS,
) -> np.ndarray:
    """Synthesize the complete float32 mono waveform for 'start', 'success', or 'error'."""
    if cue not in CUE_SPECS:
        valid = ", ".join(sorted(CUE_SPECS))
        raise ValueError(f"Unknown audio cue {cue!r}; expected one of: {valid}.")
    if lead_silence_ms < 0 or trail_silence_ms < 0:
        raise ValueError("lead_silence_ms and trail_silence_ms must be non-negative.")

    segments: list[np.ndarray] = []
    if lead_silence_ms > 0:
        lead_samples = int(round(sample_rate * (lead_silence_ms / 1000.0)))
        if lead_samples > 0:
            segments.append(np.zeros(lead_samples, dtype=np.float32))

    for freq_hz, duration_ms, gap_ms in CUE_SPECS[cue]:
        segments.append(
            synthesize_tone(
                freq_hz,
                duration_ms,
                sample_rate=sample_rate,
                volume=volume,
            )
        )
        if gap_ms > 0:
            gap_samples = int(round(sample_rate * (gap_ms / 1000.0)))
            if gap_samples > 0:
                segments.append(np.zeros(gap_samples, dtype=np.float32))

    if trail_silence_ms > 0:
        trail_samples = int(round(sample_rate * (trail_silence_ms / 1000.0)))
        if trail_samples > 0:
            segments.append(np.zeros(trail_samples, dtype=np.float32))

    return np.concatenate(segments)


def _default_play_fn(
    waveform: np.ndarray,
    sample_rate: int,
    *,
    blocking: bool = False,
) -> None:
    """Lazily import sounddevice so headless tests never touch audio hardware."""
    import sounddevice as sd

    sd.play(waveform, samplerate=sample_rate, blocking=blocking)


class AudioFeedback:
    """Headless audio cue player with non-blocking playback and safe error fallback."""

    def __init__(
        self,
        *,
        enabled: bool = True,
        volume: float = DEFAULT_VOLUME,
        sample_rate: int = DEFAULT_SAMPLE_RATE,
        play_fn: Callable[..., None] | None = None,
        log_fn: Callable[[str], None] | None = None,
    ) -> None:
        if not (0.0 <= volume <= 1.0):
            raise ValueError("volume must be between 0.0 and 1.0.")
        if sample_rate <= 0:
            raise ValueError("sample_rate must be positive.")

        self.enabled = enabled
        self.volume = volume
        self.sample_rate = sample_rate
        self._play_fn = play_fn or _default_play_fn
        self._log_fn = log_fn

    def play(self, cue: str, *, blocking: bool = False) -> bool:
        """Play a named cue ('start', 'success', or 'error'); returns True on success."""
        if cue not in CUE_SPECS:
            valid = ", ".join(sorted(CUE_SPECS))
            raise ValueError(f"Unknown audio cue {cue!r}; expected one of: {valid}.")

        if not self.enabled:
            return False

        waveform = synthesize_cue(
            cue,
            sample_rate=self.sample_rate,
            volume=self.volume,
        )
        try:
            self._play_fn(waveform, self.sample_rate, blocking=blocking)
            return True
        except Exception as exc:
            if self._log_fn is not None:
                self._log_fn(f"[Feedback] Warning: could not play '{cue}' cue: {exc}")
            return False

    def play_start(self, *, blocking: bool = False) -> bool:
        return self.play("start", blocking=blocking)

    def play_success(self, *, blocking: bool = False) -> bool:
        return self.play("success", blocking=blocking)

    def play_error(self, *, blocking: bool = False) -> bool:
        return self.play("error", blocking=blocking)


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Preview Whisper's headless audio feedback cues (start, success, error)."
    )
    parser.add_argument(
        "--cue",
        choices=("all", "start", "success", "error"),
        default="all",
        help="Cue to preview (default: all).",
    )
    parser.add_argument(
        "--volume",
        type=float,
        default=DEFAULT_VOLUME,
        help=f"Playback volume from 0.0 to 1.0 (default: {DEFAULT_VOLUME}).",
    )
    return parser


def main(
    argv: list[str] | None = None,
    *,
    play_fn: Callable[..., None] | None = None,
    log_fn: Callable[[str], None] = print,
    sleep_fn: Callable[[float], None] = time.sleep,
) -> int:
    args = _build_parser().parse_args(argv)
    if not (0.0 <= args.volume <= 1.0):
        log_fn("[Feedback] Error: --volume must be between 0.0 and 1.0.")
        return 1

    feedback = AudioFeedback(
        enabled=True,
        volume=args.volume,
        play_fn=play_fn,
        log_fn=log_fn,
    )
    cues = ("start", "success", "error") if args.cue == "all" else (args.cue,)

    for idx, cue in enumerate(cues):
        log_fn(f"[Feedback] Playing '{cue}' cue...")
        feedback.play(cue, blocking=True)
        if idx < len(cues) - 1:
            sleep_fn(0.25)

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
