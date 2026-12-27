"""Quick CLI verification script for local whisper-server on 127.0.0.1:8765."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Callable

import requests

# Allow running directly as: .\.venv\Scripts\python.exe .\scripts\test_transcribe.py
_SRC_DIR = str(Path(__file__).resolve().parent.parent / "src")
if _SRC_DIR not in sys.path:
    sys.path.insert(0, _SRC_DIR)

from whisper_app.client import (  # noqa: E402
    DEFAULT_SERVER_URL,
    TranscriptionError,
    generate_sample_wav_bytes,
    transcribe_wav_bytes,
    transcribe_wav_file,
)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Verify local whisper-server transcription at http://127.0.0.1:8765/inference."
    )
    parser.add_argument(
        "--wav",
        type=Path,
        default=None,
        help="Optional path to a 16 kHz mono WAV clip. Omit to send an in-memory 0.5s sample WAV.",
    )
    parser.add_argument(
        "--url",
        default=DEFAULT_SERVER_URL,
        help=f"Local whisper-server inference URL (default: {DEFAULT_SERVER_URL}).",
    )
    parser.add_argument(
        "--timeout",
        type=float,
        default=30.0,
        help="Request timeout in seconds (default: 30.0).",
    )
    return parser


def main(
    argv: list[str] | None = None,
    *,
    http_post: Callable[..., requests.Response] | None = None,
) -> int:
    args = build_parser().parse_args(argv)

    try:
        if args.wav is not None:
            transcript = transcribe_wav_file(
                args.wav,
                server_url=args.url,
                timeout=args.timeout,
                http_post=http_post,
            )
        else:
            sample_wav = generate_sample_wav_bytes()
            transcript = transcribe_wav_bytes(
                sample_wav,
                server_url=args.url,
                timeout=args.timeout,
                http_post=http_post,
            )
    except TranscriptionError as exc:
        print(
            f"Error: {exc}\n"
            "See docs/whisper-server-setup.md for instructions on starting whisper-server on 127.0.0.1:8765.",
            file=sys.stderr,
        )
        return 1

    display = transcript if transcript else "<empty>"
    print(f"Transcript: {display}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
