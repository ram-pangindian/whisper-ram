"""Global push-to-talk hotkey listener (hold Right Ctrl 1.5s to start, tap to stop)."""

from __future__ import annotations

import argparse
import io
import sys
import threading
import time
from pathlib import Path
from typing import Any, Callable

# Allow running directly as: .\.venv\Scripts\python.exe .\src\whisper_app\ptt.py
_SRC_DIR = str(Path(__file__).resolve().parent.parent)
if _SRC_DIR not in sys.path:
    sys.path.insert(0, _SRC_DIR)

from whisper_app.audio import (  # noqa: E402
    AudioCaptureError,
    AudioRecorder,
    inspect_wav_bytes,
)
from whisper_app.client import (  # noqa: E402
    DEFAULT_SERVER_URL,
    TranscriptionError,
    transcribe_wav_bytes,
)
from whisper_app.output import (  # noqa: E402
    DEFAULT_NOTES_DIR,
    create_dual_output_handler,
)

DEFAULT_HOTKEY_NAME = "ctrl_r"
DEFAULT_HOLD_TO_START_SECONDS = 1.5
DEFAULT_TRANSCRIBE_TIMEOUT = 30.0


def clean_transcript(text: str) -> str:
    """Strip extra whitespace/newlines and filter out whisper.cpp [BLANK_AUDIO] markers."""
    cleaned = " ".join(text.split())
    if cleaned.upper() == "[BLANK_AUDIO]":
        return ""
    return cleaned


def _default_task_runner(fn: Callable[[], None]) -> threading.Thread:
    thread = threading.Thread(target=fn, daemon=True)
    thread.start()
    return thread


def create_transcription_handler(
    *,
    server_url: str = DEFAULT_SERVER_URL,
    timeout: float = DEFAULT_TRANSCRIBE_TIMEOUT,
    on_transcript: Callable[[str], None] | None = None,
    log_fn: Callable[[str], None] = print,
    http_post: Callable[..., Any] | None = None,
    task_runner: Callable[[Callable[[], None]], Any] | None = None,
) -> Callable[[io.BytesIO], None]:
    """Return an on_recording_complete callback that posts RAM WAV audio to whisper-server."""
    if timeout <= 0:
        raise ValueError("timeout must be positive.")

    runner = task_runner or _default_task_runner

    def _handle_recording(wav_buffer: io.BytesIO) -> None:
        raw_bytes = wav_buffer.getvalue()
        log_fn("[PTT] Transcribing...")

        def _worker() -> None:
            try:
                raw_text = transcribe_wav_bytes(
                    raw_bytes,
                    server_url=server_url,
                    timeout=timeout,
                    http_post=http_post,
                )
            except TranscriptionError as exc:
                log_fn(f"[PTT] Transcription error: {exc}")
                return
            except Exception as exc:
                log_fn(f"[PTT] Unexpected transcription error: {exc}")
                return

            cleaned = clean_transcript(raw_text)
            if not cleaned:
                log_fn("[PTT] Transcript: <empty>")
                return

            log_fn(f"[PTT] Transcript: {cleaned}")
            if on_transcript is not None:
                try:
                    on_transcript(cleaned)
                except Exception as exc:
                    log_fn(f"[PTT] on_transcript callback error: {exc}")

        runner(_worker)

    return _handle_recording


def _default_listener_factory(
    *,
    on_press: Callable[[Any], None],
    on_release: Callable[[Any], None],
) -> Any:
    """Lazily import pynput so headless tests never touch OS keyboard hooks."""
    from pynput import keyboard

    return keyboard.Listener(on_press=on_press, on_release=on_release)


def _default_timer_factory(
    interval: float,
    callback: Callable[..., None],
    *,
    args: tuple[Any, ...] = (),
) -> threading.Timer:
    timer = threading.Timer(interval, callback, args=args)
    timer.daemon = True
    return timer


class PushToTalkListener:
    """Global hotkey listener: hold Right Ctrl to start recording, tap again to stop."""

    def __init__(
        self,
        *,
        recorder: AudioRecorder | Any | None = None,
        hotkey: Any = DEFAULT_HOTKEY_NAME,
        hold_to_start_seconds: float = DEFAULT_HOLD_TO_START_SECONDS,
        min_duration_seconds: float = 0.0,
        on_recording_start: Callable[[], None] | None = None,
        on_recording_complete: Callable[[io.BytesIO], None] | None = None,
        log_fn: Callable[[str], None] = print,
        listener_factory: Callable[..., Any] | None = None,
        timer_factory: Callable[..., Any] | None = None,
    ) -> None:
        if hold_to_start_seconds < 0:
            raise ValueError("hold_to_start_seconds must be non-negative.")
        if min_duration_seconds < 0:
            raise ValueError("min_duration_seconds must be non-negative.")

        self._recorder = recorder if recorder is not None else AudioRecorder()
        self._hotkey = hotkey
        self.hold_to_start_seconds = hold_to_start_seconds
        self.min_duration_seconds = min_duration_seconds
        self._on_recording_start = on_recording_start
        self._on_recording_complete = on_recording_complete
        self._log_fn = log_fn
        self._listener_factory = listener_factory or _default_listener_factory
        self._timer_factory = timer_factory or _default_timer_factory

        self._lock = threading.Lock()
        self._key_is_down = False
        self._is_recording = False
        self._arm_timer: Any = None
        self._timer_token = 0
        self._stopping = False
        self._listener: Any = None

    @property
    def is_recording(self) -> bool:
        with self._lock:
            return self._is_recording

    @property
    def is_running(self) -> bool:
        with self._lock:
            return self._listener is not None and not self._stopping

    def _matches_hotkey(self, key: Any) -> bool:
        if key == self._hotkey:
            return True
        if isinstance(self._hotkey, str):
            return getattr(key, "name", None) == self._hotkey
        return False

    def _on_press(self, key: Any) -> None:
        if not self._matches_hotkey(key):
            return

        action: str | None = None
        timer_to_start: Any = None

        with self._lock:
            if self._stopping or self._key_is_down:
                # Absorb OS key-repeat spam while the hotkey remains physically held down.
                return

            self._key_is_down = True

            if self._is_recording:
                self._is_recording = False
                self._timer_token += 1
                action = "stop"
            elif self.hold_to_start_seconds == 0:
                self._is_recording = True
                action = "start"
            else:
                self._timer_token += 1
                token = self._timer_token
                timer_to_start = self._timer_factory(
                    self.hold_to_start_seconds,
                    self._on_hold_timer_fired,
                    args=(token,),
                )
                self._arm_timer = timer_to_start

        if action == "stop":
            self._stop_recording()
        elif action == "start":
            self._start_recording()
        elif timer_to_start is not None:
            timer_to_start.start()

    def _on_release(self, key: Any) -> None:
        if not self._matches_hotkey(key):
            return

        timer_to_cancel: Any = None
        with self._lock:
            self._key_is_down = False
            if self._arm_timer is not None:
                timer_to_cancel = self._arm_timer
                self._arm_timer = None
                self._timer_token += 1

        if timer_to_cancel is not None:
            timer_to_cancel.cancel()

    def _on_hold_timer_fired(self, token: int) -> None:
        with self._lock:
            if (
                self._stopping
                or token != self._timer_token
                or not self._key_is_down
                or self._is_recording
            ):
                return
            self._arm_timer = None
            self._is_recording = True

        self._start_recording()

    def _start_recording(self) -> None:
        try:
            self._recorder.start()
        except Exception as exc:
            with self._lock:
                self._is_recording = False
            self._log_fn(f"[PTT] Error starting recording: {exc}")
            return

        self._log_fn(
            f"[PTT] Recording started (held {self.hold_to_start_seconds:.1f}s)... "
            "tap Right Ctrl to stop."
        )
        if self._on_recording_start is not None:
            try:
                self._on_recording_start()
            except Exception as exc:
                self._log_fn(f"[PTT] on_recording_start callback error: {exc}")

    def _stop_recording(self) -> None:
        try:
            wav_buffer = self._recorder.stop()
        except Exception as exc:
            self._log_fn(f"[PTT] Error stopping recording: {exc}")
            return

        wav_buffer.seek(0)
        size_bytes = len(wav_buffer.getvalue())

        if self.min_duration_seconds > 0:
            try:
                stats = inspect_wav_bytes(wav_buffer)
                if float(stats["duration_seconds"]) < self.min_duration_seconds:
                    self._log_fn(
                        f"[PTT] Recording discarded ({stats['duration_seconds']:.2f}s < "
                        f"{self.min_duration_seconds:.2f}s minimum)."
                    )
                    return
            except Exception:
                pass

        self._log_fn(f"[PTT] Recording stopped (buffer: {size_bytes} bytes).")
        if self._on_recording_complete is not None:
            try:
                self._on_recording_complete(wav_buffer)
            except Exception as exc:
                self._log_fn(f"[PTT] on_recording_complete callback error: {exc}")

    def start(self) -> None:
        """Start listening for global hotkey events (no admin rights required)."""
        with self._lock:
            if self._listener is not None:
                return
            self._stopping = False
            listener = self._listener_factory(
                on_press=self._on_press,
                on_release=self._on_release,
            )
            self._listener = listener

        listener.start()

    def stop(self) -> None:
        """Stop the keyboard listener, cancel any arming timer, and close AudioRecorder."""
        with self._lock:
            self._stopping = True
            self._key_is_down = False
            self._is_recording = False
            self._timer_token += 1
            timer = self._arm_timer
            self._arm_timer = None
            listener = self._listener
            self._listener = None

        if timer is not None:
            try:
                timer.cancel()
            except Exception:
                pass

        if listener is not None:
            try:
                listener.stop()
            except Exception:
                pass

        try:
            self._recorder.close()
        except Exception:
            pass

    def close(self) -> None:
        """Alias for stop() for graceful shutdown symmetry."""
        self.stop()

    def join(self) -> None:
        with self._lock:
            listener = self._listener
        if listener is not None:
            listener.join()


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Push-to-talk hotkey listener (hold Right Ctrl to start, tap to stop)."
    )
    parser.add_argument(
        "--hold-seconds",
        type=float,
        default=DEFAULT_HOLD_TO_START_SECONDS,
        help=f"Seconds to hold Right Ctrl before recording starts (default: {DEFAULT_HOLD_TO_START_SECONDS}).",
    )
    parser.add_argument(
        "--device",
        default=None,
        help="Optional sounddevice input device index or name.",
    )
    parser.add_argument(
        "--url",
        default=DEFAULT_SERVER_URL,
        help=f"Local whisper-server inference URL (default: {DEFAULT_SERVER_URL}).",
    )
    parser.add_argument(
        "--timeout",
        type=float,
        default=DEFAULT_TRANSCRIBE_TIMEOUT,
        help=f"HTTP request timeout in seconds (default: {DEFAULT_TRANSCRIBE_TIMEOUT}).",
    )
    parser.add_argument(
        "--no-transcribe",
        action="store_true",
        help="Disable HTTP transcription and only log recording start/stop/buffer size.",
    )
    parser.add_argument(
        "--notes-dir",
        type=Path,
        default=DEFAULT_NOTES_DIR,
        help=f"Directory for daily Markdown notes (default: {DEFAULT_NOTES_DIR}).",
    )
    parser.add_argument(
        "--no-clipboard",
        action="store_true",
        help="Disable copying transcripts to the system clipboard.",
    )
    parser.add_argument(
        "--no-notes",
        action="store_true",
        help="Disable appending transcripts to daily Markdown notes.",
    )
    return parser


def _default_wait_loop(ptt: PushToTalkListener) -> None:
    while ptt.is_running:
        time.sleep(0.1)


def main(
    argv: list[str] | None = None,
    *,
    recorder: Any | None = None,
    listener_factory: Callable[..., Any] | None = None,
    timer_factory: Callable[..., Any] | None = None,
    log_fn: Callable[[str], None] = print,
    wait_fn: Callable[[PushToTalkListener], None] | None = None,
    http_post: Callable[..., Any] | None = None,
    task_runner: Callable[[Callable[[], None]], Any] | None = None,
    on_transcript: Callable[[str], None] | None = None,
    clipboard_copy: Callable[[str], None] | None = None,
    now_fn: Callable[[], Any] | None = None,
) -> int:
    args = _build_parser().parse_args(argv)
    if args.timeout <= 0:
        log_fn("[PTT] Error: --timeout must be positive.")
        return 1

    device: int | str | None = args.device
    if isinstance(device, str) and device.isdigit():
        device = int(device)

    effective_on_transcript = on_transcript
    if (
        not args.no_transcribe
        and effective_on_transcript is None
        and not (args.no_clipboard and args.no_notes)
    ):
        effective_on_transcript = create_dual_output_handler(
            notes_dir=args.notes_dir,
            enable_clipboard=not args.no_clipboard,
            enable_notes=not args.no_notes,
            clipboard_copy=clipboard_copy,
            now_fn=now_fn,
            log_fn=log_fn,
        )

    on_complete: Callable[[io.BytesIO], None] | None = None
    if not args.no_transcribe:
        on_complete = create_transcription_handler(
            server_url=args.url,
            timeout=args.timeout,
            on_transcript=effective_on_transcript,
            log_fn=log_fn,
            http_post=http_post,
            task_runner=task_runner,
        )

    active_recorder = recorder if recorder is not None else AudioRecorder(device=device)
    ptt = PushToTalkListener(
        recorder=active_recorder,
        hold_to_start_seconds=args.hold_seconds,
        on_recording_complete=on_complete,
        log_fn=log_fn,
        listener_factory=listener_factory,
        timer_factory=timer_factory,
    )

    mode_info = "mic-only mode" if args.no_transcribe else f"-> {args.url}"
    log_fn(
        f"[PTT] Listening for Right Ctrl (hold {args.hold_seconds:.1f}s to start, "
        f"tap Right Ctrl again to stop; {mode_info}). Press Ctrl+C to exit."
    )
    ptt.start()
    try:
        (wait_fn or _default_wait_loop)(ptt)
    except KeyboardInterrupt:
        log_fn("[PTT] Exiting cleanly.")
    finally:
        ptt.stop()

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
