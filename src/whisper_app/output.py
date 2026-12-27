"""Dual output for transcripts: system clipboard (pyperclip) + daily Markdown notes."""

from __future__ import annotations

import threading
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Callable

DEFAULT_NOTES_DIR = Path("notes")

_file_lock = threading.Lock()


@dataclass(frozen=True)
class OutputResult:
    """Outcome of delivering a transcript to clipboard and daily Markdown notes."""

    copied: bool
    note_path: Path | None
    clipboard_error: str | None = None
    note_error: str | None = None


def _default_clipboard_copy(text: str) -> None:
    """Lazily import pyperclip so headless tests never touch the OS clipboard."""
    import pyperclip

    pyperclip.copy(text)


def get_daily_note_path(
    notes_dir: Path | str = DEFAULT_NOTES_DIR,
    *,
    now: datetime | None = None,
) -> Path:
    """Return <notes_dir>/notes_YYYY-MM-DD.md for the given local timestamp."""
    ts = now if now is not None else datetime.now()
    return Path(notes_dir) / f"notes_{ts:%Y-%m-%d}.md"


def copy_to_clipboard(
    text: str,
    *,
    clipboard_copy: Callable[[str], None] | None = None,
) -> bool:
    """Copy non-empty transcript text to the system clipboard."""
    cleaned = text.strip()
    if not cleaned:
        return False

    copy_fn = clipboard_copy or _default_clipboard_copy
    copy_fn(cleaned)
    return True


def append_daily_note(
    text: str,
    *,
    notes_dir: Path | str = DEFAULT_NOTES_DIR,
    now_fn: Callable[[], datetime] | None = None,
) -> Path | None:
    """Append '- [HH:MM] <text>' to <notes_dir>/notes_YYYY-MM-DD.md in UTF-8."""
    cleaned = text.strip()
    if not cleaned:
        return None

    ts = (now_fn or datetime.now)()
    note_path = get_daily_note_path(notes_dir, now=ts)
    bullet = f"- [{ts:%H:%M}] {cleaned}\n"

    with _file_lock:
        note_path.parent.mkdir(parents=True, exist_ok=True)
        needs_header = (not note_path.exists()) or (note_path.stat().st_size == 0)
        with note_path.open("a", encoding="utf-8", newline="\n") as fh:
            if needs_header:
                fh.write(f"# Notes — {ts:%Y-%m-%d}\n\n")
            fh.write(bullet)

    return note_path


def deliver_transcript(
    text: str,
    *,
    notes_dir: Path | str = DEFAULT_NOTES_DIR,
    enable_clipboard: bool = True,
    enable_notes: bool = True,
    clipboard_copy: Callable[[str], None] | None = None,
    now_fn: Callable[[], datetime] | None = None,
    log_fn: Callable[[str], None] = print,
) -> OutputResult:
    """Copy transcript to clipboard and append to daily Markdown note with isolated error handling."""
    cleaned = text.strip()
    if not cleaned:
        return OutputResult(copied=False, note_path=None)

    copied = False
    note_path: Path | None = None
    clipboard_error: str | None = None
    note_error: str | None = None

    if enable_clipboard:
        try:
            copied = copy_to_clipboard(cleaned, clipboard_copy=clipboard_copy)
        except Exception as exc:
            clipboard_error = str(exc)
            log_fn(f"[Output] Clipboard error: {exc}")

    if enable_notes:
        try:
            note_path = append_daily_note(cleaned, notes_dir=notes_dir, now_fn=now_fn)
        except Exception as exc:
            note_error = str(exc)
            log_fn(f"[Output] Note write error: {exc}")

    parts: list[str] = []
    if copied:
        parts.append("copied to clipboard")
    if note_path is not None:
        parts.append(f"appended to {note_path}")
    if parts:
        log_fn(f"[Output] {' & '.join(parts).capitalize()}.")

    return OutputResult(
        copied=copied,
        note_path=note_path,
        clipboard_error=clipboard_error,
        note_error=note_error,
    )


def create_dual_output_handler(
    *,
    notes_dir: Path | str = DEFAULT_NOTES_DIR,
    enable_clipboard: bool = True,
    enable_notes: bool = True,
    clipboard_copy: Callable[[str], None] | None = None,
    now_fn: Callable[[], datetime] | None = None,
    log_fn: Callable[[str], None] = print,
) -> Callable[[str], OutputResult]:
    """Return an on_transcript callback that delivers transcripts to clipboard + daily note."""

    def _handle_transcript(text: str) -> OutputResult:
        return deliver_transcript(
            text,
            notes_dir=notes_dir,
            enable_clipboard=enable_clipboard,
            enable_notes=enable_notes,
            clipboard_copy=clipboard_copy,
            now_fn=now_fn,
            log_fn=log_fn,
        )

    return _handle_transcript
