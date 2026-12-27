"""External JSON configuration loader with safe per-field validation and fallback defaults."""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable

# Allow running directly as: .\.venv\Scripts\python.exe .\src\whisper_app\config.py
_SRC_DIR = str(Path(__file__).resolve().parent.parent)
if _SRC_DIR not in sys.path:
    sys.path.insert(0, _SRC_DIR)

from whisper_app.client import (  # noqa: E402
    DEFAULT_SERVER_HOST,
    DEFAULT_SERVER_PORT,
    LOOPBACK_HOSTS,
)
from whisper_app.feedback import DEFAULT_VOLUME  # noqa: E402
from whisper_app.glossary import DEFAULT_GLOSSARY_PATH  # noqa: E402
from whisper_app.output import DEFAULT_NOTES_DIR  # noqa: E402

DEFAULT_CONFIG_PATH = Path("config.json")
DEFAULT_HOTKEY = "ctrl_r"
DEFAULT_HOLD_SECONDS = 1.5
DEFAULT_REQUEST_TIMEOUT = 30.0


@dataclass(frozen=True)
class AppConfig:
    """Resolved runtime configuration for Whisper."""

    hotkey: str = DEFAULT_HOTKEY
    mic_device: int | str | None = None
    notes_dir: Path = DEFAULT_NOTES_DIR
    server_host: str = DEFAULT_SERVER_HOST
    server_port: int = DEFAULT_SERVER_PORT
    hold_to_start_seconds: float = DEFAULT_HOLD_SECONDS
    glossary_path: Path | None = DEFAULT_GLOSSARY_PATH
    request_timeout_seconds: float = DEFAULT_REQUEST_TIMEOUT
    sound_enabled: bool = True
    sound_volume: float = DEFAULT_VOLUME

    @property
    def server_url(self) -> str:
        """Return the loopback whisper-server /inference URL."""
        host = f"[{self.server_host}]" if ":" in self.server_host else self.server_host
        return f"http://{host}:{self.server_port}/inference"

    def to_dict(self) -> dict[str, Any]:
        """Return a JSON-serializable dictionary matching the config.json schema."""
        return {
            "hotkey": self.hotkey,
            "mic_device": self.mic_device,
            "notes_dir": str(self.notes_dir),
            "server_host": self.server_host,
            "server_port": self.server_port,
            "hold_to_start_seconds": self.hold_to_start_seconds,
            "glossary_path": str(self.glossary_path) if self.glossary_path is not None else None,
            "request_timeout_seconds": self.request_timeout_seconds,
            "sound_enabled": self.sound_enabled,
            "sound_volume": self.sound_volume,
        }


def _is_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _warn(log_fn: Callable[[str], None] | None, message: str) -> None:
    if log_fn is not None:
        log_fn(f"[Config] Warning: {message}")


def load_config(
    config_path: Path | str | None = DEFAULT_CONFIG_PATH,
    *,
    log_fn: Callable[[str], None] | None = None,
) -> AppConfig:
    """Load config.json from disk, falling back safely to defaults on missing or invalid fields."""
    defaults = AppConfig()
    if config_path is None:
        return defaults

    path = Path(config_path)
    if not path.exists():
        return defaults

    try:
        raw_text = path.read_text(encoding="utf-8")
        data = json.loads(raw_text)
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        _warn(log_fn, f"could not load {path} ({exc}); using built-in defaults.")
        return defaults

    if not isinstance(data, dict):
        _warn(log_fn, f"{path} must contain a JSON object at top level; using built-in defaults.")
        return defaults

    # hotkey
    hotkey = defaults.hotkey
    if "hotkey" in data:
        val = data["hotkey"]
        if isinstance(val, str) and val.strip():
            hotkey = val.strip()
        else:
            _warn(log_fn, f"invalid 'hotkey' ({val!r}); using default {defaults.hotkey!r}.")

    # mic_device
    mic_device = defaults.mic_device
    if "mic_device" in data:
        val = data["mic_device"]
        if val is None:
            mic_device = None
        elif isinstance(val, int) and not isinstance(val, bool):
            mic_device = val
        elif isinstance(val, str) and val.strip():
            stripped = val.strip()
            mic_device = int(stripped) if stripped.isdigit() else stripped
        else:
            _warn(log_fn, f"invalid 'mic_device' ({val!r}); using default None.")

    # notes_dir
    notes_dir = defaults.notes_dir
    if "notes_dir" in data:
        val = data["notes_dir"]
        if isinstance(val, str) and val.strip():
            notes_dir = Path(val.strip())
        else:
            _warn(log_fn, f"invalid 'notes_dir' ({val!r}); using default {str(defaults.notes_dir)!r}.")

    # server_host (strictly loopback)
    server_host = defaults.server_host
    if "server_host" in data:
        val = data["server_host"]
        if isinstance(val, str) and val.strip().lower() in LOOPBACK_HOSTS:
            server_host = val.strip().lower()
        else:
            _warn(
                log_fn,
                f"invalid or non-loopback 'server_host' ({val!r}); using default {defaults.server_host!r}.",
            )

    # server_port
    server_port = defaults.server_port
    if "server_port" in data:
        val = data["server_port"]
        if isinstance(val, int) and not isinstance(val, bool) and 1 <= val <= 65535:
            server_port = val
        else:
            _warn(log_fn, f"invalid 'server_port' ({val!r}); using default {defaults.server_port}.")

    # hold_to_start_seconds
    hold_to_start_seconds = defaults.hold_to_start_seconds
    if "hold_to_start_seconds" in data:
        val = data["hold_to_start_seconds"]
        if _is_number(val) and float(val) >= 0.0:
            hold_to_start_seconds = float(val)
        else:
            _warn(
                log_fn,
                f"invalid 'hold_to_start_seconds' ({val!r}); using default {defaults.hold_to_start_seconds}.",
            )

    # glossary_path
    glossary_path = defaults.glossary_path
    if "glossary_path" in data:
        val = data["glossary_path"]
        if val is None:
            glossary_path = None
        elif isinstance(val, str) and val.strip():
            glossary_path = Path(val.strip())
        else:
            _warn(
                log_fn,
                f"invalid 'glossary_path' ({val!r}); using default {str(defaults.glossary_path)!r}.",
            )

    # request_timeout_seconds
    request_timeout_seconds = defaults.request_timeout_seconds
    if "request_timeout_seconds" in data:
        val = data["request_timeout_seconds"]
        if _is_number(val) and float(val) > 0.0:
            request_timeout_seconds = float(val)
        else:
            _warn(
                log_fn,
                f"invalid 'request_timeout_seconds' ({val!r}); using default {defaults.request_timeout_seconds}.",
            )

    # sound_enabled
    sound_enabled = defaults.sound_enabled
    if "sound_enabled" in data:
        val = data["sound_enabled"]
        if isinstance(val, bool):
            sound_enabled = val
        else:
            _warn(log_fn, f"invalid 'sound_enabled' ({val!r}); using default {defaults.sound_enabled}.")

    # sound_volume
    sound_volume = defaults.sound_volume
    if "sound_volume" in data:
        val = data["sound_volume"]
        if _is_number(val) and 0.0 <= float(val) <= 1.0:
            sound_volume = float(val)
        else:
            _warn(log_fn, f"invalid 'sound_volume' ({val!r}); using default {defaults.sound_volume}.")

    return AppConfig(
        hotkey=hotkey,
        mic_device=mic_device,
        notes_dir=notes_dir,
        server_host=server_host,
        server_port=server_port,
        hold_to_start_seconds=hold_to_start_seconds,
        glossary_path=glossary_path,
        request_timeout_seconds=request_timeout_seconds,
        sound_enabled=sound_enabled,
        sound_volume=sound_volume,
    )


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Inspect resolved Whisper configuration (config.json + safe defaults)."
    )
    parser.add_argument(
        "--config",
        type=Path,
        default=DEFAULT_CONFIG_PATH,
        help=f"Path to JSON config file (default: {DEFAULT_CONFIG_PATH}).",
    )
    return parser


def main(
    argv: list[str] | None = None,
    *,
    log_fn: Callable[[str], None] = print,
) -> int:
    args = _build_parser().parse_args(argv)
    cfg = load_config(args.config, log_fn=log_fn)
    log_fn(json.dumps(cfg.to_dict(), indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
