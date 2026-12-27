"""Headless tests for Feature 3.2: External config.json Configuration."""

from __future__ import annotations

import io
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable

import numpy as np

from whisper_app import config, ptt
from whisper_app.audio import encode_pcm_to_wav_bytes
from whisper_app.config import AppConfig, DEFAULT_CONFIG_PATH, load_config

REPO_ROOT = Path(__file__).resolve().parent.parent


@dataclass(frozen=True)
class _FakeKey:
    name: str


class _FakeResponse:
    def __init__(self, text: str = "config ok") -> None:
        self.status_code = 200
        self._text = text
        self.text = ""

    def json(self) -> dict[str, str]:
        return {"text": self._text}


class _FakeKeyboardListener:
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


class _FakeRecorder:
    def start(self) -> None:
        pass

    def stop(self) -> io.BytesIO:
        return encode_pcm_to_wav_bytes(np.full((400, 1), 150, dtype=np.int16))

    def close(self) -> None:
        pass


def test_starter_config_json_exists_and_loads_with_zero_warnings() -> None:
    starter = REPO_ROOT / DEFAULT_CONFIG_PATH
    assert starter.is_file(), f"Missing starter config.json at {starter}"

    logs: list[str] = []
    cfg = load_config(starter, log_fn=logs.append)
    assert logs == []
    assert cfg == AppConfig()
    assert cfg.server_url == "http://127.0.0.1:8765/inference"


def test_missing_file_partial_keys_and_unknown_keys(tmp_path: Path) -> None:
    logs: list[str] = []

    # Missing file -> silent defaults
    missing = tmp_path / "does_not_exist.json"
    assert load_config(missing, log_fn=logs.append) == AppConfig()
    assert logs == []

    # Partial config + unknown keys -> overrides only present keys, ignores unknown silently
    partial = tmp_path / "partial.json"
    partial.write_text(
        json.dumps(
            {
                "_comment": "custom user note",
                "hotkey": "alt_r",
                "mic_device": 2,
                "server_host": "::1",
                "server_port": 9001,
                "hold_to_start_seconds": 0.8,
                "sound_enabled": False,
                "future_setting": "ignored",
            }
        ),
        encoding="utf-8",
    )
    cfg = load_config(partial, log_fn=logs.append)
    assert logs == []
    assert cfg.hotkey == "alt_r"
    assert cfg.mic_device == 2
    assert cfg.server_host == "::1"
    assert cfg.server_port == 9001
    assert cfg.server_url == "http://[::1]:9001/inference"
    assert cfg.hold_to_start_seconds == 0.8
    assert cfg.sound_enabled is False
    # Unspecified keys keep safe defaults
    assert cfg.notes_dir == Path("notes")
    assert cfg.glossary_path == Path("glossary.txt")
    assert cfg.request_timeout_seconds == 30.0


def test_malformed_json_and_non_object_root_fallback_with_warning(tmp_path: Path) -> None:
    bad_json = tmp_path / "broken.json"
    bad_json.write_text("{not valid json", encoding="utf-8")

    logs: list[str] = []
    assert load_config(bad_json, log_fn=logs.append) == AppConfig()
    assert len(logs) == 1
    assert "Warning" in logs[0]

    list_json = tmp_path / "list.json"
    list_json.write_text('["not", "an", "object"]', encoding="utf-8")

    logs2: list[str] = []
    assert load_config(list_json, log_fn=logs2.append) == AppConfig()
    assert len(logs2) == 1
    assert "JSON object" in logs2[0]


def test_invalid_field_values_warn_and_fallback_per_field(tmp_path: Path) -> None:
    bad_fields = tmp_path / "bad_fields.json"
    bad_fields.write_text(
        json.dumps(
            {
                "hotkey": "",
                "mic_device": True,
                "notes_dir": "   ",
                "server_host": "0.0.0.0",
                "server_port": 70000,
                "hold_to_start_seconds": -2.0,
                "glossary_path": 123,
                "request_timeout_seconds": 0,
                "sound_enabled": "yes",
                "sound_volume": 1.5,
            }
        ),
        encoding="utf-8",
    )

    logs: list[str] = []
    cfg = load_config(bad_fields, log_fn=logs.append)
    assert cfg == AppConfig()
    assert len(logs) == 10
    assert any("server_host" in line for line in logs)

    # Valid sibling keys are preserved even when one key is invalid
    mixed = tmp_path / "mixed.json"
    mixed.write_text(
        json.dumps({"hotkey": "f9", "server_host": "example.com", "server_port": 8888}),
        encoding="utf-8",
    )
    mixed_logs: list[str] = []
    mixed_cfg = load_config(mixed, log_fn=mixed_logs.append)
    assert mixed_cfg.hotkey == "f9"
    assert mixed_cfg.server_host == "127.0.0.1"
    assert mixed_cfg.server_port == 8888
    assert len(mixed_logs) == 1


def test_ptt_main_loads_config_json_and_cli_flags_override(tmp_path: Path) -> None:
    custom_notes = tmp_path / "cfg_notes"
    cli_notes = tmp_path / "cli_notes"
    custom_glossary = tmp_path / "cfg_glossary.txt"
    custom_glossary.write_text("FastAPI, K8s\n", encoding="utf-8")

    cfg_file = tmp_path / "custom_config.json"
    cfg_file.write_text(
        json.dumps(
            {
                "hotkey": "alt_r",
                "notes_dir": str(custom_notes),
                "server_host": "localhost",
                "server_port": 8766,
                "hold_to_start_seconds": 0.0,
                "glossary_path": str(custom_glossary),
                "sound_enabled": False,
            }
        ),
        encoding="utf-8",
    )

    # 1. Values loaded from custom_config.json
    posted: list[tuple[str, dict[str, str]]] = []
    played: list[int] = []
    listeners: list[_FakeKeyboardListener] = []

    def _wait_with_key(key_name: str) -> Callable[[Any], None]:
        def _wait(_ptt: Any) -> None:
            kb = listeners[-1]
            k = _FakeKey(key_name)
            kb.on_press(k)
            kb.on_release(k)
            kb.on_press(k)
            kb.on_release(k)

        return _wait

    code = ptt.main(
        ["--config", str(cfg_file)],
        recorder=_FakeRecorder(),
        listener_factory=lambda **kw: listeners.append(_FakeKeyboardListener(**kw)) or listeners[-1],
        log_fn=lambda _: None,
        wait_fn=_wait_with_key("alt_r"),
        http_post=lambda url, *, files, data, timeout: (
            posted.append((url, dict(data))) or _FakeResponse("from config")
        ),
        task_runner=lambda fn: fn(),
        clipboard_copy=lambda _: None,
        play_fn=lambda wf, sr, *, blocking=False: played.append(len(wf)),
    )
    assert code == 0
    assert posted == [("http://localhost:8766/inference", {"response_format": "json", "prompt": "FastAPI, K8s"})]
    assert played == []  # sound_enabled: false respected
    assert any(custom_notes.glob("notes_*.md"))

    # 2. Explicit CLI flags override config.json
    posted.clear()
    code2 = ptt.main(
        [
            "--config",
            str(cfg_file),
            "--hotkey",
            "f8",
            "--url",
            "http://127.0.0.1:8765/inference",
            "--notes-dir",
            str(cli_notes),
            "--no-glossary",
        ],
        recorder=_FakeRecorder(),
        listener_factory=lambda **kw: listeners.append(_FakeKeyboardListener(**kw)) or listeners[-1],
        log_fn=lambda _: None,
        wait_fn=_wait_with_key("f8"),
        http_post=lambda url, *, files, data, timeout: (
            posted.append((url, dict(data))) or _FakeResponse("from cli")
        ),
        task_runner=lambda fn: fn(),
        clipboard_copy=lambda _: None,
        play_fn=lambda *a, **kw: None,
    )
    assert code2 == 0
    assert posted == [("http://127.0.0.1:8765/inference", {"response_format": "json"})]
    assert any(cli_notes.glob("notes_*.md"))


def test_config_cli_prints_valid_resolved_json(tmp_path: Path) -> None:
    cfg_file = tmp_path / "inspect.json"
    cfg_file.write_text(json.dumps({"hotkey": "f10", "server_port": 8770}), encoding="utf-8")

    output: list[str] = []
    assert config.main(["--config", str(cfg_file)], log_fn=output.append) == 0
    parsed = json.loads("\n".join(output))
    assert parsed["hotkey"] == "f10"
    assert parsed["server_port"] == 8770
    assert parsed["server_host"] == "127.0.0.1"
