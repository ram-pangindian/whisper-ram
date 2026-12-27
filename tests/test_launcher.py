"""Headless tests for Feature 3.3: One-Click Windows Launcher Script."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path
from typing import Any

import requests

from whisper_app import launcher
from whisper_app.launcher import (
    build_server_command,
    find_server_executable,
    is_server_ready,
    launch,
    terminate_process,
    wait_for_server_ready,
)

REPO_ROOT = Path(__file__).resolve().parent.parent


class _FakeHttpResponse:
    def __init__(self, status_code: int = 200) -> None:
        self.status_code = status_code


class _FakeProcess:
    def __init__(
        self,
        *,
        returncode: int | None = None,
        timeout_on_wait: bool = False,
    ) -> None:
        self.returncode = returncode
        self.timeout_on_wait = timeout_on_wait
        self.terminated = False
        self.killed = False
        self.wait_calls = 0

    def poll(self) -> int | None:
        return self.returncode

    def terminate(self) -> None:
        self.terminated = True
        if not self.timeout_on_wait:
            self.returncode = 0

    def kill(self) -> None:
        self.killed = True
        self.returncode = -9

    def wait(self, timeout: float | None = None) -> int:
        self.wait_calls += 1
        if self.timeout_on_wait and not self.killed:
            raise subprocess.TimeoutExpired(cmd="whisper-server", timeout=timeout or 1.0)
        return 0 if self.returncode is None else self.returncode


def test_start_whisper_bat_and_gitignore_exist() -> None:
    bat_path = REPO_ROOT / "start-whisper.bat"
    assert bat_path.is_file()
    bat_text = bat_path.read_text(encoding="utf-8")
    assert ".venv\\Scripts\\python.exe" in bat_text
    assert "launcher.py" in bat_text
    assert "%*" in bat_text

    gitignore = (REPO_ROOT / ".gitignore").read_text(encoding="utf-8")
    assert "logs/" in gitignore


def test_build_server_command_and_executable_discovery(tmp_path: Path) -> None:
    missing = tmp_path / "missing.exe"
    present = tmp_path / "whisper-server.exe"
    present.write_bytes(b"exe")
    assert find_server_executable([missing, present]) == present
    assert find_server_executable([missing]) is None

    model = tmp_path / "ggml-small.en-q5_1.bin"
    model.write_bytes(b"model")
    vad = tmp_path / "ggml-silero-v5.1.2.bin"

    # Without VAD file on disk
    cmd_no_vad = build_server_command(present, model, host="127.0.0.1", port=8765, vad_model_path=vad)
    assert "--host" in cmd_no_vad
    assert "127.0.0.1" in cmd_no_vad
    assert "8765" in cmd_no_vad
    assert "--suppress-nst" in cmd_no_vad
    assert "--vad" not in cmd_no_vad

    # With VAD file present on disk
    vad.write_bytes(b"vad")
    cmd_with_vad = build_server_command(present, model, host="127.0.0.1", port=8765, vad_model_path=vad)
    assert "--vad" in cmd_with_vad
    assert "-vm" in cmd_with_vad
    assert str(vad) in cmd_with_vad


def test_wait_for_server_ready_handles_retries_early_crash_and_timeout() -> None:
    # 1. Ready after 2 transient connection errors
    attempts = {"n": 0}

    def _flaky_get(url: str, *, timeout: float) -> _FakeHttpResponse:
        attempts["n"] += 1
        if attempts["n"] < 3:
            raise requests.ConnectionError("still loading")
        return _FakeHttpResponse(200)

    sleeps: list[float] = []
    ready, reason = wait_for_server_ready(
        "http://127.0.0.1:8765/",
        _FakeProcess(),
        timeout_seconds=10.0,
        poll_interval=0.25,
        http_get=_flaky_get,
        sleep_fn=sleeps.append,
    )
    assert ready is True
    assert reason == "ready"
    assert attempts["n"] == 3
    assert sleeps == [0.25, 0.25]

    # 2. Aborts immediately on early server exit
    crashed = _FakeProcess(returncode=2)
    ready_crash, reason_crash = wait_for_server_ready(
        "http://127.0.0.1:8765/",
        crashed,
        timeout_seconds=10.0,
        http_get=lambda *a, **kw: _FakeHttpResponse(200),
    )
    assert ready_crash is False
    assert "exited early" in reason_crash

    # 3. Times out cleanly
    clock = {"t": 0.0}

    def _mono() -> float:
        return clock["t"]

    def _advance(dt: float) -> None:
        clock["t"] += dt

    ready_to, reason_to = wait_for_server_ready(
        "http://127.0.0.1:8765/",
        _FakeProcess(),
        timeout_seconds=0.5,
        poll_interval=0.25,
        http_get=lambda *a, **kw: (_ for _ in ()).throw(requests.ConnectionError("down")),
        monotonic_fn=_mono,
        sleep_fn=_advance,
    )
    assert ready_to is False
    assert "Timed out" in reason_to
    assert is_server_ready("http://127.0.0.1:8765/", http_get=lambda *a, **kw: _FakeHttpResponse(503)) is False


def test_launch_reuses_existing_server_without_spawning_or_killing(tmp_path: Path) -> None:
    spawned: list[Any] = []
    ptt_calls: list[list[str]] = []
    logs: list[str] = []

    code = launch(
        config_path=tmp_path / "missing_config.json",
        ptt_args=["--no-sound"],
        popen_fn=lambda *a, **kw: spawned.append(a),
        http_get=lambda *a, **kw: _FakeHttpResponse(200),
        ptt_runner=lambda args: (ptt_calls.append(args) or 0),
        log_fn=logs.append,
    )

    assert code == 0
    assert spawned == []
    assert ptt_calls == [["--no-sound"]]
    assert any("Reusing existing whisper-server" in line for line in logs)


def test_launch_spawns_polls_and_terminates_cleanly_on_ctrl_c(tmp_path: Path) -> None:
    exe = tmp_path / "whisper-server.exe"
    exe.write_bytes(b"exe")
    model = tmp_path / "ggml-small.en-q5_1.bin"
    model.write_bytes(b"model")
    cfg = tmp_path / "config.json"
    cfg.write_text(json.dumps({"server_host": "127.0.0.1", "server_port": 8765}), encoding="utf-8")
    log_file = tmp_path / "logs" / "whisper-server.log"

    fake_proc = _FakeProcess()
    spawned_cmds: list[list[str]] = []
    probe_count = {"n": 0}

    def _http_get(url: str, *, timeout: float) -> _FakeHttpResponse:
        probe_count["n"] += 1
        # Initial check: not running; 2nd check after spawn: ready!
        if probe_count["n"] == 1:
            raise requests.ConnectionError("not running yet")
        return _FakeHttpResponse(200)

    def _fake_popen(cmd: list[str], **kwargs: Any) -> _FakeProcess:
        spawned_cmds.append(cmd)
        return fake_proc

    def _interrupt_ptt(args: list[str]) -> int:
        raise KeyboardInterrupt()

    logs: list[str] = []
    code = launcher.main(
        [
            "--config",
            str(cfg),
            "--model",
            str(model),
            "--log-file",
            str(log_file),
            "--no-sound",
        ],
        server_candidates=[exe],
        popen_fn=_fake_popen,
        http_get=_http_get,
        ptt_runner=_interrupt_ptt,
        log_fn=logs.append,
        sleep_fn=lambda _: None,
    )

    assert code == 0
    assert len(spawned_cmds) == 1
    assert "--host" in spawned_cmds[0] and "127.0.0.1" in spawned_cmds[0]
    assert fake_proc.terminated is True
    assert fake_proc.killed is False
    assert log_file.exists()


def test_terminate_process_force_kills_when_wait_times_out() -> None:
    stubborn = _FakeProcess(timeout_on_wait=True)
    logs: list[str] = []
    terminate_process(stubborn, timeout_seconds=0.1, log_fn=logs.append)
    assert stubborn.terminated is True
    assert stubborn.killed is True
    assert any("forcing kill()" in line for line in logs)


def test_launch_fails_cleanly_when_binary_or_model_missing_and_forwards_args(tmp_path: Path) -> None:
    logs: list[str] = []
    code_no_exe = launch(
        config_path=tmp_path / "none.json",
        server_candidates=[tmp_path / "no_server.exe"],
        http_get=lambda *a, **kw: (_ for _ in ()).throw(requests.ConnectionError("down")),
        log_fn=logs.append,
    )
    assert code_no_exe == 1
    assert any("whisper-server.exe not found" in line for line in logs)

    exe = tmp_path / "whisper-server.exe"
    exe.write_bytes(b"exe")
    logs.clear()
    code_no_model = launch(
        config_path=tmp_path / "none.json",
        model_path=tmp_path / "missing_model.bin",
        server_candidates=[exe],
        http_get=lambda *a, **kw: (_ for _ in ()).throw(requests.ConnectionError("down")),
        log_fn=logs.append,
    )
    assert code_no_model == 1
    assert any("Whisper model not found" in line for line in logs)

    # Verify CLI forwards --config and unknown flags to ptt_runner
    forwarded: list[list[str]] = []
    custom_cfg = tmp_path / "custom.json"
    custom_cfg.write_text("{}", encoding="utf-8")
    code_fwd = launcher.main(
        ["--config", str(custom_cfg), "--no-sound", "--hotkey", "alt_r"],
        http_get=lambda *a, **kw: _FakeHttpResponse(200),
        ptt_runner=lambda args: (forwarded.append(args) or 0),
        log_fn=lambda _: None,
    )
    assert code_fwd == 0
    assert forwarded == [["--config", str(custom_cfg), "--no-sound", "--hotkey", "alt_r"]]
