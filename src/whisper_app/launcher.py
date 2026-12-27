"""One-click orchestrator: starts whisper-server, waits until ready, runs ptt.py, cleans up on exit."""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
import time
from pathlib import Path
from typing import Any, Callable, Sequence

import requests

# Allow running directly as: .\.venv\Scripts\python.exe .\src\whisper_app\launcher.py
_SRC_DIR = str(Path(__file__).resolve().parent.parent)
if _SRC_DIR not in sys.path:
    sys.path.insert(0, _SRC_DIR)

from whisper_app import ptt  # noqa: E402
from whisper_app.config import DEFAULT_CONFIG_PATH, load_config  # noqa: E402

DEFAULT_SERVER_CANDIDATES: tuple[Path, ...] = (
    Path("bin/whisper/Release/whisper-server.exe"),
    Path("bin/whisper/whisper-server.exe"),
)
DEFAULT_MODEL_PATH = Path("models/ggml-small.en-q5_1.bin")
DEFAULT_VAD_MODEL_PATH = Path("models/ggml-silero-v5.1.2.bin")
DEFAULT_LOG_PATH = Path("logs/whisper-server.log")
DEFAULT_READY_TIMEOUT_SECONDS = 30.0
DEFAULT_POLL_INTERVAL_SECONDS = 0.25
DEFAULT_SHUTDOWN_TIMEOUT_SECONDS = 5.0


def find_server_executable(
    candidates: Sequence[Path | str] = DEFAULT_SERVER_CANDIDATES,
) -> Path | None:
    """Return the first existing whisper-server.exe path from candidates, or None."""
    for candidate in candidates:
        path = Path(candidate)
        if path.is_file():
            return path
    return None


def build_server_command(
    server_exe: Path | str,
    model_path: Path | str,
    *,
    host: str,
    port: int,
    vad_model_path: Path | str | None = None,
) -> list[str]:
    """Build the whisper-server.exe CLI command bound strictly to loopback host:port."""
    cmd = [
        str(server_exe),
        "-m",
        str(model_path),
        "--host",
        host,
        "--port",
        str(port),
        "--suppress-nst",
    ]
    if vad_model_path is not None and Path(vad_model_path).is_file():
        cmd.extend(["--vad", "-vm", str(vad_model_path)])
    return cmd


def get_health_url(host: str, port: int) -> str:
    """Return the base HTTP readiness URL for local whisper-server."""
    formatted_host = f"[{host}]" if ":" in host else host
    return f"http://{formatted_host}:{port}/"


def is_server_ready(
    health_url: str,
    *,
    http_get: Callable[..., Any] | None = None,
    timeout: float = 1.0,
) -> bool:
    """Return True if whisper-server responds on health_url with a non-5xx HTTP status."""
    get_fn = http_get or requests.get
    try:
        response = get_fn(health_url, timeout=timeout)
        return int(getattr(response, "status_code", 500)) < 500
    except requests.RequestException:
        return False
    except Exception:
        return False


def wait_for_server_ready(
    health_url: str,
    process: Any,
    *,
    timeout_seconds: float = DEFAULT_READY_TIMEOUT_SECONDS,
    poll_interval: float = DEFAULT_POLL_INTERVAL_SECONDS,
    http_get: Callable[..., Any] | None = None,
    monotonic_fn: Callable[[], float] = time.monotonic,
    sleep_fn: Callable[[float], None] = time.sleep,
) -> tuple[bool, str]:
    """Poll health_url until whisper-server is ready, exits early, or times out."""
    deadline = monotonic_fn() + timeout_seconds
    while True:
        exit_code = process.poll()
        if exit_code is not None:
            return False, f"whisper-server exited early with code {exit_code}."

        if is_server_ready(health_url, http_get=http_get):
            return True, "ready"

        if monotonic_fn() >= deadline:
            return (
                False,
                f"Timed out after {timeout_seconds:.1f}s waiting for whisper-server at {health_url}.",
            )

        sleep_fn(poll_interval)


def terminate_process(
    process: Any,
    *,
    timeout_seconds: float = DEFAULT_SHUTDOWN_TIMEOUT_SECONDS,
    log_fn: Callable[[str], None] | None = None,
) -> None:
    """Gracefully terminate a spawned process, force-killing only if it ignores terminate()."""
    if process is None or process.poll() is not None:
        return

    try:
        process.terminate()
    except Exception as exc:
        if log_fn is not None:
            log_fn(f"[Launcher] Warning: terminate() failed: {exc}")

    try:
        process.wait(timeout=timeout_seconds)
        return
    except subprocess.TimeoutExpired:
        if log_fn is not None:
            log_fn(
                f"[Launcher] whisper-server did not exit within {timeout_seconds:.1f}s; forcing kill()."
            )
    except Exception:
        pass

    try:
        process.kill()
        process.wait(timeout=2.0)
    except Exception as exc:
        if log_fn is not None:
            log_fn(f"[Launcher] Warning: kill() failed: {exc}")


def read_log_tail(log_path: Path | str, max_lines: int = 15) -> str:
    """Read the last max_lines lines of the server log file for startup error diagnostics."""
    path = Path(log_path)
    if not path.is_file():
        return ""
    try:
        lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return ""
    return "\n".join(lines[-max_lines:]).strip()


def launch(
    *,
    config_path: Path | str = DEFAULT_CONFIG_PATH,
    model_path: Path | str = DEFAULT_MODEL_PATH,
    vad_model_path: Path | str | None = DEFAULT_VAD_MODEL_PATH,
    log_path: Path | str = DEFAULT_LOG_PATH,
    server_candidates: Sequence[Path | str] = DEFAULT_SERVER_CANDIDATES,
    ready_timeout_seconds: float = DEFAULT_READY_TIMEOUT_SECONDS,
    poll_interval_seconds: float = DEFAULT_POLL_INTERVAL_SECONDS,
    shutdown_timeout_seconds: float = DEFAULT_SHUTDOWN_TIMEOUT_SECONDS,
    ptt_args: list[str] | None = None,
    popen_fn: Callable[..., Any] = subprocess.Popen,
    http_get: Callable[..., Any] | None = None,
    ptt_runner: Callable[[list[str]], int] | None = None,
    log_fn: Callable[[str], None] = print,
    monotonic_fn: Callable[[], float] = time.monotonic,
    sleep_fn: Callable[[float], None] = time.sleep,
) -> int:
    """Start or reuse whisper-server, wait for readiness, run ptt.py, and clean up on exit."""
    cfg = load_config(config_path, log_fn=log_fn)
    health_url = get_health_url(cfg.server_host, cfg.server_port)

    owned_process: Any = None
    log_handle: Any = None
    log_file = Path(log_path)

    try:
        if is_server_ready(health_url, http_get=http_get):
            log_fn(f"[Launcher] Reusing existing whisper-server at {health_url}")
        else:
            server_exe = find_server_executable(server_candidates)
            if server_exe is None:
                log_fn(
                    "[Launcher] Error: whisper-server.exe not found under bin\\whisper\\. "
                    "See docs\\whisper-server-setup.md."
                )
                return 1

            model_file = Path(model_path)
            if not model_file.is_file():
                log_fn(
                    f"[Launcher] Error: Whisper model not found at '{model_file}'. "
                    "See docs\\whisper-server-setup.md."
                )
                return 1

            cmd = build_server_command(
                server_exe,
                model_file,
                host=cfg.server_host,
                port=cfg.server_port,
                vad_model_path=vad_model_path,
            )

            log_file.parent.mkdir(parents=True, exist_ok=True)
            log_handle = log_file.open("wb")

            popen_kwargs: dict[str, Any] = {
                "stdout": log_handle,
                "stderr": subprocess.STDOUT,
            }
            if os.name == "nt" and hasattr(subprocess, "CREATE_NEW_PROCESS_GROUP"):
                popen_kwargs["creationflags"] = subprocess.CREATE_NEW_PROCESS_GROUP

            log_fn(
                f"[Launcher] Starting whisper-server on {health_url} "
                f"(logs -> {log_file})..."
            )
            owned_process = popen_fn(cmd, **popen_kwargs)

            ready, reason = wait_for_server_ready(
                health_url,
                owned_process,
                timeout_seconds=ready_timeout_seconds,
                poll_interval=poll_interval_seconds,
                http_get=http_get,
                monotonic_fn=monotonic_fn,
                sleep_fn=sleep_fn,
            )
            if not ready:
                log_fn(f"[Launcher] Error: {reason}")
                if log_handle is not None:
                    log_handle.flush()
                tail = read_log_tail(log_file)
                if tail:
                    log_fn(f"[Launcher] Server log tail:\n{tail}")
                return 1

            log_fn(f"[Launcher] whisper-server is ready at {health_url}")

        forwarded = list(ptt_args) if ptt_args is not None else []
        runner = ptt_runner or ptt.main
        try:
            return int(runner(forwarded))
        except KeyboardInterrupt:
            log_fn("[Launcher] Interrupt received; shutting down...")
            return 0
    finally:
        if owned_process is not None:
            log_fn("[Launcher] Stopping whisper-server...")
            terminate_process(
                owned_process,
                timeout_seconds=shutdown_timeout_seconds,
                log_fn=log_fn,
            )
            log_fn("[Launcher] whisper-server stopped cleanly.")
        if log_handle is not None:
            try:
                log_handle.close()
            except Exception:
                pass


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Start local whisper-server, wait until ready, and run ptt.py in .venv."
    )
    parser.add_argument(
        "--config",
        type=Path,
        default=DEFAULT_CONFIG_PATH,
        help=f"Path to config.json (default: {DEFAULT_CONFIG_PATH}).",
    )
    parser.add_argument(
        "--model",
        type=Path,
        default=DEFAULT_MODEL_PATH,
        help=f"Path to GGML Whisper model (default: {DEFAULT_MODEL_PATH}).",
    )
    parser.add_argument(
        "--vad-model",
        type=Path,
        default=DEFAULT_VAD_MODEL_PATH,
        help=f"Path to optional Silero VAD model (default: {DEFAULT_VAD_MODEL_PATH}).",
    )
    parser.add_argument(
        "--log-file",
        type=Path,
        default=DEFAULT_LOG_PATH,
        help=f"Log file for whisper-server output (default: {DEFAULT_LOG_PATH}).",
    )
    parser.add_argument(
        "--ready-timeout",
        type=float,
        default=DEFAULT_READY_TIMEOUT_SECONDS,
        help=f"Seconds to wait for whisper-server readiness (default: {DEFAULT_READY_TIMEOUT_SECONDS}).",
    )
    return parser


def main(
    argv: list[str] | None = None,
    *,
    server_candidates: Sequence[Path | str] = DEFAULT_SERVER_CANDIDATES,
    popen_fn: Callable[..., Any] = subprocess.Popen,
    http_get: Callable[..., Any] | None = None,
    ptt_runner: Callable[[list[str]], int] | None = None,
    log_fn: Callable[[str], None] = print,
    monotonic_fn: Callable[[], float] = time.monotonic,
    sleep_fn: Callable[[float], None] = time.sleep,
) -> int:
    args, unknown_args = _build_parser().parse_known_args(argv)
    if args.ready_timeout <= 0:
        log_fn("[Launcher] Error: --ready-timeout must be positive.")
        return 1

    forwarded_args = list(unknown_args)
    if args.config != DEFAULT_CONFIG_PATH and "--config" not in forwarded_args:
        forwarded_args = ["--config", str(args.config), *forwarded_args]

    return launch(
        config_path=args.config,
        model_path=args.model,
        vad_model_path=args.vad_model,
        log_path=args.log_file,
        server_candidates=server_candidates,
        ready_timeout_seconds=args.ready_timeout,
        ptt_args=forwarded_args,
        popen_fn=popen_fn,
        http_get=http_get,
        ptt_runner=ptt_runner,
        log_fn=log_fn,
        monotonic_fn=monotonic_fn,
        sleep_fn=sleep_fn,
    )


if __name__ == "__main__":
    raise SystemExit(main())
