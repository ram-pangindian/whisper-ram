"""Headless unit tests for Feature 1.5: dual output (clipboard + daily Markdown notes)."""

from __future__ import annotations

import io
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any, Callable

import numpy as np
import pytest

from whisper_app import ptt
from whisper_app.audio import encode_pcm_to_wav_bytes
from whisper_app.output import (
    append_daily_note,
    deliver_transcript,
)
from whisper_app.ptt import PushToTalkListener

ROOT = Path(__file__).resolve().parent.parent


@dataclass(frozen=True)
class FakeKey:
    name: str


CTRL_R = FakeKey("ctrl_r")


class DummyResponse:
    def __init__(self, status_code: int = 200, json_data: Any = None) -> None:
        self.status_code = status_code
        self._json_data = json_data
        self.text = ""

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

    def start(self) -> None:
        pass

    def stop(self) -> None:
        pass


class FakeTimer:
    def __init__(
        self,
        interval: float,
        callback: Callable[..., None],
        *,
        args: tuple[Any, ...] = (),
    ) -> None:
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
        return encode_pcm_to_wav_bytes(np.full((400, 1), 100, dtype=np.int16))

    def close(self) -> None:
        pass


def test_deliver_transcript_copies_to_clipboard_and_creates_daily_note(tmp_path: Path) -> None:
    copied: list[str] = []
    logs: list[str] = []
    fixed_time = datetime(2026, 12, 27, 8, 30)

    result = deliver_transcript(
        "  hello world  ",
        notes_dir=tmp_path / "daily",
        clipboard_copy=copied.append,
        now_fn=lambda: fixed_time,
        log_fn=logs.append,
    )

    expected_path = tmp_path / "daily" / "notes_2026-12-27.md"
    assert result.copied is True
    assert result.note_path == expected_path
    assert result.clipboard_error is None
    assert result.note_error is None
    assert copied == ["hello world"]
    assert expected_path.read_text(encoding="utf-8") == (
        "# Notes — 2026-12-27\n\n"
        "- [08:30] hello world\n"
    )
    assert any("Copied to clipboard" in line for line in logs)


def test_append_daily_note_appends_multiple_bullets_without_duplicate_header(
    tmp_path: Path,
) -> None:
    t1 = datetime(2026, 12, 27, 9, 5)
    t2 = datetime(2026, 12, 27, 14, 42)

    p1 = append_daily_note("first thought", notes_dir=tmp_path, now_fn=lambda: t1)
    p2 = append_daily_note("second thought", notes_dir=tmp_path, now_fn=lambda: t2)

    assert p1 == p2 == tmp_path / "notes_2026-12-27.md"
    content = p1.read_text(encoding="utf-8")
    assert content.count("# Notes — 2026-12-27") == 1
    assert content == (
        "# Notes — 2026-12-27\n\n"
        "- [09:05] first thought\n"
        "- [14:42] second thought\n"
    )


def test_empty_and_whitespace_transcripts_are_ignored(tmp_path: Path) -> None:
    copied: list[str] = []
    notes_dir = tmp_path / "should_not_exist"

    for empty in ("", "   \n\t "):
        result = deliver_transcript(
            empty,
            notes_dir=notes_dir,
            clipboard_copy=copied.append,
        )
        assert result.copied is False
        assert result.note_path is None

    assert copied == []
    assert not notes_dir.exists()


def test_clipboard_failure_does_not_block_daily_note_append(tmp_path: Path) -> None:
    logs: list[str] = []
    fixed_time = datetime(2026, 12, 27, 10, 15)

    def broken_clipboard(_: str) -> None:
        raise RuntimeError("clipboard locked")

    result = deliver_transcript(
        "saved despite clipboard error",
        notes_dir=tmp_path,
        clipboard_copy=broken_clipboard,
        now_fn=lambda: fixed_time,
        log_fn=logs.append,
    )

    assert result.copied is False
    assert result.clipboard_error == "clipboard locked"
    assert result.note_path == tmp_path / "notes_2026-12-27.md"
    assert "- [10:15] saved despite clipboard error\n" in result.note_path.read_text(encoding="utf-8")
    assert any("Clipboard error" in line for line in logs)


def test_note_write_failure_does_not_block_clipboard_copy(tmp_path: Path) -> None:
    copied: list[str] = []
    logs: list[str] = []
    # Create a regular file where notes_dir expects a directory -> forces OSError on mkdir
    blocking_file = tmp_path / "not_a_dir"
    blocking_file.write_text("x", encoding="utf-8")

    result = deliver_transcript(
        "copied despite file error",
        notes_dir=blocking_file,
        clipboard_copy=copied.append,
        log_fn=logs.append,
    )

    assert result.copied is True
    assert copied == ["copied despite file error"]
    assert result.note_path is None
    assert result.note_error is not None
    assert any("Note write error" in line for line in logs)


def test_gitignore_excludes_notes_dir() -> None:
    gitignore = (ROOT / ".gitignore").read_text(encoding="utf-8")
    assert "notes/" in gitignore


def test_ptt_main_wires_dual_output_by_default_and_respects_disable_flags(
    tmp_path: Path,
) -> None:
    copied: list[str] = []
    logs: list[str] = []
    listeners: list[FakeKeyboardListener] = []
    timers: list[FakeTimer] = []
    fixed_time = datetime(2026, 12, 27, 11, 20)

    def fake_post(*args: Any, **kwargs: Any) -> DummyResponse:
        return DummyResponse(status_code=200, json_data={"text": "dual output works"})

    def simulate_one(_: PushToTalkListener) -> None:
        kb = listeners[-1]
        kb.on_press(CTRL_R)
        timers[-1].fire()
        kb.on_release(CTRL_R)
        kb.on_press(CTRL_R)
        raise KeyboardInterrupt()

    # Default: both clipboard and daily note enabled
    code = ptt.main(
        ["--notes-dir", str(tmp_path)],
        recorder=FakeRecorder(),
        listener_factory=lambda **kw: listeners.append(FakeKeyboardListener(**kw)) or listeners[-1],
        timer_factory=lambda i, cb, *, args=(): timers.append(FakeTimer(i, cb, args=args)) or timers[-1],
        log_fn=logs.append,
        wait_fn=simulate_one,
        http_post=fake_post,
        task_runner=lambda fn: fn(),
        clipboard_copy=copied.append,
        now_fn=lambda: fixed_time,
        play_fn=lambda *a, **kw: None,
    )
    assert code == 0
    assert copied == ["dual output works"]
    note_file = tmp_path / "notes_2026-12-27.md"
    assert "- [11:20] dual output works\n" in note_file.read_text(encoding="utf-8")

    # --no-clipboard --no-notes disables both
    copied.clear()
    notes_dir2 = tmp_path / "disabled"
    code2 = ptt.main(
        ["--notes-dir", str(notes_dir2), "--no-clipboard", "--no-notes"],
        recorder=FakeRecorder(),
        listener_factory=lambda **kw: listeners.append(FakeKeyboardListener(**kw)) or listeners[-1],
        timer_factory=lambda i, cb, *, args=(): timers.append(FakeTimer(i, cb, args=args)) or timers[-1],
        log_fn=logs.append,
        wait_fn=simulate_one,
        http_post=fake_post,
        task_runner=lambda fn: fn(),
        clipboard_copy=copied.append,
        now_fn=lambda: fixed_time,
        play_fn=lambda *a, **kw: None,
    )
    assert code2 == 0
    assert copied == []
    assert not notes_dir2.exists()
