"""Automated checks for Feature 1.1 project structure, dependencies, and docs."""

from __future__ import annotations

import importlib.metadata
import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def test_project_directories_and_gitignore() -> None:
    for rel_dir in ("src/whisper_app", "tests", "scripts", "docs"):
        assert (ROOT / rel_dir).is_dir(), f"Expected directory missing: {rel_dir}"

    assert (ROOT / "src/whisper_app/__init__.py").is_file()

    gitignore = (ROOT / ".gitignore").read_text(encoding="utf-8")
    for expected in (".venv/", "bin/whisper/", "models/", "__pycache__/", ".pytest_cache/"):
        assert expected in gitignore, f".gitignore missing entry: {expected}"


def test_requirements_files_list_expected_packages() -> None:
    req_lines = {
        line.strip().lower()
        for line in (ROOT / "requirements.txt").read_text(encoding="utf-8").splitlines()
        if line.strip() and not line.strip().startswith("#")
    }
    for pkg in ("sounddevice", "numpy", "pynput", "requests", "pyperclip"):
        assert any(line.startswith(pkg) for line in req_lines), (
            f"requirements.txt missing package: {pkg}"
        )

    dev_text = (ROOT / "requirements-dev.txt").read_text(encoding="utf-8").lower()
    assert "pytest" in dev_text


def test_runtime_dependencies_importable_in_venv() -> None:
    for module_name in ("sounddevice", "numpy", "pynput", "requests", "pyperclip"):
        assert importlib.util.find_spec(module_name) is not None, (
            f"Module not found in .venv: {module_name}"
        )
        assert importlib.metadata.version(module_name), (
            f"Package metadata missing in .venv: {module_name}"
        )


def test_setup_guide_documents_strict_loopback_and_commands() -> None:
    guide = (ROOT / "docs/whisper-server-setup.md").read_text(encoding="utf-8")
    for expected in (
        "ggml-small.en-q5_1.bin",
        "--host 127.0.0.1",
        "--port 8765",
        "http://127.0.0.1:8765/inference",
        "curl.exe",
        "scripts\\test_transcribe.py",
    ):
        assert expected in guide, f"Setup guide missing expected snippet: {expected}"


def test_shared_docs_aligned_to_port_8765() -> None:
    for rel_path in ("_shared/tech-stack.md", "_shared/engineering-standards.md"):
        content = (ROOT / rel_path).read_text(encoding="utf-8")
        assert "127.0.0.1:8765" in content, f"{rel_path} should reference 127.0.0.1:8765"
        assert "127.0.0.1:8080" not in content, f"{rel_path} still references 127.0.0.1:8080"
